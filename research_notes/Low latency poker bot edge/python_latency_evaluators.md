# Python latency engineering for a sub-1 ms poker bot: hand evaluators, equity tables, small models, micro-costs

**Reading guide for the report writer.** Three kinds of numbers appear below and are labelled each time:

- **Published** = taken from a web source (URL given), with that source's hardware.
- **Local measurement** = I ran it during this research on an **Apple M2, CPython 3.13.12 (conda-forge), NumPy 2.2.6, scikit-learn 1.8.0, PyTorch 2.10.0, BLAS threads forced to 1**. This is NOT the target environment (CPython 3.12, unknown server CPU). Treat as order-of-magnitude; a typical cloud x86 vCPU is often 1.5-3x slower per thread than an M2 (that multiplier is my estimate, not measured). Scripts: `/private/tmp/claude-501/-Users-tony-Library-Application-Support-Claude-scratch-workspaces-b99375ee-f8a0-4c50-b4df-a125cce227d8-870677d7-54f7-466a-81bb-28e90eb0c317-scratch-2026-11-11-8ff1bc/0cf9925e-55ef-4b2f-9d06-ce54dde1ef63/scratchpad/bench.py`, `bench_ml.py`, `bench_load.py` in the same directory.
- **Estimate** = my reasoning, no measurement.

Not installed locally, therefore **not measured by me**: eval7, treys, Numba, LightGBM, XGBoost, ONNX Runtime. I did not install them (no downloads without permission). Their numbers below are published-only or estimates.

---

## 1. Hand evaluators: speed, table sizes, and what is usable without compiled extensions

### Takeaway
Compiled evaluators run 50-1,500 million evals/s, but none of the C/C++ ones can be uploaded; in the bot the realistic choices are preinstalled eval7 (Cython; no published timing found, estimated ~1 µs per call), a Numba-jitted evaluator (if compile/caching works in the sandbox), or pure Python (measured ~2.8 µs per 7-card eval on an M2). Small-table evaluators (OMPEval ~200 kB, PHEvaluator ~100-650 kB) beat the huge Two Plus Two table on random-order access because of cache misses, which matters if the table is ported to NumPy.

### Cited Findings

