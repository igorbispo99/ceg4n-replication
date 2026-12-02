"""Verificação independente do problema da fronteira na caixa 2.05 (r = 0,05).

Usa apenas arquivos versionados em evidence/ (redes ONNX, programas C e históricos do CEG4N) e
numpy + onnx + onnxruntime; não depende de vendor/, do PyTorch nem de scripts/falsify.py.

1. Reimplementa o quantizador do artefato (escala simétrica por camada, compartilhada por pesos e
   vieses, inteiros em [-2^(b-1), 2^(b-1)-1]) e confere que ele reproduz bit a bit as redes
   quantizadas exportadas pelo CEG4N.
2. Lê as 9 caixas dos programas C verificados pelo ESBMC e mede, por amostragem, as classes da
   rede original em cada uma.
3. Para os bits dos sucessos do artigo com r = 0,05, estima o volume da caixa 2.05 em que as
   duas redes discordam e procura uma testemunha com margem grande nas duas redes, confirmada
   em ONNX Runtime e em aritmética racional exata.
4. Analisa os contraexemplos descartados como espúrios nas execuções S*.

Uso: python scripts/verifica_fronteira.py  (cerca de 5 min; saída em results/verificacao-fronteira.txt)
"""
import glob, json, pathlib, re, tempfile
from fractions import Fraction

import numpy as np
import onnx
import onnxruntime as ort
from onnx import numpy_helper

ROOT = pathlib.Path(__file__).resolve().parents[1]
EV = ROOT/'evidence'/'table1'
NETS = ['iris_4x2', 'iris_10x2', 'iris_15x2']
RNG = np.random.default_rng(2026)
TMP = pathlib.Path(tempfile.mkdtemp())


def original_path(net):
    return EV/f't1-esbmc-{net}-r005'/'original'/f'{net}.onnx'


def weights(path):
    init = {t.name: numpy_helper.to_array(t) for t in onnx.load(str(path)).graph.initializer}
    return [(init[f'Gemm_{i}.weight'], init[f'Gemm_{i}.bias']) for i in range(3)]


def forward(layers, x, dtype=np.float32):
    h = np.asarray(x, dtype)
    for i, (w, b) in enumerate(layers):
        h = h @ w.astype(dtype).T + b.astype(dtype)
        if i < len(layers) - 1:
            h = np.maximum(h, 0)
    return h


def quantize(layers, bits):
    out = []
    for (w, b), n in zip(layers, bits):
        s = np.float32(2 * max(np.abs(w).max(), np.abs(b).max()) / (2**n - 1))
        f = lambda a: (np.clip(np.round(a / s), -2**(n - 1), 2**(n - 1) - 1) * s).astype(np.float32)
        out.append((f(w), f(b)))
    return out


def export(net, layers):
    model = onnx.load(str(original_path(net)))
    values = {f'Gemm_{i}.{k}': v for i, (w, b) in enumerate(layers) for k, v in (('weight', w), ('bias', b))}
    for t in model.graph.initializer:
        t.CopyFrom(numpy_helper.from_array(values[t.name], t.name))
    path = TMP/f'{net}-{abs(hash(str(values)))}.onnx'
    onnx.save(model, str(path))
    return path


_sessions = {}
def onnx_run(path, x):
    if path not in _sessions:
        _sessions[path] = ort.InferenceSession(str(path))
    s = _sessions[path]
    name = s.get_inputs()[0].name
    return np.concatenate([s.run(None, {name: r[None].astype(np.float32)})[0] for r in np.atleast_2d(x)])


def exact(layers, x):
    """Saídas em aritmética racional exata (pesos e entrada são valores float32 exatos)."""
    h = [Fraction(float(v)) for v in x]
    for i, (w, b) in enumerate(layers):
        h = [sum((Fraction(float(w[r, c])) * h[c] for c in range(w.shape[1])), Fraction(float(b[r])))
             for r in range(w.shape[0])]
        if i < len(layers) - 1:
            h = [max(v, Fraction(0)) for v in h]
    return h


