# Limitations and scope

RefineEquiv's user-facing CLI currently supports original-versus-quantized top-1 checks on the three Iris networks and the artifact's input boxes. It depends on the downloaded CEG4N artifact and external verifier tooling. General verification of two user-supplied networks is not exposed by this interface. Process completion and a loop-reported success must be interpreted as described in [USAGE.md](USAGE.md#reading-results).

1. **Scope.** Only the Iris benchmarks of Table I (3 networks, 3 radii) were replicated. The other benchmarks of the paper (Seeds, MNIST, ACAS Xu and others) were not run.
2. **Artifact vs paper.** The Zenodo deposit predates the TCAD paper and is not a Git checkout; it may not contain everything behind every number of the published version. See [PROVENANCE](PROVENANCE.md).
3. **Environment.** Modern ESBMC (8.x), pinned modern wheels and different hardware replace the authors' environment. Wall-clock results, especially timeouts, are not comparable with the paper.
4. **Single seed.** Table I rows use seed 7777. NSGA-II was probed with 11 seeds only with NNEquiv; the ESBMC seed study is limited to `iris_10x2`, r = 0.05, three seeds.
5. **Quantization mapping.** All findings hold for the artifact's symmetric per-layer mapping with a shared weight/bias scale.
6. **Float32 as ground truth.** "Genuine" and "spurious" are decided by float32 execution of the original and quantized networks (ONNX Runtime and PyTorch), which can disagree at margins near 1e-6; a point is only as reliable as that reference. Six recorded NNEquiv counterexamples of `iris_4x2` (r = 0.05) have a margin of about 1.3e-6 on the original network; on a GitHub-hosted CI runner both ONNX Runtime and PyTorch break that tie the other way from the recording machines, so those replay tests are reported as `xfail` (hardware-dependent) instead of passing. Counterexamples with margins this small should not be counted as robust.
7. **Findings are unconfirmed by the authors.** Our observation that float32 counterexamples exist for the successes at r = 0.05 comes from our setting and reference; it may not apply to the authors' exact environment. A technical note for the authors is drafted and not yet sent.
8. **Extensions are exploratory.** The greedy search and the multi-witness loop were evaluated on the same small benchmark that motivated them and carry no claim of generality.
9. **Table transcription.** `results/tabela1-artigo.csv` was transcribed by hand from the paper; verify before reuse.
10. **Language and naming.** Reports, notes and some CSV headers are in Portuguese; see the glossary in [EVIDENCE](EVIDENCE.md).
