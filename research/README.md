# How much of the distance ladder survives the printed tables?

Three table-based replications span variable stars, galaxy velocities and the Hubble Space Telescope Key Project. The last study reports **72 ± 3** for one estimate. Summing five equal-area Gaussians from the published table recovers the median near **72**. The 84th percentile stays **above 78.9** under both tested unit conventions even after allowing for rounding. If we interpret the reported error symmetrically, the upper endpoint would be 75.

## Run offline

From this directory, use Python 3.10+ with the standard library.

```sh
python reproduce.py
python reproduce.py --check
python -m unittest -v test_reproduce
```

The first command prints the results. The second compares them and six LF-normalized CSV digests with [report.json](report.json). Use `--write` to replace that baseline after review. [sources.json](sources.json) gives the exact PDF URLs, local filenames and SHA-256 digests. To verify independently downloaded copies, use `python reproduce.py --check --verify-pdfs DIR`. A changed PDF digest calls for a page comparison, since metadata can change too.

The inputs are manual transcriptions of selected numerical facts checked against rendered pages. Empty cells mean unavailable. We used AI assistance for transcription, code and analysis. We include no scans, original figures or individual exposure data. The checks cover published rows and summaries only. Extra digits in the JSON aid comparisons between runs.

## 1 · Leavitt's period–brightness relation

