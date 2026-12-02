"""Invoke the native CEG4N API with a static quantization objective.
The upstream CLI hardcodes objective='gpfq'; this harness defaults to 'single' (one
shared bit width, 20 generations) and accepts 'weighted', the per-layer weighted sum of
the paper (Eq. 14), which the optimizer runs for 1000 generations. '--search greedy' replaces
NSGA-II by the deterministic search of scripts/greedy_search.py; '--seed' replaces 7777.
"""
import argparse, faulthandler, os
from pathlib import Path
faulthandler.enable()
if os.environ.get('CEG4N_FAULTHANDLER_SECS'):  # opt-in stall diagnostics
    faulthandler.dump_traceback_later(int(os.environ['CEG4N_FAULTHANDLER_SECS']), repeat=True)
from ceg4n.constants import set_seed
import ceg4n.constants as constants
# Route generated files into this execution directory before importing consumers.
run_dir = Path(os.environ["CEG4N_RUN_DIR"])
for key, suffix in [("OUTPUT_FOLDER","upstream-output"),("ABSTRACTIONS_PATH","abstractions"),("ESBMC_ABSTRACTIONS_PATH","abstractions/esbmc"),("ORIGINAL_FOLDER","original"),("QUANTIZED_FOLDER","quantized")]:
    folder=run_dir/suffix
    folder.mkdir(parents=True,exist_ok=True)
    setattr(constants,key,folder)
from ceg4n.ceg4n import EquivalenceType, ExperimentInstance, run
from ceg4n.optimizer import OptimizationType
from ceg4n.verifier.base import VerifierType
p=argparse.ArgumentParser()
p.add_argument('--verifier',choices=['ESBMC','NNEQUIV'],required=True)
p.add_argument('--benchmark',default='iris_3x2')
p.add_argument('--optimizer',default='NSGAII')
p.add_argument('--equivalence',default='TOP')
p.add_argument('--size',type=float,default=.01)
p.add_argument('--property-id',default=None)
p.add_argument('--objective',choices=['single','weighted','multi'],default='single')
p.add_argument('--esbmc-encoding',choices=['floatbv','fixedbv','fixedbv-ia'],default='floatbv')
p.add_argument('--esbmc-solver',default=None)
p.add_argument('--search',choices=['nsgaii','greedy'],default='nsgaii',help="'greedy': deterministic alternative of delta 04 (scripts/greedy_search.py)")
p.add_argument('--seed',type=int,default=7777)
p.add_argument('--esbmc-bin',default=None,help='ESBMC binary other than the one in PATH (delta 05: 6.10, 7.0, 8.6)')
p.add_argument('--multi-property',action='store_true',help="delta 05: add ESBMC '--multi-property' and keep every counterexample it reports")
p.add_argument('--pairwise',action='store_true',help='delta 05: one assertion per (original, quantized) class pair in the harness')
p.add_argument('--witnesses',type=int,default=0,help='delta 06: up to N ESBMC calls per property, each excluding the neighborhoods of the spurious witnesses already returned')
p.add_argument('--exclusion-radius',type=float,default=2.0**-10,help='delta 06: L-infinity radius of each excluded neighborhood')
p.add_argument('--search-near',action='store_true',help='delta 06: search each neighborhood in float32 before excluding it')
a=p.parse_args()
assert a.witnesses==0 or a.verifier=='ESBMC', '--witnesses applies to ESBMC'
set_seed(a.seed)
import time
from ceg4n.optimizer import QuantizationBitsOptimizer
if a.search=='greedy':
    import greedy_search
    QuantizationBitsOptimizer.clear_history=greedy_search.clear_history
search=greedy_search.optimize if a.search=='greedy' else QuantizationBitsOptimizer.optimize
def timed_search(self,instance,*args,**kwargs):
    # One line per CEG4N iteration: search time is reported apart from verification time.
    start=time.monotonic()
    bits=search(self,instance,*args,**kwargs)
    evaluations=f", {self.evaluations} avaliações" if a.search=='greedy' else ''
    print(f"Busca {a.search}: {list(bits)} em {time.monotonic()-start:.3f} s, {len(instance.counter_examples)} pontos{evaluations}",flush=True)
    return bits