def top(h):
    s = sorted(h)
    return max(range(len(h)), key=lambda k: h[k]), float(s[-1] - s[-2])


def margin(y):
    s = np.sort(y, axis=-1)
    return s[..., -1] - s[..., -2]


def box(prop, r):
    text = (EV/f't1-esbmc-iris_4x2-r00{r}'/'abstractions/esbmc/iris_4x2'/f'main_{prop}_0{r}.c').read_text()
    get = lambda k: np.array([float(v) for v in re.search(
        k + r'\[BATCH\]\[WIDTH\] = \s*\{\{(.*?)\}\}', text, re.S).group(1).split(',')], np.float32)
    return get('lower_bounds'), get('upper_bounds')


def sample(lo, hi, n):
    return RNG.uniform(lo, hi, (n, lo.size)).astype(np.float32)


def disagreement_volume(o, q, lo, hi, n, chunk=2_000_000):
    k = 0
    for start in range(0, n, chunk):
        x = sample(lo, hi, min(chunk, n - start))
        k += int((forward(o, x).argmax(1) != forward(q, x).argmax(1)).sum())
    return k, n


def robust_witness(o, q, lo, hi, n=400_000, steps=3000):
    """Ponto da caixa em que as classes diferem, maximizando a menor das duas margens."""
    def score(p):
        yo, yq = forward(o, p), forward(q, p)
        return np.where(yo.argmax(1) != yq.argmax(1), np.minimum(margin(yo), margin(yq)), -1)
    x = sample(lo, hi, n)
    s = score(x)
    if s.max() < 0:
        return None
    best, value, step = x[s.argmax()], s.max(), 0.01
    for _ in range(steps):
        p = np.clip(best + RNG.normal(0, step, (64, lo.size)), lo, hi).astype(np.float32)
        sp = score(p)
        if sp.max() > value:
            best, value = p[sp.argmax()], sp.max()
        else:
            step = step * 0.97 if step > 1e-7 else 0.005
    return best


def history(run):
    files = glob.glob(str(EV/run/'upstream-output'/'history-*'/'*.json'))
    return json.loads(pathlib.Path(max(files, key=lambda f: int(re.search(r'iteration-(\d+)', f).group(1)))).read_text())