Henrietta S. Leavitt prepared the analysis in *Periods of 25 Variable Stars in the Small Magellanic Cloud*, Harvard College Observatory Circular 173 (1912), signed by Edward C. Pickering. [Table I and slope, p. 2](https://www.hep.shef.ac.uk/cartwright/phy306/papers/leavitt1912.pdf#page=2) · [Fig. 2 and amplitude, p. 3](https://www.hep.shef.ac.uk/cartwright/phy306/papers/leavitt1912.pdf#page=3) · [25 stars](leavitt.csv)

The mean faint-minus-bright magnitude is **1.18**, agreeing with the stated approximation of 1.2. To compare with the graphical estimate of about 0.48 in log period per magnitude brighter, we fit `−m = a + b log₁₀(days)` with equal weights and report `1/b`. Swapping the regression axes changes which errors are minimized.

| Phase | R² | Inverse slope | Regress log period directly on −m | Inverse slope after omitting three longest periods |
|---|---:|---:|---:|---:|
| Bright | .934 | .496 | .463 | .623 |
| Faint | .926 | .488 | .452 | .537 |

Omitting stars 821, 824 and 823 produces the **largest** absolute bright-phase shift among all 2,300 triples. At minimum light 22 triples move the estimate at least as far. These are descriptive influence checks. The original graphical fits have no stated least-squares specification.

The printed residuals offer another check. Subtracting each residual from its magnitude should reconstruct a point on the plotted line. Fitting to the other 24 reconstructed points, star 1374 misses the faint line by **0.607 mag**, compared with **0.123** for the next-largest miss. We retained the printed 15.2 and −0.3. The discrepancy alone cannot identify which entry or convention might explain it.

## 2 · Hubble's two samples

Edwin Hubble, [*A Relation between Distance and Radial Velocity among Extra-Galactic Nebulae*](https://doi.org/10.1073/pnas.15.3.168), PNAS 15 (1929), 168–173. [Table 1, p. 169](https://www.astro.puc.cl/~rparra/tools/PAPERS/hubble_1929.pdf#page=2) · [Virgo discussion, p. 170](https://www.astro.puc.cl/~rparra/tools/PAPERS/hubble_1929.pdf#page=3) · [Table 2, p. 171](https://www.astro.puc.cl/~rparra/tools/PAPERS/hubble_1929.pdf#page=4) · [Comparison, p. 172](https://www.astro.puc.cl/~rparra/tools/PAPERS/hubble_1929.pdf#page=5)

| Sample | Usable absolute magnitudes | Mean from rows | Printed mean | Range from rows | Printed range |
|---|---:|---:|---:|---:|---:|
| [Table 1](hubble1.csv) | 24 | −15.479 | −15.5 | 5.0 | 5.0 |
| [Table 2](hubble2.csv) | 21 | −15.300 | −15.3 | **4.8** | **4.9** |

The absolute-magnitude columns carry down the minus sign. The Table 2 extremes are NGC 1700 (−12.8) and NGC 4594 (−17.6). Rounding of unprinted values could explain the range difference. All 22 rows have velocities, including NGC 404 which lacks a distance. The mean of `v − vₛ` is **745.45 km/s**, consistent with 745. Dropping 404 throughout would give 779.05. Dividing the corrected velocities by the adopted 500 reproduces 20 of 21 listed distances exactly. NGC 3115 gives 0.99 versus 1.00 Mpc.

The 22-object group estimate on p. 172 uses a published distance of 1.4 Mpc. Dividing 745.45 by 1.4 yields **532.47 km/s/Mpc**, consistent with the reported 530 at two significant figures. The calibration matters. With mean apparent magnitude 10.5, the distance-modulus formula `D = 10^((10.5 − M − 25)/5)` gives 1.380 Mpc using the p. 169 reference of −15.2, versus 1.585 Mpc using Table 1's mean of −15.5. Those unrounded distances give 540 and 470 respectively. This comparison tests two possible calibrations. Page 172 gives no detailed intermediate calculation.

As a separate diagnostic, fitting raw velocity on distance with an intercept gives **454.16 km/s/Mpc**, rising to **531.35** after dropping the four Virgo objects. Of all 10,626 four-object omissions, 407 shift that slope at least as much. Hubble's published 465 estimate fits solar motion jointly using sky positions absent from Table 1. The simple fit here answers a different question.

## 3 · Key Project uncertainty and the LMC calibration

Wendy L. Freedman et al., [*Final Results from the Hubble Space Telescope Key Project to Measure the Hubble Constant*](https://arxiv.org/abs/astro-ph/0012376v1). Page references and claims here are specific to **arXiv v1, 18 December 2000**. [Method, p. 26](https://arxiv.org/pdf/astro-ph/0012376#page=26) · [Fig. 3 caption, p. 54](https://arxiv.org/pdf/astro-ph/0012376#page=54) · [Table 12, p. 68](https://arxiv.org/pdf/astro-ph/0012376#page=68) · [Five methods](freedman12.csv)

We read the ±34% points on p. 26 as 0.50 ± 0.34 of the normalized cumulative probability. We assigned each method a unit-area Gaussian using its random uncertainty, averaged the five cumulative distribution functions, then inverted by bisection. The table labels errors as percentages. The [abstract](https://arxiv.org/pdf/astro-ph/0012376#page=3) and [method summaries](https://arxiv.org/pdf/astro-ph/0012376#page=21) give the same numbers in km/s/Mpc, so we tested both interpretations. All quantiles below are in km/s/Mpc.

| Treatment | 16th | Median | 84th | Possible 84th after rounding |
|---|---:|---:|---:|---:|
| Absolute σ | 67.56 | 71.94 | 80.40 | 79.58–81.22 |
| Percentage σ | 68.53 | 71.69 | 79.70 | 78.91–80.48 |

Both medians round to 72. With the printed inputs, the mixture places **45.26%** (absolute σ) or **53.60%** (percentage σ) of its probability between 69 and 75. Neither central interval reproduces a symmetric ±3 as in the text and table, or ±4 as in the figure caption. The preprint does not specify how an asymmetric interval was summarized by a single error. These probabilities describe the reconstructed mixtures only. Dropping the fundamental-plane method moves the absolute-σ median to 70.92. We did not reconstruct the Bayesian, simulation or systematic-error calculations.

For the rounding check, each integer estimate and each random error may independently vary by ±0.5 in its printed units. For positive evaluation points, each normal CDF reaches its extrema at corners of that method's rectangle. Inverting the upper and lower CDF envelopes bounds each quantile separately. Alternative weighting, unpublished inputs or a different interval definition remain possible.

**A positive control.** [Page 28](https://arxiv.org/pdf/astro-ph/0012376#page=28) and [Table 13, p. 69](https://arxiv.org/pdf/astro-ph/0012376#page=69) summarize the Large Magellanic Cloud distance modulus. Equal weighting of [method means](freedman13.csv) gives 18.4457 for Gibson and 18.4600 for Westerlund, reproducing both printed means. Gibson's sample SD and standard error round to 0.15 and 0.06. Westerlund's quoted ±0.05 matches the sample SD, while SD/√5 gives 0.023. Weighting Gibson by row counts instead would move the mean to 18.395.

**Across the two epochs.** Seven identical NGC IDs link Hubble's Table 1 to [Table 4, p. 60](https://arxiv.org/pdf/astro-ph/0012376#page=60). The [metallicity-corrected distances](freedman4_overlap.csv) divided by their historical counterparts span 2.87–14.89 with a median of 5.70. Using the uncorrected column gives a median of 5.52. This small overlap illustrates why applying one distance rescaling to all historical objects would lose information.
