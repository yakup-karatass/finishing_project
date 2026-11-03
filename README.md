# MANET Virtual Node Routing Testbed

This repository tests three architecture variants that all use two Mamdani fuzzy-inference blocks in a five-node Docker UDP testbed. The variants and metric bundles are described in `architectures/architecture-options.md`; the Turkish decision report and results are in `reports/turkce_karar_raporu.md`.

Run `npm run check` for JavaScript syntax checks. To run the fuzzy-enabled virtual nodes, start Docker Desktop and use `powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-fuzzy-matrix.ps1`. The matrix runs 36 cases and preserves raw measurements under `data/`.

The previous graph model used synthetic data and has been removed from the active workflow. Its old results file is marked invalid for empirical comparison. Do not cite those values as measurements.
Cross-language C++20/Python 3.12/Node.js 24 test instructions and the SRS recommendation are in `reports/dil_teknoloji_karsilastirma_raporu.md`. Reproduce the nine-run matrix with `powershell.exe -ExecutionPolicy Bypass -File .\testbed\run-language-matrix.ps1 -Language all -RunSeconds 20 -Repeats 3`, then run `npm run summarize:language`.