def main():
    orig = {n: weights(original_path(n)) for n in NETS}
    lo5, hi5 = box(2, 5)

    print('== 1. Quantizador reimplementado contra as redes exportadas pelo CEG4N ==')
    for run, net in [('t1-esbmc-iris_4x2-r005', 'iris_4x2'), ('t1-nnequiv-iris_4x2-r005', 'iris_4x2'),
                     ('t1-esbmc-iris_10x2-r005', 'iris_10x2'), ('t1-nnequiv-iris_10x2-r005', 'iris_10x2'),
                     ('t1-nnequiv-iris_15x2-r005', 'iris_15x2')]:
        bits = history(run)['bits_sequence']
        mine, theirs = quantize(orig[net], bits), weights(EV/run/'quantized'/f'{net}.onnx')
        diff = max(np.abs(a - c).max() for (w, b), (v, d) in zip(mine, theirs) for a, c in ((w, v), (b, d)))
        print(f'{run:28s} bits {bits}: max |diferença| = {diff}')
    x = sample(lo5, hi5, 2000)
    print('forward numpy x ONNX Runtime (rede original):',
          max(float(np.abs(forward(orig[n], x) - onnx_run(original_path(n), x)).max()) for n in NETS))

    print('\n== 2. Classes da rede original em cada caixa (200 mil amostras; 1 milhão na 2.05) ==')
    for net in NETS:
        cells = []
        for r in (1, 3, 5):
            for p in (1, 2, 3):
                lo, hi = box(p, r)
                c = forward(orig[net], sample(lo, hi, 1_000_000 if (p, r) == (2, 5) else 200_000)).argmax(1)
                u, k = np.unique(c, return_counts=True)
                cells.append(f'{p}.0{r} ' + '/'.join(f'c{a}:{b / c.size:.4%}' for a, b in zip(u, k)))
        print(net, ' | '.join(cells))

    print('\n== 3. Sucessos do artigo com r = 0,05 (caixa 2.05) ==')
    paper = [('iris_4x2', 'ESBMC', [12, 10, 10]), ('iris_4x2', 'NNEQUIV', [4, 2, 3]),
             ('iris_10x2', 'ESBMC', [8, 7, 9]), ('iris_10x2', 'NNEQUIV', [3, 2, 4]),
             ('iris_15x2', 'NNEQUIV', [2, 2, 3])]
    for net, verifier, bits in paper:
        o, q = orig[net], quantize(orig[net], bits)
        k, n = disagreement_volume(o, q, lo5, hi5, 20_000_000 if bits[0] > 5 else 2_000_000)
        w = robust_witness(o, q, lo5, hi5)
        a, b = onnx_run(original_path(net), w[None])[0], onnx_run(export(net, q), w[None])[0]
        (eo, mo), (eq, mq) = top(exact(o, w)), top(exact(q, w))
        print(f'{net} {verifier:7s} {bits}: discordância em {100 * k / n:.5f}% da caixa ({k}/{n}); '
              f'testemunha {np.array2string(w, precision=7)} dentro da caixa: {bool(((w >= lo5) & (w <= hi5)).all())}')
        print(f'   exato: original c{eo} (margem {mo:.2e}), quantizada c{eq} (margem {mq:.2e}); '
              f'ONNX Runtime: c{a.argmax()} / c{b.argmax()}')
    for net, bits in [('iris_4x2', [3, 3, 3]), ('iris_4x2', [11, 14, 14])]:
        k, n = disagreement_volume(orig[net], quantize(orig[net], bits), lo5, hi5, 20_000_000 if bits[0] > 5 else 2_000_000)
        print(f'{net} {bits} (esta reprodução): discordância em {100 * k / n:.5f}% da caixa ({k}/{n})')

    print('\n== 4. Contraexemplos descartados como espúrios (execuções S* do delta 03) ==')
    for run, net in [('t1-esbmc-iris_4x2-r005', 'iris_4x2'), ('t1-nnequiv-iris_10x2-r005', 'iris_10x2'),
                     ('t1-nnequiv-iris_15x2-r005', 'iris_15x2')]:
        h = history(run)
        bits, q = h['bits_sequence'], quantize(orig[net], h['bits_sequence'])
        x = np.array(h['invalid_counter_examples'][0]['x'][0], np.float32)
        ho, hq = exact(orig[net], x), exact(q, x)
        (eo, mo), (eq, _) = top(ho), top(hq)
        a = onnx_run(original_path(net), x[None])[0]
        print(f'{run} bits {bits}: x* = {np.array2string(x, precision=7)}')
        print(f'   original exata {[f"{float(v):.7f}" for v in ho]} -> c{eo}, top-1 - top-2 = {mo:.2e}; '
              f'ONNX Runtime {a} -> c{a.argmax()}; quantizada exata -> c{eq}; x* é contraexemplo exato: {eo != eq}')
        nearest = 0.0 if eo != eq else None
        for rad in [1e-7, 3e-7, 1e-6, 3e-6, 1e-5, 3e-5]:
            if nearest is not None:
                break
            p = np.clip(x + RNG.uniform(-rad, rad, (100_000, 4)), lo5, hi5).astype(np.float32)
            d = forward(orig[net], p).argmax(1) != forward(q, p).argmax(1)
            for c in p[d][np.argsort(np.abs(p[d] - x).max(1))][:20]:
                if top(exact(orig[net], c))[0] != top(exact(q, c))[0]:
                    nearest = float(np.abs(c - x).max())
                    break
        print(f'   contraexemplo exato mais próximo de x*: distância L-infinito {nearest:.2e}')


if __name__ == '__main__':
    main()