QuantizationBitsOptimizer.optimize=timed_search
if a.verifier=='ESBMC':
    import ceg4n.verifier.esbmc as esbmc_mod
    from ceg4n_compat import macos_esbmc_template, parse_esbmc_input_values, patch_esbmc_template
    esbmc_mod.CMD_TEMPLATE=macos_esbmc_template(patch_esbmc_template(esbmc_mod.CMD_TEMPLATE,a.esbmc_encoding,a.esbmc_solver),next((v for v in ('6.10','7.0') if a.esbmc_bin and f'esbmc-{v}/' in a.esbmc_bin),'8'))
    esbmc_mod.ESBMCChecker._process_output=lambda self,output: parse_esbmc_input_values(output,a.esbmc_encoding.split('-')[0])
    if a.multi_property:
        esbmc_mod.CMD_TEMPLATE=esbmc_mod.CMD_TEMPLATE.replace(' 2>&1',' --multi-property 2>&1')
    if a.esbmc_bin:
        esbmc_mod.CMD_TEMPLATE=esbmc_mod.CMD_TEMPLATE.replace('@esbmc',a.esbmc_bin,1)
    if a.multi_property or a.pairwise:
        # Several traces per call: one counterexample per trace, all replayed by the loop.
        import numpy as np
        import ceg4n.ceg4n as core
        from ceg4n_compat import multi_counterexample_loop, pairwise_harness, split_counterexamples
        esbmc_mod.ESBMCChecker._process_output=lambda self,output: [np.array(x) for _,x in split_counterexamples(output)]
        core.Iteration.loop=multi_counterexample_loop(core.CounterExample)
    if a.pairwise:
        prepare=esbmc_mod.ESBMCVerifier.prepare_benchmarks
        def pairwise_prepare(self,instance):
            prepare(self,instance)
            harness=self._get_benchmark_path(instance)/f"main_{instance.spec.spec_id.replace('.','_')}.c"
            harness.write_text(pairwise_harness(harness.read_text()))
        esbmc_mod.ESBMCVerifier.prepare_benchmarks=pairwise_prepare
    if a.witnesses:
        # Delta 06: several witnesses per property; the harness is rewritten before each call with the
        # neighborhoods of the spurious witnesses of that property excluded from the box.
        import numpy as np, torch
        import ceg4n.ceg4n as core
        from ceg4n_compat import exclusion_harness, search_near, split_counterexamples, trace_classes, witness_loop
        excluded, traces = {}, []
        def process(self,output):
            traces[:]=trace_classes(output)
            return [np.array(x) for _,x in split_counterexamples(output)]
        esbmc_mod.ESBMCChecker._process_output=process
        prepare_w=esbmc_mod.ESBMCVerifier.prepare_benchmarks
        def exclusion_prepare(self,instance):
            prepare_w(self,instance)
            points=excluded.get(instance.spec.spec_id)
            if points:
                harness=self._get_benchmark_path(instance)/f"main_{instance.spec.spec_id.replace('.','_')}.c"
                harness.write_text(exclusion_harness(harness.read_text(),points,a.exclusion_radius))
        esbmc_mod.ESBMCVerifier.prepare_benchmarks=exclusion_prepare
        def float32_search(self,point,spec):
            # Same networks as Iteration._is_valid (PyTorch, float32), loaded once per search.
            model=core.original_model_provider(self.benchmark).model.eval().to(dtype=torch.float32)
            quant=core.quantized_model_provider(self.benchmark).model.eval().to(dtype=torch.float32)
            def classes(x):
                with torch.no_grad():
                    t=torch.tensor(np.asarray(x,np.float32))
                    return model(t).numpy().argmax(1),quant(t).numpy().argmax(1)
            return search_near(point,spec.input_lower_bounds,spec.input_upper_bounds,a.exclusion_radius,classes)
        core.Iteration.loop=witness_loop(core.CounterExample,a.witnesses,a.exclusion_radius,excluded,
                                         float32_search if a.search_near else None,traces)
    print('Ajuste de compatibilidade ESBMC: template =',esbmc_mod.CMD_TEMPLATE,'| pares:',a.pairwise,
          '| testemunhas por propriedade:',a.witnesses or 1,'| raio de exclusão:',a.exclusion_radius if a.witnesses else '-',
          '| busca em float32:',a.search_near,flush=True)
if a.property_id:
    import ceg4n.ceg4n as core
    provider=core.properties_provider
    def selected_properties(benchmark):
        props=[p for p in provider(benchmark) if p["id"]==a.property_id]
        assert len(props)==1, "Property ID not found or ambiguous"
        return props
    core.properties_provider=selected_properties
    print("Propriedade fornecida selecionada:",a.property_id,flush=True)
config=ExperimentInstance(optimizer=OptimizationType(a.optimizer),verifier=VerifierType(a.verifier),equivalence=EquivalenceType(a.equivalence),benchmark=a.benchmark,strategy='DONT',objective=a.objective,size=a.size)
print('Configuração nativa:',config,flush=True)
run(config)
