"""Figura vetorial do problema da fronteira: corte 2D real da caixa 2.05 (r = 0,05) em iris_4x2.

Traça, por bissecção, a fronteira entre as classes 1 e 2 da rede original e da rede quantizada com os bits
do artigo [12,10,10], e amplia um trecho para mostrar a faixa de contraexemplos entre as duas.
Usa as funções de scripts/verifica_fronteira.py (só evidence/, numpy, onnx e matplotlib).

Uso: python scripts/figura_fronteira.py  ->  seminar/latex/figuras/fronteira-205.pdf
"""
import pathlib, sys

import numpy as np
import matplotlib
matplotlib.use('pdf')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import ConnectionPatch, Rectangle

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from verifica_fronteira import ROOT, box, forward, original_path, quantize, weights

NAVY, ORANGE, LIGHT = '#002855', '#E87722', '#dbe9f2'
I, J = 1, 2                       # eixos do corte: x2 (largura da sépala) e x3 (comprimento da pétala)
FIXED = {0: 0.7194444, 3: 0.5916667}  # x1 e x4 fixos no corte (x4 no limite superior da caixa)
BITS = [12, 10, 10]


def fonts():
    for path in sorted(pathlib.Path('/').glob('usr/share/**/texgyreheros-*.otf')):
        font_manager.fontManager.addfont(str(path))
    plt.rcParams.update({'font.family': 'TeX Gyre Heros', 'font.size': 8, 'pdf.fonttype': 42,
                         'axes.linewidth': 0.6, 'mathtext.fontset': 'custom',
                         'mathtext.rm': 'TeX Gyre Heros', 'mathtext.it': 'TeX Gyre Heros:italic'})


def points(x, y):
    p = np.zeros((len(x), 4))
    p[:, I], p[:, J] = x, y
    for k, v in FIXED.items():
        p[:, k] = v
    return p.astype(np.float32)


def boundary(layers, xs, y0, y1):
    """y em que a saída 1 iguala a saída 2, para cada x (bissecção em float32)."""
    diff = lambda y: (lambda z: z[:, 1] - z[:, 2])(forward(layers, points(xs, y)))
    a, b = np.full(xs.shape, y0, float), np.full(xs.shape, y1, float)
    sa = np.sign(diff(a))
    for _ in range(60):
        m = (a + b) / 2
        left = np.sign(diff(m)) == sa
        a, b = np.where(left, m, a), np.where(left, b, m)
    return (a + b) / 2


def main():
    fonts()
    lo, hi = box(2, 5)
    o = weights(original_path('iris_4x2'))
    q = quantize(o, BITS)
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(5.4, 2.45), gridspec_kw={'wspace': 0.42})

    xs = np.linspace(lo[I], hi[I], 600)
    yo, yq = boundary(o, xs, lo[J], hi[J]), boundary(q, xs, lo[J], hi[J])
    inside = (yo > lo[J] + 1e-6) & (yo < hi[J] - 1e-6)
    a1.fill_between(xs[inside], yo[inside], hi[J], color=LIGHT, lw=0)
    a1.plot(xs[inside], yo[inside], color=NAVY, lw=1.3)
    a1.plot(xs[inside], yq[inside], color=ORANGE, lw=1.1, ls=(0, (4, 2)))
    a1.set_xlim(lo[I], hi[I]); a1.set_ylim(lo[J], hi[J])
    a1.text(0.06, 0.08, 'classe 1', transform=a1.transAxes, color=NAVY)
    a1.text(0.94, 0.88, 'classe 2', transform=a1.transAxes, color=NAVY, ha='right')
    a1.set_xlabel('$x_2$  (largura da sépala)'); a1.set_ylabel('$x_3$  (comprimento da pétala)')
    a1.set_title('caixa 2.05 (corte 2D), iris_4x2', fontsize=8, color=NAVY, pad=4)

    xc, w = 0.3334, 0.00016
    zx = np.linspace(xc - w / 2, xc + w / 2, 800)
    zo, zq = boundary(o, zx, lo[J], hi[J]), boundary(q, zx, lo[J], hi[J])
    yc, h = np.interp(xc, zx, zo), w * 0.62
    a2.fill_between(zx, np.minimum(zo, zq), np.maximum(zo, zq), color=ORANGE, alpha=0.55, lw=0)
    a2.fill_between(zx, np.maximum(zo, zq), yc + h, color=LIGHT, lw=0)
    a2.plot(zx, zo, color=NAVY, lw=1.3); a2.plot(zx, zq, color=ORANGE, lw=1.1, ls=(0, (4, 2)))
    a2.set_xlim(xc - w / 2, xc + w / 2); a2.set_ylim(yc - h, yc + h)
    a2.set_title(f'ampliação ≈ {(hi[I] - lo[I]) / w:.0f}×', fontsize=8, color=NAVY, pad=4)
    a2.annotate('contraexemplos\ngenuínos', xy=(xc + w * 0.18, np.interp(xc + w * 0.18, zx, (zo + zq) / 2)),
                xytext=(xc - w * 0.45, yc + h * 0.55), fontsize=7.5, color='#a14f0d',
                arrowprops=dict(arrowstyle='-|>', color='#a14f0d', lw=0.7, mutation_scale=7))
    for ax in (a1, a2):
        ax.tick_params(labelsize=6.5, width=0.5, length=2.2)
        for s in ax.spines.values():
            s.set_color('#555555')
    a2.ticklabel_format(useOffset=False)
    a2.xaxis.set_major_locator(plt.MaxNLocator(3)); a2.yaxis.set_major_locator(plt.MaxNLocator(4))
    a1.add_patch(Rectangle((xc - w / 2, yc - h), w, 2 * h, fill=False, ec='#222', lw=0.7))
    for p1, p2 in [((xc + w / 2, yc + h), (xc - w / 2, yc + h)), ((xc + w / 2, yc - h), (xc - w / 2, yc - h))]:
        fig.add_artist(ConnectionPatch(p1, p2, 'data', 'data', axesA=a1, axesB=a2, color='#888', lw=0.5))

    # A faixa sombreada é de fato contraexemplo: no meio dela as classes diferem.
    mid = points(zx, (zo + zq) / 2)
    band = np.abs(zq - zo) > 1e-7
    assert (forward(o, mid).argmax(1) != forward(q, mid).argmax(1))[band].all()

    out = ROOT/'seminar'/'latex'/'figuras'/'fronteira-205.pdf'
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches='tight', pad_inches=0.02)
    print(out)


if __name__ == '__main__':
    main()
