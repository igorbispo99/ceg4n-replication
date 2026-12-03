# How this work relates to CEG4N

CEG4N is the work of Matos Jr., Bessa, Manino, Song and Cordeiro, and the authors made their implementation and data public. Everything in this repository exists because they did. Our contribution is deliberately modest: we re-ran their artifact, wrote down what we saw, and explored a few questions that came up along the way. Where our results differ from the paper, the cause may well be our setting (a newer ESBMC, other hardware, a different environment) rather than the original work; we could not rule that out, and we say so wherever it matters.

Colour code in all diagrams: **blue** = original work, used as published; **amber** = our adaptation so that the original runs in a newer environment; **green** = our additions (exploratory extensions).

## 1. Who did what

```mermaid
flowchart TB
    subgraph ORIG["Original work (Matos Jr. et al.), used as published"]
        P["CEG4N method and paper<br/>IEEE TCAD 2024"]
        A["Public artifact (Zenodo)<br/>CEG4N, NNEquiv, nnenum,<br/>networks, properties"]
    end
    subgraph REPL["Replication (this repository)"]
        C["Compatibility layer<br/>in-memory adjustments for ESBMC 8.x,<br/>pinned solver, output parsing"]
        T["Table I, Iris<br/>18 runs compared row by row<br/>with the paper"]
    end
    subgraph EXT["Extensions (our additions, exploratory)"]
        G["Greedy bit-width search"]
        S["Seed study"]
        V["ESBMC version comparison"]
        W["Analysis of spurious witnesses"]
        M["Multi-witness loop"]
    end
    A -- "run unmodified" --> C
    C --> T
    P -. "reference values" .-> T
    T -- "observations that raised<br/>further questions" --> EXT
    A -. "networks, properties,<br/>verifier interfaces" .-> EXT

    classDef orig fill:#E9F2F8,stroke:#00629B,stroke-width:1.2px,color:#1a1a1a;
    classDef adapt fill:#FDF1E7,stroke:#E87722,stroke-width:1.2px,color:#1a1a1a;
    classDef ext fill:#E8F5E9,stroke:#2E7D32,stroke-width:1.2px,color:#1a1a1a;
    class P,A orig;
    class C,T adapt;
    class G,S,V,W,M ext;
```

## 2. The original CEG4N cycle (as we understand it)

This is our summary of the method for orientation only; the paper is the authoritative description.

```mermaid
flowchart LR
    A["Original network f<br/>input boxes B<br/>H_CE starts as the box centres"] --> BS["Bit-width search<br/>NSGA-II, smallest storage<br/>that keeps the class of f<br/>on every point of H_CE"]
    BS --> Q["Quantization and export<br/>ONNX, C"]
    Q --> V["Verification<br/>one box at a time<br/>ESBMC or NNEquiv"]
    V -- "counterexample x*" --> D["Double check<br/>class of f and of the<br/>quantized net at x*"]
    D -- "valid: x* joins H_CE" --> BS
    D -. "spurious: discard,<br/>go to the next box" .-> V
    V -- "no valid<br/>counterexample" --> S(["S: success"])
    BS -- "no solution" --> QF(["QF: quantization failure"])
    V -- "time limit" --> TO(["TO: timeout"])

    classDef orig fill:#E9F2F8,stroke:#00629B,stroke-width:1.2px,color:#1a1a1a;
    classDef res fill:#002855,stroke:#002855,color:#ffffff;
    class A,BS,Q,V,D orig;
    class S,QF,TO res;
```

## 3. The same cycle with our additions marked

Nothing in the original cycle is removed. The green boxes are *alternatives or add-ons* that we tried in separate experiments, and the amber note marks where the replication needed an adjustment to run at all.

```mermaid
flowchart LR
    A["Original network f<br/>input boxes B<br/>H_CE = box centres"] --> BS["Bit-width search"]
    BS -- "original" --> NS["NSGA-II"]
    BS -. "alternative we tried" .-> GR["Greedy search<br/>deterministic, monotone"]
    NS --> Q["Quantization and export"]
    GR --> Q
    Q --> V["Verification<br/>ESBMC or NNEquiv"]
    V -. "needed to run ESBMC 8.x" .-> AD["Adapted flags and parsing<br/>solver pinned,<br/>interval analysis off on 8.5/8.6"]
    V -- "counterexample x*" --> D["Double check<br/>float32 class of f and f_q"]
    D -- "valid: x* joins H_CE" --> BS
    D -- "spurious, original behaviour:<br/>discard, next box" --> V
    D -. "spurious, our variant:<br/>exclude a small ball around x*<br/>and verify the box again" .-> EX["Multi-witness loop<br/>up to K calls per box"]
    EX -. "optional" .-> LS["float32 local search<br/>inside the excluded ball"]
    EX --> V
    LS --> D
    V -- "no valid<br/>counterexample" --> FZ["Independent check of the final bits<br/>float32 sampling and bisection"]
    FZ --> S(["S"])
    BS -- "no solution" --> QF(["QF"])
    V -- "time limit" --> TO(["TO"])

    classDef orig fill:#E9F2F8,stroke:#00629B,stroke-width:1.2px,color:#1a1a1a;
    classDef adapt fill:#FDF1E7,stroke:#E87722,stroke-width:1.2px,color:#1a1a1a;
    classDef ext fill:#E8F5E9,stroke:#2E7D32,stroke-width:1.2px,color:#1a1a1a;
    classDef res fill:#002855,stroke:#002855,color:#ffffff;
    class A,BS,NS,Q,V,D orig;
    class AD adapt;
    class GR,EX,LS,FZ ext;
    class S,QF,TO res;
```

## 4. From runs to reported numbers

```mermaid
flowchart LR
    R["Runs<br/>scripts/run_table1.py<br/>and extension scripts"] --> E["evidence/<br/>verbatim logs, C, ONNX,<br/>ESBMC output"]
    E --> SM["scripts/summarize_*.py"]
    SM --> RS["results/<br/>CSV tables"]
    RS --> DOC["docs/REPLICATION_RESULTS.md"]
    E --> TS["tests/<br/>replay counterexamples<br/>on the networks"]
    AR["Zenodo artifact<br/>checksum-verified download"] --> R
    PAPER["Paper values<br/>results/tabela1-artigo.csv"] --> SM

    classDef orig fill:#E9F2F8,stroke:#00629B,stroke-width:1.2px,color:#1a1a1a;
    classDef ext fill:#E8F5E9,stroke:#2E7D32,stroke-width:1.2px,color:#1a1a1a;
    class AR,PAPER orig;
    class R,E,SM,RS,DOC,TS ext;
```

## 5. How to read our findings

- **Replication first.** The Table I comparison (18 runs) is the core result; see [REPLICATION_RESULTS.md](REPLICATION_RESULTS.md). Sixteen of eighteen final statuses and twelve of eighteen bit-vectors agree with the paper, which we consider a reasonable reproduction given the environment differences listed in [METHODOLOGY.md](METHODOLOGY.md#deviations-from-the-original-setup).
- **Observations, not verdicts.** The remarks about spurious witnesses and about the box of property 2.05 at r = 0.05 are observations from our setting and our float32 reference. They may not hold for the authors' exact environment, and they say nothing about the other benchmarks of the paper. We offer them in case they are useful, and we would be glad to be corrected.
- **Extensions are exploratory.** The greedy search and the multi-witness loop were tried on the same small benchmark that motivated them. They are ideas to discuss, not improvements we claim over CEG4N.
- **Thanks.** To the authors for releasing their artifact and for a method that was interesting enough to study closely.
