# Third-party notices

RefineEquiv is an extension of CEG4N, the work of João Batista P. Matos Jr., Iury Bessa, Edoardo Manino, Xidan Song and Lucas C. Cordeiro. The new project name identifies this repository's tooling and extensions; it does not change ownership or attribution of the original method, implementation or data.

Code contributed to this repository is MIT-licensed (see `LICENSE`) and documentation and data contributed here are CC BY 4.0 (`LICENSES/CC-BY-4.0.txt`). It builds on, and in places contains derivatives of, the third-party work below. Licenses were read from the sources named; items marked *unverified* were not confirmed from the primary source.

## 1. CEG4N experiments artifact (authors' implementation and data)

- Source: Zenodo [10.5281/zenodo.7126601](https://doi.org/10.5281/zenodo.7126601) v2, by João B. P. Matos Júnior; SHA-256 `5ae00031f93139285578c9f227fa637036068ac161a3aa5007933baba2749306`.
- License: the Zenodo record states **CC BY 4.0**; the `LICENSE` file inside the archive is the **MIT License**, reproduced below. We comply with both: attribution is given here and in `CITATION.cff`, and changes are described in `docs/PROVENANCE.md`.
- The artifact itself is not redistributed. Derived material that *is* committed: ONNX networks and property JSON copied from it (`evidence/selected-inputs/`, `evidence/*/original|quantized/`), C programs generated from those networks, and output files of runs of its code. These remain the authors' work as far as they derive from it.

```
MIT License

Copyright (c) 2022 João Batista Pereira Matos Júnior

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## 2. nnenum (bundled inside the artifact as `libs/nnenum`)

Contains source files with copyright headers of Stanley Bak (2018–2020). No license file ships in the artifact's copy. The upstream project's license was **not verified** here. We do not redistribute these files; if you redistribute the artifact, check the upstream terms. Cite the nnenum papers when using NNEquiv results.

## 3. NNEquiv / geometric path enumeration

NNEquiv in the artifact is derived from nnenum (see the artifact's `libs/nnequiv`; related work: Teuber et al., 2021, geometric path enumeration for equivalence verification). We did not verify which public NNEquiv repository the artifact corresponds to; a public repository named `samysweb/nnequiv` is listed as GPL-3.0 and another, `hariselef/NNequiv_Experiments`, as MIT, but neither was confirmed to be the artifact's origin. Nothing from them is included here.

## 4. ESBMC

Downloaded as official release binaries, not redistributed. ESBMC states that it is mainly distributed under the Apache License 2.0 and refers to its `COPYING` file for bundled components (it is based on CBMC, BSD-style, and some linked solvers have non-open or non-commercial terms). Check the license of the exact build you use. Project: https://github.com/esbmc/esbmc.

## 5. onnx2c

Built from source (commit `271d0e5`), not redistributed. Its `LICENSE.txt` is a short custom permissive license ("ONNX2C LICENSE"; not an SPDX identifier). Keep that file if you redistribute it. Project: https://github.com/kraiskil/onnx2c.

## 6. Python dependencies and tools

PyTorch, ONNX Runtime, NumPy, SciPy, pandas, scikit-learn, Platypus-Opt, swiglpk, psutil, pytest and others are installed from PyPI/PyTorch indexes, not redistributed; see `evidence/requirements-freeze.txt` for exact versions and consult each project for its license. Tectonic 0.17.0 and ttyd 1.7.7 are optional documentation tools downloaded with checksums.

## 7. Papers

The papers cited in `docs/` and `CITATION.cff` are not included in this repository (copyright remains with their publishers/authors). Use the DOI or arXiv links.

## 8. Slide theme

`seminar/latex/seminario-final.tex` uses a university colour palette and the logo file `figuras/ufam-brasao.png` of the Universidade Federal do Amazonas (UFAM). The logo is kept at the maintainer's decision; it remains UFAM's trademark and is **not** covered by this repository's licenses. Remove it before reusing the slides elsewhere.