**Compiled (C/C++) evaluators, published**
- OMPEval benchmark, millions of 7-card evals/s, single thread, Intel 3770K, GCC 5.1 64-bit: sequential enumeration OMPEval 775, SKPokerEval 223, Two Plus Two 1,588, ACE 80; random hands from a 7xuint8 array ("Rand1") OMPEval 272, SKPokerEval 146, **Two Plus Two 19**, ACE 43; random pre-built Hand objects OMPEval 520. — [OMPEval README](https://github.com/zekyll/OMPEval)
- OMPEval uses ~200 kB of lookup tables, initialised in ~10 ms; perfect hashing shrinks its main table from 36 MB to 200 kB. — [OMPEval README](https://github.com/zekyll/OMPEval)
- The Two Plus Two collapse from 1,588 M/s (sequential) to 19 M/s (random order) is in the same table: the big table is only fast when access is cache-friendly. — [OMPEval README](https://github.com/zekyll/OMPEval)
- PHEvaluator (PokerHandEvaluator, perfect hash), Google Benchmark dated 2023-09-02 on a 12-CPU 2.6 GHz machine (model not named): all 133,784,560 7-card hands in 2,229.7 ms (~16.7 ns/eval, ~60 M/s); all 5-card hands 33.41 ms (~12.9 ns); random 7-card ~17.8 ns/eval (~56 M/s); random PLO4 ~30.5 ns, PLO5 ~33 ns, PLO6 ~34 ns. Per-eval figures are derived from the page's batch totals. — [PHEvaluator README](https://github.com/HenryRLee/PokerHandEvaluator)
- PHEvaluator memory (pmap): 5-card lib 60 KB, 6-card 84 KB, 7-card 144 KB, combined 5-7 lib 648 KB; Omaha tables are much larger (PLO4 ~30.5 MB, PLO5 ~112 MB, PLO6 ~353 MB). README describes ~100 KB for 7-card evaluation. — [PHEvaluator README](https://github.com/HenryRLee/PokerHandEvaluator)
- PHEvaluator ships a Python package (`pip install phevaluator`) supporting 5/6/7-card and Omaha; the README gives no Python benchmark and does not state whether it is pure Python. — [PHEvaluator README](https://github.com/HenryRLee/PokerHandEvaluator)
- A Two Plus Two-table evaluator in Node.js reports ~22 M hands/s on a quad-core 2.7 GHz MacBook Pro. — [poker-evaluator README](https://cdn.jsdelivr.net/npm/poker-evaluator@2.1.1/README.md)
- A Go Two Plus Two-style port reports ~79 M 5-card evals/s (~47 cycles) and ~50 M 7-card evals/s (~73 cycles) on one core. — [paulhankin/poker](https://github.com/paulhankin/poker)
- The Two Plus Two evaluator is a generated `HandRanks.dat` state-machine table built (by `generate_table.cpp`) on top of the Cactus Kev / Paul Senzee evaluator; any language that can read the file can use it. — [TwoPlusTwoHandEvaluator repo](https://github.com/tangentforks/TwoPlusTwoHandEvaluator)
- Cactus Kev's scheme maps every 5-card hand to one of 7,462 distinct ranks; Paul Senzee replaced its final search with a perfect hash, and for a direct 7-card index he estimated a 266 MB table at 2 bytes/entry. — [Senzee, "Some Perfect Hash"](https://senzee.blogspot.com/2006/06/some-perfect-hash.html); [Senzee, "7"](https://senzee.blogspot.com/2007/01/7.html)
- A competition C++ evaluator supporting 5-8 cards (GTO Wizard's MIT Pokerbots 2024 entry) reaches ~400 M random hands/s single-threaded on an M3 Max. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)

**Python-callable evaluators, published**
- eval7: Cython evaluator based on Anonymous7's code, in turn based on Keith Rule's evaluator. `eval7.evaluate(list_of_Card)` takes 5-7 cards and returns an integer (examples: 17025648 for a pair, 67305472 for a straight); `eval7.handtype(v)` names the category. The `Deck` class is pure Python and is described as fine for "quick lightweight simulations, but ... too slow for full range vs. range equity calculations". README lists Python 3.5-3.8 and gives **no benchmark numbers**. — [pyeval7 README](https://github.com/julianandrews/pyeval7)
- eval7 also exposes Cython equity functions `py_hand_vs_range_exact`, `py_hand_vs_range_monte_carlo`, `py_all_hands_vs_range` (no weighted ranges; "could probably benefit from optimization") and a `HandRange` range-string parser. These are two-hole-card hold'em specific. — [pyeval7 README](https://github.com/julianandrews/pyeval7)
- treys/deuces (pure Python, Cactus Kev-style prime-product lookup): the deuces/treys description says it "won't beat a C implementation (~250k eval/s)". — [treys on PyPI/GitHub](https://github.com/ihendley/treys); [deuces](https://github.com/worldveil/deuces)
- PokerKit docs benchmark, one core of an Intel i7-1255U, Python 3.11.5: PokerKit 1,016,740 hands/s, treys 3,230,966 hands/s for "the standard hand" (card count not stated). — [PokerKit evaluation docs](https://pokerkit.readthedocs.io/en/latest/evaluation.html)
- Conflict: 3.2 M/s (~310 ns/eval) for pure-Python treys in the PokerKit docs vs. ~250 k/s in the treys/deuces self-description. The PokerKit number is plausible only for a 5-card dict lookup; a 7-card treys eval loops over 21 five-card combinations, so do not assume 3 M/s for 7 cards. — [PokerKit docs](https://pokerkit.readthedocs.io/en/latest/evaluation.html); contradicted by [deuces README](https://github.com/worldveil/deuces)
- A Python/Cython 5-card classifier advertises ~200 K evals/s. — [kmanley/hands](https://github.com/kmanley/hands)

**Local measurement (Apple M2, CPython 3.13.12)**
- A straightforward pure-Python 7-card evaluator (rank counts + suit bitmasks, no tables, ints 0-51 as cards) ran at **2.83 µs/eval (~353,000 evals/s)**; output category frequencies matched the known 7-card distribution (pair 44.5%, two pair 23.4%, high card 17.0%, ...). — local benchmark `bench.py` (path in reading guide)

### Inferences
- "No compiled extensions in the upload" rules out shipping OMPEval, PHEvaluator's C library, SKPokerEval or a C Two Plus Two reader. Usable: eval7 (preinstalled), Numba-compiled Python (preinstalled JIT, source is plain Python), NumPy table lookups, pure Python. Whether `phevaluator` or `treys` are installed is not covered by the allowed-library list, so assume not; both are small enough to vendor as source if pure Python (unverified for phevaluator).
- Estimate: `eval7.evaluate` on a prebuilt list of `Card` objects costs roughly 0.5-2 µs per call in CPython (Cython function call + list unpack + the C evaluator's tens of ns). I found no published figure; measure it on the target box.
- Estimate: a Numba `@njit` port of a perfect-hash or rank-count evaluator should approach C speeds (tens of ns/eval) inside a jitted loop, so the jitted Monte Carlo loop, not the per-eval call from Python, is the unit to optimise.
- Porting the Two Plus Two table to NumPy is a poor fit: ~130 MB file (see Gaps), 7 chained random lookups each a cache miss (19 M/s even in C per OMPEval's Rand1 row), and NumPy scalar indexing costs ~40 ns each from Python (section 5), so ~0.3 µs+ per hand from Python with a large memory/load penalty. A ~100-650 KB perfect-hash table (PHEvaluator-style) in a NumPy array or Python list is the better table design for Python/Numba.
- For a variant with non-standard hand sizes (e.g. 8 cards available), eval7 accepts only 5-7 cards per the README examples; best-of-8 would need C(8,7)=8 eval7 calls or a custom evaluator (rank-count style evaluators extend to any card count trivially).

### Gaps
- No published microseconds-per-call figure for `eval7.evaluate` was found (README, PyPI, search). Must be measured on target hardware.
- Two Plus Two table size: I recall 32,487,834 four-byte entries (~124 MiB / ~130 MB) but could not confirm it from a fetched source; Cactus Kev's own page (suffe.cool) failed with an expired certificate.
- No Numba or NumPy evaluator benchmark from a citable source was found.
- phevaluator Python package speed and whether it is pure Python: not stated in README.

---

## 2. Equity: Monte Carlo cost in Python, standard precomputed tables, postflop bucketing

### Takeaway
Online Monte Carlo in Python buys only on the order of 100-300 samples per millisecond (measured 128-139/ms pure Python on an M2; eval7 estimated ~200-400/ms), which gives a standard error of 3-5 equity points, so sub-millisecond bots should look equity up from precomputed tables (a list index is ~10-40 ns) and reserve any live sampling for tiny refinements.

### Cited Findings
- Local measurement: pure-Python Monte Carlo, hero vs one random opponent, `random.sample` + two pure-Python 7-card evals per trial: **7.8 µs/sample preflop, 7.2 µs/sample on the flop -> ~128-139 samples per ms** (so 1,000 samples ~7-8 ms). AA vs random came out 0.840 (sanity check vs the known ~85%). — local benchmark `bench.py`
- Local measurement: `random.sample(45-card list, 4)` costs p50 1.3 µs; sampling 7 cards costs 1.9 µs. The draw is a substantial share of each trial, not just the evaluator. — local benchmark `bench.py`
- eval7's pure-Python `Deck` (sample/shuffle/deal/peek) is described by its author as too slow for range-vs-range work; Cython equity helpers exist for hand-vs-range (exact and Monte Carlo). — [pyeval7 README](https://github.com/julianandrews/pyeval7)
- MIT Pokerbots 2024 (GTO Wizard entry): the contest gave bots 30 s per 1,000 hands, "only a few milliseconds to think per action"; even in C++ they precomputed a 1,755 x 1,326 matrix of equity differences (three-hole-card classes x two-card opponent hands, vs a uniform random range) rather than sampling live. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Same repo: their showdown counterfactual-value routine handles all 22,100 three-card hands (C(52,3)) by sorting (O(n log n)) then an O(n) sweep, running ~6,000 calculations/s in C++ when both players hold three cards. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Expected hand strength E[HS] is showdown equity vs a uniform opponent averaged over runouts; E[HS^2] averages the square of hand strength over runouts so that hands with high-variance futures (draws) score above made hands of equal mean. Hands are then bucketed by percentile, thresholds, or k-means on the metric. — [Moravcik thesis 2014](https://kam.mff.cuni.cz/~hladik/doc/mgr_2014_moravcik.pdf); [Analysis and Optimization of Deep Counterfactual Value Networks](https://arxiv.org/pdf/1807.00900)
- The research standard for postflop abstraction is potential-aware imperfect-recall abstraction: k-means over histograms of future equity using earth mover's distance (Ganzfried & Sandholm, AAAI 2014); later literature credits it as a component of DeepStack, Libratus and Pluribus. — [Ganzfried & Sandholm, AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/8816); [arXiv 2510.15094](https://arxiv.org/html/2510.15094v1)
- Lossless suit-isomorphism (Gilpin & Sandholm) groups hands that differ only by a suit relabelling; its compression is limited, which is why lossy bucketing followed. — [arXiv 2510.15094](https://arxiv.org/html/2510.15094v1)
- Local measurement: looking up a precomputed value costs p50 ~42 ns from a nested Python list (`tab[i][j]`), ~42 ns from a flat list, ~83 ns from a NumPy 2-D array (`tab[i, j]`). — local benchmark `bench.py`
- Local measurement: range-weighted equity as a vector op is cheap: `np.dot(row_of_1326_float32, weights)` 0.56 µs; `row.mean()` 3.1 µs; fancy-index 1,000 entries + mean 4.6 µs. — local benchmark `bench_load.py`

### Inferences
- Arithmetic (not sourced): Monte Carlo standard error is at most 0.5/sqrt(n): n=100 -> 5.0 points, n=300 -> 2.9, n=1,000 -> 1.6, n=10,000 -> 0.5. With ~130-400 samples/ms available, live MC inside 1 ms yields +/-3-5 points (1 s.e.), too noisy for thin decisions; a table built offline with 100k+ samples per cell has s.e. <= 0.16 points.
- Estimate for eval7-based MC: 2 eval7 calls (~1-2 µs total) + pure-Python card draw (~1.5-2 µs) + loop overhead -> roughly 3-5 µs/sample, i.e. ~200-350 samples/ms, 1,000 samples in ~3-5 ms. Not measured.
- Standard table sizes (arithmetic): 169 preflop classes (13 pairs + 78 suited + 78 offsuit); 169 x 9 opponents-count float32 table = 6 KB; 169 x 169 class-vs-class matrix = 28,561 entries (114 KB float32); 1,326 x 1,326 exact combo-vs-combo preflop matrix = 1.76 M entries (7 MB float32, 3.5 MB uint16); 1,755 x 1,326 (three-card class vs two-card hand) = 2.33 M entries (9.3 MB float32, measured file size).
- Typical cheap postflop lookup key for a sub-ms bot: (street, hand-strength bucket, potential/draw bucket, board-texture bucket) -> precomputed equity/action. E.g. 3 streets x 20 HS buckets x 5 draw classes x 10 textures = 3,000 cells. The live cost is then computing the bucket features (one eval + a few bit tests, a few µs) plus a ~50 ns lookup.
- River needs no sampling vs one opponent: enumerate the at most C(45,2)=990 opponent holdings; at ~1-3 µs per eval from Python that is 1-3 ms, too slow per call in pure Python but fine in a Numba loop or if cached per (hand, board) in the 64 KB state or a module-level dict.

### Gaps
- No citable source found in this session for the specific preflop ranking tables requested (Sklansky-Chubukov numbers, Chen formula, 169-class equity vs N random opponents). They are widely published and tiny (169 entries each), but I have no fetched URL; the report writer should treat their existence as common knowledge and their values as needing a source.
- No published "samples per millisecond with eval7" figure exists that I could find; MIT Pokerbots reference-bot repo landing page did not expose the Monte Carlo iteration count it uses.
- Exact canonical-hand counts from Waugh's "A Fast and Optimal Hand Isomorphism Algorithm" (I recall 1,286,792 flop, ~13.96 M turn, ~123 M river for hole+board with imperfect recall variants differing) were not confirmed by any fetched page; do not quote without checking the paper.

---

## 3. Precomputing equity tables for a NEW hold'em variant in 1-2 hours on a multi-core box

### Takeaway
Canonicalise hole cards by suit relabelling (3-card hands collapse from 22,100 to 1,755 classes), simulate offline with any tool (compiled code is fine offline; only the upload is restricted), store results as dense NumPy arrays (uint16 or float32) indexed by a canonical id, and load with `np.load` at import (measured ~1-2 ms for 5-9 MB); avoid million-entry pickled dicts (measured ~146 ms load and >42 MB RAM).

### Cited Findings
- Precedent for exactly this kind of variant (three hole cards via an auction mechanic): GTO Wizard's MIT Pokerbots 2024 bot precomputed a 1,755 x 1,326 matrix of "3v2 - 2v3" equity differences against a uniform random range, generated by C++ scripts in `csrc/scripts/`, and fitted within a 100 MB compressed-storage and 1 GB RAM limit. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Their offline simulation also tuned a heuristic directly (bidding 1.8x the equity-based bid beat multipliers from 0.5 to 2.5 in Monte Carlo), i.e. the precompute budget was used for parameter sweeps as well as tables. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Because they evaluated flop/turn terminal values as if the hand ended on that street, draws were undervalued and needed a heuristic boost: a caution that an equity table must be computed to the river (all remaining cards rolled out) to price draws. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Lossless suit isomorphism (rotating/relabelling suits to form equivalence classes) is the standard way to shrink tables with no information loss. — [arXiv 2510.15094](https://arxiv.org/html/2510.15094v1)
- Throughput available offline: 56-60 M 7-card evals/s per core (PHEvaluator), 272-520 M/s (OMPEval random), ~400 M/s (GTO Wizard evaluator, M3 Max). — [PHEvaluator](https://github.com/HenryRLee/PokerHandEvaluator); [OMPEval](https://github.com/zekyll/OMPEval); [mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Local measurement, storage and load (M2, SSD): 1,755 x 1,326 float32 `.npy` = 9.31 MB, `np.load` 2.1 ms; same as uint16 = 4.65 MB, load 0.86 ms; `np.savez_compressed` of random uint16 data gave no size win (4.66 MB) and loaded in 3.2 ms; `np.load(mmap_mode="r")` + first read 6.6 ms. — local benchmark `bench_load.py`
- Local measurement: a dict with 1,000,000 3-tuple keys -> float pickles to 17 MB, takes ~149 ms to dump and **~146 ms to `pickle.loads`**, and the dict's hash table alone is 42 MB (keys and values extra). A 169-entry dict unpickles in ~12 µs. Converting the 2.3 M-entry array to nested lists (`.tolist()`) takes ~43 ms. — local benchmark `bench_load.py`
- Numba's on-disk cache stores one `.nbi` index per function and one `.nbc` per compiled signature, so a jitted simulator need not recompile on every worker start if the cache directory is writable. — [Numba caching notes](https://numba.readthedocs.io/en/stable/developer/caching.html)

### Inferences
- Canonical class counts (my arithmetic; the 1,755 total matches the GTO Wizard matrix dimension): 2 hole cards -> 169 classes. 3 hole cards -> 286 unpaired rank sets x 5 suit patterns (1,430) + 156 pair+kicker x 2 (312) + 13 trips = **1,755**. Raw counts: C(52,2)=1,326; C(52,3)=22,100.
- Sampling plan (estimate): per-cell samples n set by target s.e. 0.5/sqrt(n): 10k -> 0.5 pts, 100k -> 0.16 pts, 1M -> 0.05 pts. Preflop table for a 3-card variant vs one random opponent: 1,755 classes x 100k samples = 175.5 M trials. At an estimated 3-5 µs/trial with eval7 in plain Python that is 530-880 core-seconds (under a minute on 32 cores with `multiprocessing`); in a Numba/C loop at an estimated 0.1-0.3 µs/trial it is under a minute on one core. So preflop tables are trivially within budget; the hour or two should go to postflop.
- Variant mechanics should be simulated inside the trial, not approximated: e.g. "three hole cards with a discard" needs a discard policy in the rollout (cheap policy: keep the best 2 of 3 by a preflop 169-table lookup, or evaluate all 3 keep-choices at showdown for an upper bound). Tables for both "before discard" (1,755 classes) and "after discard" (169 classes) states are needed. Extra community cards just change the number of cards drawn and the evaluator's card count.
- Postflop exhaustive tables explode (boards x classes), so within 1-2 hours use lossy keys: (street, made-hand category/strength percentile bucket, draw flags, board texture: paired/monotone/two-tone/connected) and estimate equity-to-river per bucket by sampling random (hand, board) situations, bucketing each, and averaging; 50-200 M sampled situations is feasible with a compiled inner loop. Store E[HS] and optionally E[HS^2] per bucket.
- Split work by seeding one RNG stream per process (`numpy.random.SeedSequence.spawn`), write one `.npy` shard per worker, and sum win/tie/count arrays at the end, so a crash loses one shard, and results can be extended by adding shards.
- Storage recommendation: dense arrays indexed by canonical id (uint16 scaled 0-65535 gives 0.0015% resolution at half the size of float32). For scalar lookups in the hot path, convert small tables to Python lists or `bytes`/`array` at import (list index ~9 ns vs NumPy scalar index ~41 ns, section 5) and keep big ones as NumPy. Keep id computation table-driven too (e.g. precomputed 52x52x52 -> class-id uint16 array, 140 KB).
- Since the process is forked after import, tables loaded at import are shared copy-on-write across copies; loading is paid once.

### Gaps
- I found no published "how to" for one-hour equity precomputation on new variants; the plan above is engineering inference anchored on the GTO Wizard precedent and measured load times.
- Upload size limits and whether data files (.npy) may accompany the code are unknown for this competition; if only `.py` source is allowed, tables must be embedded (e.g. base64/zlib bytes literal), which adds decode time at import (not measured).
- Numba throughput for a jitted MC loop was not measured (Numba not installed locally).

---

## 4. Small models: single-row inference latency and warm-up

### Takeaway
Hand-rolled NumPy forward passes (measured 4-12 µs for 2-3 hidden-layer MLPs, ~1 µs for a linear model) and ONNX Runtime (published 11-41 µs) or TorchScript/PyTorch (measured 10-31 µs) stay far under 200 µs; scikit-learn's simple estimators sit at 20-150 µs of mostly validation overhead, while sklearn tree ensembles (RandomForest ~3 ms, HistGradientBoosting ~1 ms p50 with a 40 ms max in my run) blow the budget. Every framework has a slow first call (0.3-8 ms measured), so warm up at import.

### Cited Findings

**Local measurement (Apple M2, CPython 3.13.12, sklearn 1.8.0, torch 2.10.0, 1 thread, 32 features, 1 row; p50 / p99 / max / first call)**
- NumPy manual logistic logits `W @ x + b`: 0.9 µs / 1.3 µs / 60 µs / first 3.6 µs. — local benchmark `bench_ml.py`
- NumPy manual MLP 32-64-64-3 (float32, `@` + in-place `np.maximum`): 4.3 µs / 6.0 µs / 38 µs / first 9.4 µs. Including list->array conversion and argmax: 5.1 µs p50. — local benchmark `bench_ml.py`, `bench.py`
- NumPy manual MLP 32-256-256-256-4: 12.0 µs / 14.3 µs / 104 µs / first 50 µs. — local benchmark `bench_ml.py`
- Pure-Python (no NumPy) MLP 32-16-4 using `sum(map(float.__mul__, ...))`: 24 µs p50, 33 µs p99. — local benchmark `bench.py`
- PyTorch `nn.Sequential` MLP 32-64-64-4: grad enabled 21.6 µs p50 (first call 8.3 ms); `torch.no_grad` 15.5 µs p50 / 34.8 µs p99 / **max 10.1 ms**; `torch.inference_mode` 15.7 µs / 22.6 µs / max 121 µs (first 520 µs); with `from_numpy` + `argmax` -> int 18.0 µs. — local benchmark `bench_ml.py`
- TorchScript (traced + frozen) same MLP: 10.5 µs p50 / 14.6 µs p99 / max 71 µs / first 324 µs. — local benchmark `bench_ml.py`
- PyTorch MLP 32-256-256-256-4, inference_mode: 30.8 µs p50 / 37.8 µs p99 / max 145 µs. — local benchmark `bench_ml.py`
- scikit-learn `predict_proba` on one row: LogisticRegression 30.6 µs / 50.5 µs / max 159 µs; DecisionTree(depth 8) 22.8 µs / 47.1 µs; MLPClassifier(64,64) 30.5 µs / 42.4 µs (first 618 µs); GradientBoostingClassifier(100 trees, depth 3) 236 µs / 363 µs / max 1.35 ms (first 4.0 ms); **RandomForest(100 trees, n_jobs=1) 3,087 µs p50**; **HistGradientBoosting(100 iters) 1,063 µs p50 / 5.0 ms p99 / max 39.6 ms**. — local benchmark `bench_ml.py`
- Import cost in my run: numpy 74 ms, sklearn estimators ~5.0 s (cold cache), torch ~1.0 s. Paid once at import, before the fork. — local benchmark `bench_ml.py`

**Published**
- scikit-learn single-row overhead (sklearn 0.22.2, 2020, IPython %timeit, hardware not stated): `LinearRegression.predict` 44.4 µs vs bare `np.dot` + intercept 1.38 µs (32x); `LogisticRegression.predict_proba` 153 µs vs 14.7 µs with a custom softmax; `StandardScaler.transform` 43 µs vs 1.7 µs; scaler+linear pipeline 97.6 µs vs 3.96 µs. Overhead comes from per-call input validation (2-D check, feature count, missing values) and scipy's `softmax`/`logsumexp`. — [Max Halford, "Speeding up scikit-learn for single predictions"](https://maxhalford.github.io/blog/speeding-up-sklearn-single-predictions)
- sklearn-onnx tutorial, batch size 1 (ensemble regressor, hardware not stated): scikit-learn 7.5-8.0 ms per call vs ONNX Runtime `InferenceSession` 41 µs; the pure-Python ONNX ReferenceEvaluator took 10.7 ms. The tutorial notes scikit-learn "is optimized for training, for batch prediction" and that the two converge for big batches. — [sklearn-onnx benchmark tutorial](https://onnx.ai/sklearn-onnx/auto_tutorial/plot_bbegin_measure_time.html)
- Gradient-boosted trees, batch size 1, NYC-taxi model, Intel i7-4770, minimum over 20,000 runs: LightGBM 52.31 µs, ONNX Runtime 11.00 µs, Treelite 28.03 µs, lleaves 9.61 µs (model size not stated). — [lleaves README](https://github.com/siboehm/lleaves)
- Profiling of single-observation RandomForest prediction found scikit-learn "is delayed by joblib which is not really useful for this small dataset". — [xadupre blog, 2019-12-04](https://xadupre.github.io/draft/mlprodict/blog/2019/2019-12-04_py-spy.html)
- LightGBM has a dedicated pre-configured single-row fast-predict path documented for the R package (`lgb.configure_fast_predict`); calls with different options fall back to the slow path. No equivalent Python `Booster.predict` switch was found in the results. — [LightGBM R docs](https://lightgbm.readthedocs.io/en/latest/R/reference/lgb.configure_fast_predict.html)

### Inferences
- Reliably under ~200 µs single-row (with warm-up, 1 thread): hand-rolled NumPy linear/MLP (1-15 µs); TorchScript or `nn.Module` under `inference_mode` (10-35 µs); ONNX Runtime for MLPs or tree ensembles (published 11-41 µs); sklearn LogisticRegression/DecisionTree/MLPClassifier (20-50 µs measured; 45-150 µs published on older versions/hardware); LightGBM native predict (published ~52 µs, min-of-runs so tails are unknown). Even after a 2-3x allowance for slower server CPUs these fit.
- Marginal or over budget: sklearn GradientBoosting 100 trees (~240 µs p50, ms tails); sklearn RandomForest and HistGradientBoosting (1-3 ms p50; avoid, or export to ONNX, or extract arrays and walk trees manually). XGBoost single-row via `Booster.predict` requires building a `DMatrix` per call, which I expect to cost 100+ µs (estimate; not measured); `inplace_predict` avoids that (estimate).
- For a tiny MLP the best choice is to train in PyTorch/sklearn offline, export weights to `.npy`, and run the forward pass by hand in NumPy: fastest measured, tightest tail, and no framework thread pools. The sklearn MLP hand-forward (4.3 µs) was 7x faster than `MLPClassifier.predict_proba` (30.5 µs) on identical weights.
- Warm-up effects observed: first PyTorch forward 8.3 ms and first `inference_mode` call 0.5 ms; first TorchScript call 0.3 ms (TorchScript's profiling executor can also re-optimise on the second call; warm with 10+ calls); first sklearn GBDT call 4 ms; first HistGB call 1.2 ms. Run 20-100 dummy predictions at import with the exact input shape/dtype used in production.
- The 10 ms max under `no_grad` and the 40 ms max for HistGradientBoosting (which uses OpenMP internally) in single runs are the kind of tail spikes that a p50 hides; set `torch.set_num_threads(1)`, `OMP_NUM_THREADS=1` before importing, and prefer code paths with no thread pool at all.
- Thread pools created before `fork()` are not inherited by children (only the forking thread survives), so a framework that spun up OpenMP/intra-op threads during import-time warm-up may re-create them or misbehave in the child; with all pools pinned to 1 thread this risk is minimised (inference; not tested here).

### Gaps
- LightGBM, XGBoost and ONNX Runtime were not installed locally, so no first-call or p99/max numbers for them; the published figures are means or minimums only.
- No published source gave ONNX Runtime session creation time or first-`run` latency; expect milliseconds and do it at import (estimate).
- XGBoost single-row latency: no citable number found.
- All local numbers are Apple M2 / Python 3.13; Python 3.12 on x86 will differ (direction: slower, magnitude unknown).

---

## 5. Python micro-costs, serialisation of state, Numba, GC, and measuring tail latency

### Takeaway
Core Python operations cost 10-70 ns each, so a 1 ms budget is roughly 10,000-30,000 simple operations; the 64 KB state blob costs ~1 µs to copy and should be read with `struct.unpack_from`/`np.frombuffer` (0.2-0.4 µs) rather than json (40-50 µs for 3 KB, with ms-level maxima observed). The largest tail-latency risks are a full garbage collection (28 ms measured with ~900k live objects; ~0 after `gc.freeze()`), first-call warm-ups, and Numba compiling in the child if its cache directory is not writable.

### Cited Findings

**Local measurement, tight-loop averages (Apple M2, CPython 3.13.12)** — all from local benchmark `bench.py`
- `dict[int]` lookup 20 ns; `dict[3-tuple]` with a prebuilt key 40 ns; building the 3-tuple and looking it up 60 ns; `dict[str]` (169 entries) 73 ns as measured; `hash()` of a 3-int tuple 16 ns.
- `list[i]` 9 ns; `bytes[i]` 14 ns; NumPy scalar index `arr[i]` 41 ns, `arr[i, j]` 49 ns, `arr.item(i)` 46 ns. NumPy scalar indexing is ~4-5x slower than list indexing.
- Python function call `g(1)` 23 ns; `time.perf_counter_ns()` 33 ns per call (so timing instrumentation is nearly free).
- Small-array NumPy overhead (p50): `x + x` on 8 elements 0.33 µs; `np.dot` on 8 elements 0.46 µs; `np.sum` on 8 elements 1.4 µs; `np.array(list_of_32_floats, dtype=float32)` 0.9 µs. Each NumPy call has a fixed ~0.3-1.5 µs cost regardless of size.

**Local measurement, state (de)serialisation, p50 / p99 / max over 20,000 calls** — local benchmark `bench.py`
- `json.dumps` of a ~3.4 KB state dict: 51 µs / 67 µs / **max 3.85 ms**; `json.loads`: 39 µs / 53 µs / max 1.17 ms.
- `pickle.dumps` (protocol 5) of the same state (~2 KB): 7.5 µs / 10 µs / max 62 µs; `pickle.loads`: 7.9 µs / 10.9 µs / max 73 µs.
- `struct.pack` of 1,024 uint16 (2 KB): 7.4 µs; `struct.unpack` of the same: 9.6 µs; `struct.unpack_from("<8H", buf, off)`: 0.17 µs (max 0.33 µs).
- 64 KB blob handling: `np.frombuffer(bytes, uint16)` 0.38 µs (zero-copy view); `.tobytes()` of 32,768 uint16 1.4 µs; `bytearray(64 KB bytes)` 1.1 µs; `bytes(bytearray)` 1.0 µs; padding a 2 KB payload to 65,536 bytes with `.ljust` 0.75 µs.

**Garbage collection**
- CPython triggers a generation-0 collection when allocations minus deallocations of tracked container objects exceed `threshold0`; older generations are examined after `threshold1`/`threshold2` younger collections; `gc.set_threshold(0)` or `gc.disable()` turns automatic collection off. — [Python 3.12 gc docs](https://docs.python.org/3.12/library/gc.html)
- Official fork advice: "call `gc.disable()` early in the parent process, `gc.freeze()` right before `fork()`, and `gc.enable()` early in child processes"; `gc.freeze()` moves all tracked objects to a permanent generation ignored by future collections, which also avoids copy-on-write page dirtying. — [Python 3.12 gc docs](https://docs.python.org/3.12/library/gc.html)
- `gc.callbacks` receives `phase` ("start"/"stop") and `info` (generation, collected, uncollectable), so collections can be timed from inside the process. — [Python 3.12 gc docs](https://docs.python.org/3.12/library/gc.html)
- Local measurement with ~900,000 live tracked container objects: `gc.collect(0)` 0.40 ms, `gc.collect(1)` 0.04 ms, **`gc.collect(2)` (full) 28.4 ms**; after `gc.freeze()` a full `gc.collect()` took 0.001 ms. (Python 3.13 reported thresholds (2000, 10, 10) in this build; 3.12's default is commonly cited as (700, 10, 10), which the fetched doc page did not confirm.) — local benchmark `bench.py`

**Numba**
- Numba's cache writes `.nbi` (index, one per function) and `.nbc` (object code, one per signature) files via pluggable locators: in-tree `__pycache__` next to the source, a user-wide cache directory, an IPython locator, and a locator for the directory in `NUMBA_CACHE_DIR`; order is configurable via `NUMBA_CACHE_LOCATOR_CLASSES`. — [Numba caching notes](https://numba.readthedocs.io/en/stable/developer/caching.html)
- Numba checks that a candidate cache directory is writable by creating a temporary file; when no locator is usable the error is "cannot cache function ...: no locator available for file ..."; setting `NUMBA_CACHE_DIR=/tmp/` is the commonly reported fix in containers. — [librosa issue thread](https://lightrun.com/answers/librosa-librosa-runtimeerror-cannot-cache-function-__shear_dense-no-locator-available-for-file-usrlocallibp); [Numba caching source](https://numba.readthedocs.io/en/0.58.1/developer/caching.html)
- Cache invalidation is keyed on the source file's modification; cached globals are frozen as compile-time constants; compiler changes are not auto-detected. — [Numba caching notes](https://numba.readthedocs.io/en/stable/developer/caching.html)
- With a warm cache, "cached functions have minimal overhead because no compilation is needed"; without one, functions recompile every session. — [Nixtla statsforecast numba cache guide](https://nixtlaverse.nixtla.io/statsforecast/docs/how-to-guides/numba_cache.html); [Numba discourse](https://numba.discourse.group/t/how-to-accelerate-import-of-site-package-using-numba-jit-functions/1961)

### Inferences
- Budget arithmetic: at ~20-70 ns per primitive operation, 1 ms is ~15,000-50,000 primitive operations on an M2, perhaps half to a third of that on a slower shared vCPU. A decision built from one evaluator call, a handful of table lookups, a 5 µs NumPy MLP and a `struct` state read/write totals ~10-30 µs, leaving 30-100x headroom; the engineering goal is therefore protecting the tail, not the median.
- State blob design: fixed-layout binary (struct or NumPy dtype view over the 64 KB string) is 100x cheaper than JSON and has no parse-time variance. Read only the fields needed with `unpack_from`; write by `np.frombuffer(bytearray)` in-place edits then `bytes()` (~1 µs). Pickle of a small dict (~8 µs each way) is acceptable but unpickling attacker-influenced bytes is unsafe in general, and pickle sizes are not fixed.
- Numba with a read-only upload directory: `cache=True` cannot write next to the source, so unless `NUMBA_CACHE_DIR` points to a writable location (and persists between process starts), the safe pattern is to force compilation at import by calling each jitted function once with representative argument types (explicit signatures in `@njit("...")` compile eagerly at decoration time). Because import happens once before forking, the compiled machine code is inherited by all forked copies and no child ever compiles. Compile cost is typically 0.1-several seconds per function (estimate; not measured here), paid at import only.
- Numba call overhead from Python (argument unboxing/boxing, type dispatch) is on the order of 100-300 ns for scalar args and more for arrays or lists (estimate; not measured, no citable figure found), so call one jitted function per decision that does the whole loop, never a jitted function per sample. Passing Python lists to njit functions triggers reflected-list conversion and is slow; pass NumPy arrays.
- GC policy for this setup: after import/warm-up call `gc.collect()` then `gc.freeze()` (so large tables are never scanned; measured 28 ms -> ~0), and either `gc.disable()` entirely in the decision path if the code creates no reference cycles, or run `gc.collect(0)` deliberately at a safe point (e.g. end of hand). Reference counting still frees non-cyclic garbage immediately.
- How to measure tail latency: wrap the decision method with `t0 = time.perf_counter_ns(); ...; dt = time.perf_counter_ns() - t0`, store `dt` in a preallocated list, run 10^5-10^6 decisions on realistic inputs in a fresh forked process, then report sorted[p50], sorted[int(0.99 n)], sorted[int(0.999 n)] and max, plus the first-call time separately. In my runs p99 was typically 1.3-1.6x p50 but max was 10-100x p50 (e.g. NumPy MLP p50 4.0 µs, p99.9 13 µs, max 52 µs; json.dumps max 3.9 ms), mostly OS scheduling/interrupt noise on a desktop; test on the real box with all sibling bot copies running, since co-tenants contend for cache and CPU.
- Avoid in the hot path: imports (first import of a lazy submodule can cost ms), string formatting/logging/print, exceptions for control flow, pandas (per-call overhead typically tens to hundreds of µs; estimate), creating many temporary containers (drives gen-0 GC), growing dicts (resize pauses), and any file I/O.

### Gaps
- Numba figures (compile time, call overhead, cached-load time) are estimates; Numba was not installed locally and no citable microbenchmark was fetched. The Numba docs page fetched does not state the exact fallback behaviour when `__pycache__` is read-only (whether it silently falls back to the user-wide directory or raises); test with `NUMBA_DEBUG_CACHE=1` on the target.
- The Python wiki TimeComplexity page, "High Performance Python" and pyperformance were not fetched; micro-costs here are my own measurements on 3.13/M2 rather than quotations.
- CPython 3.12's exact default GC thresholds and full-collection heuristic were not confirmed from the fetched doc.
- pandas per-call overhead was not measured.

---

## 6. Published guidance from low-latency practitioners (pokerbots, trading, game bots)

### Takeaway
Citable guidance specific to sub-millisecond Python is thin; the clearest precedent is MIT Pokerbots 2024's 30 s per 1,000 hands budget, where a top team used C++, precomputed tables, an explicit per-street time manager, and skipped the clock entirely for precomputed or forced actions.

### Cited Findings
- MIT Pokerbots 2024 constraints as described by the GTO Wizard team: 30 seconds for 1,000 hands ("only a few milliseconds to think per action"), 1 GB RAM, 100 MB compressed storage. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Their `TimeManager` allocates a per-action budget from the time remaining in the match, the expected number of remaining actions, and fixed per-street ratios (preflop/flop/turn/river); actions served from precomputed data or with only one legal action bypass time scheduling. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- They state an abstraction-based precomputed blueprint (MCCFR) "would have been better under the time limit" than their real-time subgame solving, i.e. under tight clocks, offline precomputation plus lookup beats online search. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- Their performance-critical code was C++17 with Python (3.12+, Cython, eval7) used around the engine. — [gtowizard-ai/mitpoker-2024](https://github.com/gtowizard-ai/mitpoker-2024)
- scikit-learn maintainers/ONNX authors acknowledge single-observation prediction was not a design priority; the recommended remedies are converting to a dedicated runtime (ONNX Runtime) or writing bare NumPy predictors that skip validation. — [sklearn-onnx tutorial](https://onnx.ai/sklearn-onnx/auto_tutorial/plot_bbegin_measure_time.html); [Max Halford blog](https://maxhalford.github.io/blog/speeding-up-sklearn-single-predictions)
- CPython's own guidance for pre-fork servers: disable GC early in the parent, `gc.freeze()` just before fork, re-enable in children. — [Python 3.12 gc docs](https://docs.python.org/3.12/library/gc.html)
- Bot-competition forums (Entelect Challenge) contain multiple threads on Python bots hitting timeouts from slow response/startup rather than from algorithm cost, i.e. process/IO overhead is a recurring failure mode. — [Entelect forum: slow Python bot response times](https://forum.entelect.co.za/t/possible-solution-to-slow-python-bot-response-times/1430); [Entelect forum: strange timeouts](https://forum.entelect.co.za/t/strange-timeouts/378)

### Inferences
- Consolidated tail-latency checklist implied by the evidence in sections 4-5: (1) do every import, table load, model load and JIT compile at module import; (2) warm each code path with realistic dummy calls before the fork; (3) pin all thread pools to 1 before importing numeric libraries; (4) `gc.collect(); gc.freeze()` after warm-up and keep the hot path allocation-light or GC-disabled; (5) prefer lookups and hand-rolled NumPy over framework `predict` calls; (6) keep a cheap fallback action (table lookup) and a per-call deadline check with `perf_counter_ns` if any step is variable-time (e.g. sampling loops sized by a measured per-sample cost); (7) measure p99.9/max, not the mean, under production-like load.
- If the time limit is enforced per decision rather than as a time bank, variable-time work (Monte Carlo with a fixed sample count) should be sized for the worst observed per-sample time, not the median; with a bank, the GTO Wizard pattern of budget = remaining time / expected remaining actions x street ratio applies.

### Gaps
- No official MIT Pokerbots documentation on time-bank rules or Python-specific speed advice was retrieved (search surfaced only team repos).
- No citable trading-industry write-up on Python tail latency was found in the searches run; the checklist above is derived from measurements and the cited docs, not from a practitioner publication.
- Whether the target competition's 1 ms is a hard per-call cap, an average, or a bank, and what the penalty is, is not known from the assignment and changes how much safety margin is needed.
