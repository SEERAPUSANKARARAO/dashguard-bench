# 10. Research positioning audit (DashGuard Bench)

Audit date: 2026-12-06. Scope: related-work claims in `CLAUDE.md` section 6, `docs/TECHNICAL_EXPLANATION.md` section 1, `docs/DECLARATIONS.md` line 42, and `deck/DashGuard_Bench_Innodata_Template.pptx` slides 2-3.
Method: primary pages (ACL Anthology, arXiv abstract/HTML, Crossref, NeurIPS proceedings, the AWS blog HTML) fetched on 2026-12-06. Searches used only public paper and benchmark names. Where a page could not be opened, or only a search-result summary was available, that is marked. Nothing here was taken from memory.

Reading depth, stated plainly: most papers were checked at abstract/metadata level. Only MMIR, InterChart and Chartographer (first ~100k of ~133k characters) were read in HTML body, and the AWS blog was read in full. "Not stated on the page I read" means NOT VERIFIED, not "absent from the paper".

---

## 1. Bottom line

1. **The three unverified author claims in CLAUDE.md section 6 are all confirmed.** AWS blog first author Kimiya Yokoo; CrossCheck-Bench first author Baoliang Tian; InterChart first author Anirudh Iyengar Kaniyar Narayana Iyengar.
2. **The AWS numbers on slide 2 are accurate**, with one wording fix: the blog says detection time fell "from up to 72 hours", and the deck card drops "up to". The 802 and the "fewer than 1 percent" describe the same population (details in section 3).
3. **The deck's slide-3 statements are accurate as far as they go, but the related-work list leaves out the closest prior work.** There is real overlap with MMIR (Findings of ACL 2025), which injects inconsistencies into webpages, slides and posters, includes a chart whose bars contradict its stated growth figure, and asks models to find the offending element. ScreenProof (arXiv, 6 Nov 2026) plants synthetic UI faults, records the faulty element's box, and measures false alarms on clean pages. Misleading ChartQA (EMNLP 2025) and Misviz (ACL 2026) cover misleading-chart detection. A jury member who knows MMIR could fairly say "injected-inconsistency detection already exists". The positioning must concede that and claim only the narrower setting and measurement design (section 5).
4. **Not claimable:** "first to plant inconsistencies and ask models to find them", "first to use clean controls to measure false alarms" (ScreenProof does; GlitchBench v2 reportedly adds glitch-free screens), and "answers known by construction" as a distinguishing feature (FigureQA, DVQA, PlotQA and Chartographer all derive answers from source data).
5. **Claimable, with the hedge "in my searches on 2026-12-06 I found no work that..."**: a synthetic operational-dashboard benchmark with a fixed five-fault integrity taxonomy, panel-level localisation, reference answers re-derived from rendered pixels by independent code, no LLM anywhere in answer production or scoring, and reading-versus-auditing probes. This is absence of evidence from a limited search, not proof.

---

## 2. Verified citation list

"Source" is what I actually opened. "Confidence": A = primary page opened and fields confirmed; B = confirmed from a primary page but with some fields missing; C = search-result summary only.

| # | Work (exact title) | Authors (first + count) | Venue / year as published | URL | Source | Conf. |
|---|---|---|---|---|---|---|
| 1 | ChartQA: A Benchmark for Question Answering about Charts with Visual and Logical Reasoning | Ahmed Masry et al. (5) | Findings of ACL 2022, Dublin, pp. 2263-2279, DOI 10.18653/v1/2022.findings-acl.177 | https://aclanthology.org/2022.findings-acl.177/ ; arXiv 2203.10244 | ACL Anthology, arXiv abs | A |
| 2 | CharXiv: Charting Gaps in Realistic Chart Understanding in Multimodal LLMs | Zirui Wang et al. (13) | NeurIPS 2024, Datasets and Benchmarks Track | https://proceedings.neurips.cc/paper_files/paper/2024/hash/cdf6f8e9fd9aeaf79b6024caec24f15b-Abstract-Datasets_and_Benchmarks_Track.html ; arXiv 2406.18521 | arXiv abs (authors, size); NeurIPS venue from search listing | A/B |
| 3 | ChartMuseum: Testing Visual Reasoning Capabilities of Large Vision-Language Models | Liyan Tang et al. (15; last author Greg Durrett) | NeurIPS 2025, Datasets and Benchmarks Track | https://papers.neurips.cc/paper_files/paper/2025/hash/ca20efa9cf3703186d91424cf4876f8b-Abstract-Datasets_and_Benchmarks_Track.html ; arXiv 2505.13444 | arXiv abs (comments field), NeurIPS listing in search | A/B |
| 4 | Chartographer: Counterfactual Chart Generation for Evaluating Vision-Language Models | Yifan Jiang, Dae Yon Hwang, Jesse C. Cresswell, Freda Shi (4) | EMNLP 2026 (Main), Budapest, Oct 2026, pp. 13272-13293, DOI 10.18653/2026.emnlp-main.580 | https://aclanthology.org/2026.emnlp-main.580/ ; arXiv 2605.27311 | ACL Anthology, arXiv abs, arXiv HTML v2 (partial) | A |
| 5 | InterChart: Benchmarking Visual Reasoning Across Decomposed and Distributed Chart Information (Anthology title: INTERCHART) | Anirudh Iyengar Kaniyar Narayana Iyengar et al. (6) | IJCNLP-AACL 2025, Mumbai, Dec 2025, pp. 2046-2067, DOI 10.18653/v1/2025.ijcnlp-long.111 | https://aclanthology.org/2025.ijcnlp-long.111/ ; arXiv 2508.07630 ; https://interchart.github.io | ACL Anthology, arXiv abs, arXiv HTML | A |
| 6 | MultiChartQA: Benchmarking Vision-Language Models on Multi-Chart Problems | Zifeng Zhu et al. (5) | NAACL 2025 (Long), Albuquerque, pp. 11341-11359, DOI 10.18653/v1/2025.naacl-long.566 | https://aclanthology.org/2025.naacl-long.566/ ; arXiv 2410.14179 | ACL Anthology; data-source details from search summary | A/C |
| 7 | PolyChartQA: Benchmarking Large Vision-Language Models with Multilingual Chart Question Answering (ACL title: POLYCHARTQA) | Yichen Xu et al. (7) | ACL 2026 (Long), San Diego, pp. 44154-44186, DOI 10.18653/v1/2026.acl-long.2043 | https://aclanthology.org/2026.acl-long.2043/ ; arXiv 2507.11939 | ACL Anthology | A |
| 8 | DashboardQA: Benchmarking Multimodal Agents for Question Answering on Interactive Dashboards | Aaryaman Kartha et al. (11; last author Shafiq Joty) | Findings of EACL 2026, Rabat, pp. 3385-3407, DOI 10.18653/v1/2026.findings-eacl.177 | https://aclanthology.org/2026.findings-eacl.177/ ; arXiv 2508.17398 (24 Aug 2025) | ACL Anthology, arXiv abs | A |
| 9 | Beyond Single Plots: A Benchmark for Question Answering on Multi-Charts | Azher Ahmed Efat, Seok Hwan Song, Wallapak Tavanapong (3) | Findings of ACL 2026, San Diego, pp. 35374-35411, DOI 10.18653/v1/2026.findings-acl.1764 | https://aclanthology.org/2026.findings-acl.1764/ ; arXiv 2604.21344 | ACL Anthology (arXiv ID from search listing) | A |
| 10 | CrossCheck-Bench: Diagnosing Compositional Failures in Multimodal Conflict Resolution | Baoliang Tian et al. (16; last author Minghui Qiu) | AAAI 2026, Proc. AAAI Conf. on AI vol. 40 no. 31, pp. 25887-25895, issued 2026-03-14, DOI 10.1609/aaai.v40i31.39788 | https://ojs.aaai.org/index.php/AAAI/article/view/39788 ; arXiv 2511.21717 | Crossref API, arXiv abs and HTML v2. The AAAI OJS page itself returned "Access Denied" (bot protection) | A (via Crossref and arXiv) |
| 11 | FigureQA: An Annotated Figure Dataset for Visual Reasoning | Samira Ebrahimi Kahou et al. (6) | arXiv 1710.07300; arXiv comment lists ICLR 2018 workshop | https://arxiv.org/abs/1710.07300 | arXiv abs | A |
| 12 | DVQA: Understanding Data Visualizations via Question Answering | Kushal Kafle, Brian Price, Scott Cohen, Christopher Kanan (4) | CVPR 2018 (arXiv comment: camera-ready) | https://arxiv.org/abs/1801.08163 | arXiv abs | A |
| 13 | PlotQA: Reasoning over Scientific Plots | Nitesh Methani, Pritha Ganguly, Mitesh M. Khapra, Pratyush Kumar (4) | WACV 2020 (arXiv comment: "to be presented at WACV 2020") | https://arxiv.org/abs/1909.00997 | arXiv abs | A |
| 14 | Multimodal Inconsistency Reasoning (MMIR): A New Benchmark for Multimodal Reasoning Models | Qianqi Yan et al. (8; last author Xin Eric Wang) | Findings of ACL 2025, Vienna, pp. 18829-18845, DOI 10.18653/v1/2025.findings-acl.964 | https://aclanthology.org/2025.findings-acl.964/ ; arXiv 2502.16033 | ACL Anthology, arXiv abs, arXiv HTML v3 | A |
| 15 | Unmasking Deceptive Visuals: Benchmarking Multimodal Large Language Models on Misleading Chart Question Answering (Misleading ChartQA) | Zixin Chen et al. (7; last author Huamin Qu) | EMNLP 2025 (arXiv comment: "34 pages in total, EMNLP 2025") | https://arxiv.org/abs/2503.18172 | arXiv abs | B |
| 16 | Is this chart lying to me? Automating the detection of misleading visualizations (Misviz) | Jonathan Tonglet, Jan Zimny, Tinne Tuytelaars, Iryna Gurevych (4) | ACL 2026 (Long), San Diego, pp. 8823-8844, DOI 10.18653/v1/2026.acl-long.398 | https://aclanthology.org/2026.acl-long.398/ ; arXiv 2508.21675 | ACL Anthology | A |
| 17 | ScreenProof: Where Is This Screen Wrong? Finding UI Faults Without a Reference | Huiming Sun et al. (9) | arXiv 2611.10234, 6 Nov 2026. No venue on the page (preprint) | https://arxiv.org/abs/2611.10234 | arXiv abs | A |
| 18 | UI-Lens: Assessing General MLLMs' Potential to Automate UI Display Quality Assurance | Wei Xiang, Yexinrui Wu, Xinli Chen, Xinran Li, Shi Chen (5) | CVPR 2026 (proceedings pp. 25882-25892 per search summary only) | https://cvpr.thecvf.com/virtual/2026/poster/38861 | CVPR virtual poster page opened; CVF open-access page returned 403; page count from search summary | B |
| 19 | PRISMM-Bench: A Benchmark of Peer-Review Grounded Multimodal Inconsistencies | Lukas Selch et al. (7) | ICLR 2026 (arXiv comment: "Accepted at ICLR 2026") | https://arxiv.org/abs/2510.16505 | arXiv abs | A |
| 20 | GlitchBench: Can large multimodal models detect video game glitches? | Mohammad Reza Taesiri et al. (4) | CVPR 2024 (arXiv comment) | https://arxiv.org/abs/2312.05291 | arXiv abs; sizes from search summary | B/C |
| 21 | When AI Co-Scientists Fail: SPOT-a Benchmark for Automated Verification of Scientific Research | Guijin Son et al. (11) | arXiv 2505.11855, 17 May 2025, comment "work in progress" (preprint) | https://arxiv.org/abs/2505.11855 | arXiv abs | A |
| 22 | CHARTOM: A Visual Theory-of-Mind Benchmark for LLMs on Misleading Charts | Shubham Bharti et al. (8) | arXiv 2408.14419; venue NOT VERIFIED (none on the page) | https://arxiv.org/abs/2408.14419 | arXiv abs | A (venue unknown) |
| 23 | LADBench: A Benchmark for Logical Fault Detection in Images | Sahasra Kondapalli et al. (5) | ICDL 2026 per arXiv comment (arXiv 2606.17433) | https://arxiv.org/abs/2606.17433 | arXiv abs | A |
| 24 | How an AWS team detects dashboard content failures at scale using Amazon Bedrock | Kimiya Yokoo, Bernardo Sajonz, Tatevik Hovhannisyan (3) | AWS Machine Learning Blog, 02 Sep 2026 (article:published_time 2026-09-02T10:21:20-08:00) | https://aws.amazon.com/blogs/machine-learning/how-an-aws-team-detects-dashboard-content-failures-at-scale-using-amazon-bedrock/ | Full page HTML fetched directly; text saved at `/tmp/claude-679843673/s/798929582468/scratchpad/research/aws.txt` | A |

Minor related items seen only in search-result summaries (authors and details NOT VERIFIED, cite only after opening): ChartCheck (ACL Findings 2024, aclanthology 2024.findings-acl.828; reportedly 1.7k charts, 10.5k claims), ChartFC (arXiv 2301.11843), CHOCOLATE / "Do LVLMs Understand Charts?" (arXiv 2312.10160), ChartHal (arXiv 2509.17481), "Losing the Plot" / CHART NOISe (arXiv 2509.18425).

**Name clash to avoid.** "Beyond Single Plots" (item 9) names its own dataset **PolyChartQA** in its abstract. That is a different, unrelated resource from the multilingual PolyChartQA (item 7). If a document says "PolyChartQA", state which one.

---

## 3. The AWS blog: what it actually says

Page fetched in full. Verbatim from the page:

- Byline: "by Kimiya Yokoo, Bernardo Sajonz, and Tatevik Hovhannisyan on 02 SEP 2026". Categories: Amazon Bedrock, Customer Solutions, Intermediate (200). "About the authors": Kimiya Yokoo, Senior Technical Product Manager at AWS, Tokyo; Tatevik Hovhannisyan, Senior Insights and Analytics Lead, Berlin; Bernardo Sajonz, EMEA Insights Products Leader, Luxembourg. So **"Yokoo et al." is verified as first author**; the deck's date "2 Sep 2026" is verified.
- 802 and user reports: "After automated monitoring was in place, 30 days of data quantified the gap. It detected 802 content failure instances (row-level data permission errors, filters skipping records, rendering issues, and so on). Fewer than 1 percent had a corresponding user report."
- Results section: "Over 30 days of production operation of the visual validation mechanism ... 153,000 automated content checks performed. 802 content failures detected (0.52 percent of all checks), equivalent to 99.48 percent system content availability."
- Detection time: "This reduced mean time to detection from up to 72 hours to less than 1 hour." Results bullet: "Mean time to detection reduced from up to 72 hours to less than 1 hour: because validation cycles run hourly, worst-case detection time is bounded by the scan interval."

**Same population?** Yes. The "fewer than 1 percent" is the share of the 802 detected instances that also had a user report. Two cautions for how it is quoted:

1. The introduction contains a loosely worded sentence ("Our instrumentation later showed that this happens in fewer than 1 percent of cases"). The results section, not that sentence, is the precise statement.
2. 802 is also 0.52 percent of 153,000 checks. A listener can easily mix up "0.52 percent of checks failed" with "under 1 percent were user-reported". The deck's "< 1% of them were reported by a user" is correct.

Other facts the deck should not blur:

- The 802 failures were found by AWS's own automated checker, in production, and were "row-level data permission errors, filters skipping records, rendering issues". They are not the five planted fault types in DashGuard.
- "Up to 72 hours" is an upper bound; the blog gives no distribution or measured baseline. The deck card "72 h -> < 1 h" drops "up to".
- It is a customer-solutions blog, self-reported, not peer reviewed.
- Two engineering lessons in the blog support DashGuard's design and can be cited: "Design against false positives first" (false alarms "kill adoption") and "Keep LLMs away from arithmetic" (the numeric comparison was moved from an LLM judge to deterministic code; recall rose from 0.88 to 0.95 after model upgrades improved extraction).
- The blog is itself industrial prior art for LLM-based dashboard content validation (Claude models on Bedrock detect blank tiles, error states and missing visuals). It is a deployed system, not a benchmark.

---

## 4. Comparison table

### 4a. Chart question answering benchmarks (what the deck's first bullet refers to)

| Work | Problem / capability | Size (as stated) | How answers are produced | Evaluation | Similar to DashGuard | Different from DashGuard | Limitation for DashGuard's claim |
|---|---|---|---|---|---|---|---|
| FigureQA | Visual reasoning over 5 synthetic chart types (relations between plot elements) | >100,000 images, >1M QA, 15 templates | Template questions; source data stored with each figure | NOT VERIFIED on page (accuracy of trained baselines) | Synthetic, seeded, answer from source data | QA about content, no faults, no clean controls, single chart | Shows "known by construction" is not novel |
| DVQA | Bar-chart understanding incl. chart-specific words | Not stated on page | Not stated on page | Not stated on page | Synthetic charts, varied styles | Bar charts only, QA | Same as above |
| PlotQA | Reasoning over scientific plots with real-valued answers | 28.9M QA over 224,377 plots | Crowd-sourced templates over real data tables | Hybrid model; accuracy reported | Real-data-driven values | QA, scientific plots | Same as above |
| ChartQA | Visual and logical/arithmetic reasoning on real charts | 9.6K human-written + 23.1K machine-generated questions (chart count not on page) | Human-written plus generated from human chart summaries | Metric NOT VERIFIED on page | Realistic question wording | Real charts, QA, no faults | Not about integrity |
| CharXiv | Descriptive and reasoning questions on realistic arXiv charts | 2,323 charts (question count NOT VERIFIED) | Human-curated and verified | Accuracy; GPT-4o 47.1% reasoning vs human 80.5%; stress test drops up to 34.5% | Variation stress-test idea | Real charts, no faults | Not about integrity |
| ChartMuseum | Visual-reasoning-heavy chart QA | 1,162 expert-annotated questions, 184 sources | Expert annotation | Accuracy; best model Gemini-2.5-Pro 63.0% vs humans 93% | Aims to keep frontier models un-saturated | Real charts, QA | Our standard tier is saturated, theirs is not |

### 4b. Multi-chart, counterfactual and dashboard work (what the deck's second bullet refers to)

| Work | Problem / capability | Size | Ground truth | Evaluation | Similar to DashGuard | Different from DashGuard | Limitation for DashGuard's claim |
|---|---|---|---|---|---|---|---|
| Chartographer | Counterfactual charts: same question, changed data, recomputed answer; tests whether answering the original generalises | 440 chart-question families from 462 sampled tasks, 321 of 335 charts reconstructed, 10 counterfactual variants per family (arXiv HTML, partial read); 15 models | A VLM reverse-engineers a chart into code, a self-improvement loop checks re-rendering, answers come from executable `generate_answer(data)` logic; author reviewers audit the ChartMuseum subset | Accuracy plus judge decisions (25,560 reported on ChartMuseum; judge details not read) | Seeded programmatic variation, answers from data not image, "known by construction" | Starts from existing chart QA items (ChartQA, CharXiv, ChartMuseum seeds), reconstructs via a VLM, no planted faults, no clean-control audit | Closest on the generator side. DashGuard builds from clean specs (no reconstruction) and plants integrity faults, which is a different task |
| DashboardQA | GUI agents answering questions on interactive real dashboards (grounding, planning, reasoning) | 112 dashboards (Tableau Public), 292 tasks, 405 QA pairs | Page does not say how QA was authored | Agent accuracy; best 38.69% (Gemini-Pro-2.5 agent), OpenAI CUA 22.69% | Dashboards as the domain | Real interactive dashboards, QA through interaction, no integrity audit | Authors call it the first benchmark for VLM GUI agents on real dashboards. We must not claim "first dashboard benchmark" (the deck already does not) |
| InterChart | Reasoning across 2-3 related charts, three tiers | 5,214 QA pairs, 1,012 multi-chart contexts, 2,706 unique charts (paper's totals do not reconcile with subset sums 2,809 + 1,717 + 768 = 5,294) | Gemini-drafted QA, human filtering; SPECTRA tables LLM-generated then rendered; STORM verified by two annotators | Three small LLM judges, majority vote | Multi-widget reasoning | Chart pairs, QA | Evaluation uses LLM judges, which DashGuard avoids |
| MultiChartQA | Direct, parallel, comparative, sequential reasoning over several charts | Not stated on page | Manually annotated QA (search summary) | Accuracy | Multi-chart | QA only | Not about integrity |
| Beyond Single Plots | QA over composite multi-chart figures from CS papers | 534 multi-chart images, 2,297 sub-charts, 2,694 QA pairs; 9 models | Human-authored and MLM-generated questions | LLM-based accuracy (L-Accuracy) | Multi-panel images | Paper figures, QA | Name clash with PolyChartQA (see section 2) |
| PolyChartQA (multilingual) | Multilingual chart QA | 22,606 charts, 26,151 QA, 10 languages | Chart data separated from rendering code, LLM translation | Accuracy by language | Data/render separation, one spec to many renders | Languages, QA | Not about faults |
| CrossCheck-Bench | Contradiction detection between image and text | 14.69k QA pairs in the text ("15k" in abstract), 16 authors, 13 VLMs, over 450 expert hours | Real e-commerce listings, ads, social posts with synthetically injected contradictions (e.g. swapped prices); annotators plus GPT-4o cross-validation | Exact match for single-choice, GPT-4o judge for open-ended | Planted contradictions, perception-to-reasoning tiers | E-commerce image+text, not charts or dashboards | The deck groups it with chart work. The domain is e-commerce |

### 4c. Closest neighbours that the deck and docs do not cite

| Work | Problem / capability | Size | Ground truth | Evaluation | Similar to DashGuard | Different from DashGuard | Limitation for DashGuard's claim |
|---|---|---|---|---|---|---|---|
| **MMIR** (Findings ACL 2025) | Find the element that is inconsistent with the rest of an artifact (webpages, slides, posters, diagrams, charts) | 534 samples; 5 categories incl. **Quantitative Discrepancy** ("Numerical or statistical inconsistencies between elements", example: a chart labeled "50% growth" showing flat bars); 8 models | Errors injected: an o1 generator proposed 2,534 edits, 1,273 survived auto-verification, 747 reviewed by human experts, 534 kept | MC by regex; open-ended answers mapped to element IDs by an **o1-mini LLM judge**; best model o1 51.40% open / 52.15% MC; best open model 27.24% / 38.10%. "Tables/Charts" subcategory has 61 questions; dashboards not mentioned | **Highest overlap**: planted inconsistency, find the offending element, includes a label-vs-bars case, charts | Heterogeneous artifacts not operational dashboards, LLM-assisted injection and LLM judge, no fixed dashboard fault taxonomy, I saw no clean controls described (not verified), a fixed set rather than a generator | Defeats "first to plant cross-element inconsistencies for MLLMs to find" |
| ScreenProof (arXiv, Nov 2026) | Detect and localise UI faults on a screenshot without a reference | Not stated on page | Fault injected in page code, changed element's box recorded by the data engine | F1; **false-alarm rates on clean real and clean generated pages**; frontier models flag 18-62% of clean real screenshots and 18-82% of clean generated ones; best F1 0.48 | Synthetic injection with generator-recorded ground truth, localisation, false alarms on clean pages | App/web screens; layout, style and text-layout faults, not data-integrity faults; preprint, no venue | Defeats "clean controls are novel". Also independent evidence that frontier false-alarm rates are high |
| UI-Lens (CVPR 2026) | UI display defect detection | 4,759 pages, six defect categories, Chinese-language UIs; 10 models (8 closed, 2 open) | Design experts annotated; defect creation not stated on the page I read | F1 per defect type (e.g. text overflow 20.36%, per search summary) | Defect detection in screenshots | UI layout, not content integrity | Same family as ScreenProof |
| Misleading ChartQA (EMNLP 2025) | Detect and interpret misleading charts | 3,026 examples, 21 misleader types, 10 chart types; 24 MLLMs | Chart code and CSV, MC questions, labelled explanations, validated by iterative MLLM checks and expert review | MC accuracy | Code/CSV-backed ground truth, controlled manipulations | Misleading design (axes, scales), not hidden corruption of values or labels | Charts-with-faults line exists |
| Misviz (ACL 2026) | Detect whether a chart is misleading and which design rules it violates | 2,604 real charts, 81,814 synthetic (Matplotlib from real tables), 12 misleader types | Real: annotated; synthetic: from generation (process not on page) | MLLMs vs rule-based vs fine-tuned classifiers | Synthetic Matplotlib factory from real tables | Design-rule violations, single chart | Same |
| PRISMM-Bench (ICLR 2026) | Detect, correct and relate text-figure-table-equation inconsistencies in papers | 384 inconsistencies from 353 papers; 21 LMMs, 27.8-53.9% | **Real** reviewer-flagged inconsistencies, not injected; LLM-assisted filtering and human verification | MC with JSON answers | Cross-element inconsistency detection | Real papers, not synthetic dashboards | Argues against synthetic injection as unrepresentative, a likely jury point on realism |
| GlitchBench (CVPR 2024) | Detect video-game glitches | 593 glitches, 205 games (search summary); later adds 330 glitch-free screens (search summary) | Curated from Reddit | LLM judge (search summary) | Detection with glitch-free controls | Games | Marginal |
| SPOT | LLM verification of papers for errors | 83 papers, 91 errors, preprint | Errata and retractions | Recall/precision (o3 best, 21.1% recall) | Error detection, false-positive concern | Papers, not images | Marginal |
| CHARTOM / LADBench | Misleading charts / logical faults in natural images | NOT VERIFIED / 1,000+ images | -- | -- | Peripheral | -- | Peripheral |

### 4d. Visual capabilities exercised, by group (for the technical doc)

- Chart QA (FigureQA, DVQA, PlotQA, ChartQA, CharXiv, ChartMuseum): value reading, comparison, arithmetic, trend and visual reasoning on one chart.
- Multi-chart (InterChart, MultiChartQA, Beyond Single Plots): cross-chart retrieval, comparison, temporal synthesis.
- Dashboard (DashboardQA): element grounding, interaction planning, reasoning.
- Inconsistency and fault detection (MMIR, CrossCheck-Bench, ScreenProof, UI-Lens, Misleading ChartQA, Misviz): cross-element conflict, localisation, design-rule recognition.
- DashGuard adds: audit-style detection with a "nothing is wrong" answer, classification, panel localisation, and encoding checks (bar height against printed label, status colour against threshold, legend-to-series colour).

---

## 5. Judgement of the deck's slide-3 statements

**Statement 1.** "Chart benchmarks (FigureQA, DVQA, PlotQA, ChartQA, CharXiv, ChartMuseum) ask what a chart shows."
Verdict: **accurate, but incomplete.** These are single-chart question-answering benchmarks (ChartMuseum and CharXiv add harder visual reasoning). It is fair to say none is about integrity faults. The contrast must not imply that DashGuard's "answers known by construction" is distinctive: FigureQA, DVQA and PlotQA also derive answers from source data.

**Statement 2.** "Chartographer, DashboardQA, Beyond Single Plots, InterChart and CrossCheck-Bench cover counterfactual charts, dashboard and multi-chart questions, and contradiction detection."
Verdict: **accurate in each clause but misleading by omission and by grouping.**
- Chartographer is counterfactual-chart QA (answers recomputed), not fault detection.
- DashboardQA is interactive QA on real Tableau dashboards by GUI agents.
- Beyond Single Plots and InterChart are multi-chart QA.
- CrossCheck-Bench is contradiction detection, but on **e-commerce image+text**, not charts or dashboards. Listing it beside chart work lets a reader assume chart contradiction detection is covered.
- The list omits the works closest to DashGuard's task: MMIR (planted inconsistencies including a bar-versus-label case), ScreenProof (injected UI faults with clean-page false-alarm measurement), Misleading ChartQA and Misviz (misleading charts). These should be named.

**Statement 3.** "We do not claim a first dashboard benchmark."
Verdict: **correct and should stay.** Extend it to "we do not claim to be first to plant inconsistencies, to use clean controls, or to derive answers from source data". DashboardQA itself claims to be "the first benchmark explicitly designed to assess how vision-language GUI agents comprehend and interact with real-world dashboards" (per its abstract), a different scope from ours.

Related-work line at the bottom of slide 3 ("Chartographer (EMNLP 2026), DashboardQA (EACL Findings 2026), Beyond Single Plots (ACL Findings 2026), CrossCheck-Bench (AAAI 2026)"): all four venues verified. It points to "full list in docs/TECHNICAL_EXPLANATION.md", but that document names ten works with no authors, venues or links, and omits Beyond Single Plots.

---

## 6. Positioning text

### Positioning paragraph (for the technical document, section 1)

> Question answering over charts, multi-chart figures and dashboards is well established (FigureQA, DVQA, PlotQA, ChartQA, CharXiv, ChartMuseum, InterChart, MultiChartQA, Beyond Single Plots, DashboardQA), and several recent works generate counterfactual charts with recomputed answers (Chartographer), plant inconsistencies for models to find in webpages, slides and posters (MMIR, which includes a chart whose bars contradict its stated growth figure), detect contradictions between an image and its text (CrossCheck-Bench), detect misleading chart design (Misleading ChartQA, Misviz), or localise injected UI display faults while measuring false alarms on clean pages (ScreenProof, UI-Lens). DashGuard Bench is therefore not the first benchmark to plant inconsistencies, to use clean controls, or to derive reference answers from source data, and it is not a first dashboard benchmark. It applies these ideas to a narrower setting that, in a literature search on 6 December 2026, we did not find covered: synthetic operational dashboards, each with exactly one planted content-integrity fault from a fixed five-type taxonomy (cross-widget value mismatch, label-versus-bar mismatch, blank panel, status-versus-threshold contradiction, legend swap) or none, scored on detection, classification and panel-level localisation. Reference answers come from the generator and are re-derived from the rendered pixels by separate code, no language model produces or judges any answer, and single-reading probes and text-only baselines separate reading from auditing. We make no claim of transfer to real dashboards, and unlike DashboardQA our images are synthetic and static.

### One-sentence contribution

DashGuard Bench is a seeded, Docker-reproducible generator of synthetic operational-dashboard images, each carrying exactly one planted content-integrity fault or none, whose reference answers are re-derived from the rendered pixels by independent code and scored deterministically with no language model in the loop, so that frontier multimodal models can be profiled on detecting, classifying and localising dashboard faults and on false alarms.

---

## 7. Five likely jury questions on novelty

Repo figures below are taken from `CLAUDE.md` section 0b and were **not re-audited here**; literature figures are the ones verified above.

**Q1. "MMIR already asks models to find planted inconsistencies, including a chart that contradicts its label. What is new?"**
A. Nothing about the concept, and we cite MMIR (Findings of ACL 2025) as the closest precedent. It has 534 samples over webpages, slides, posters and diagrams, a Quantitative Discrepancy category, LLM-assisted injection (o1) with human review of 747 samples, and open-ended answers judged by o1-mini. What differs: we use one domain (operational dashboards) with a fixed five-fault taxonomy, a programmatic generator (a new seed gives a new validated set), clean controls scored for false alarms, and answers that are produced and scored with no LLM at any step, re-derived from pixels by independent code. We do not claim that MMIR lacks clean controls, because I did not verify that.

**Q2. "Chartographer already generates synthetic counterfactual charts with recomputed answers."**
A. Yes, and that overlaps our generator side. Chartographer (EMNLP 2026) takes existing chart-QA items (ChartQA, CharXiv, ChartMuseum seeds), reverse-engineers each chart into code with a VLM, changes the data, keeps the question fixed and recomputes the answer, to test whether a correct original answer generalises. We start from clean typed specs, so there is no reconstruction step, and we change the task: a planted fault, a no-fault option, a fault type and a panel to name. Shared: answers derived from data rather than from the image.

**Q3. "DashboardQA is a dashboard benchmark. Why is yours a contribution?"**
A. We do not claim a first dashboard benchmark. DashboardQA (Findings of EACL 2026) tests GUI agents answering questions on 112 real, interactive Tableau Public dashboards (405 QA pairs; best agent 38.69%). We test whether a model can audit a static dashboard image for content-integrity faults. Honest limit: their dashboards are real and ours are synthetic, so our results say nothing about transfer to real dashboards.

**Q4. "A dashboard of printed numbers can be solved by OCR plus a text LLM. Why is this visual, and why should synthetic images be trusted?"**
A. Repo evidence (not re-audited): with the text layer only and no image, Haiku scored 65.2% and Sonnet 62.2% against 98.3% and 100% with the image, and the pixel-only faults (label/bar gap, legend swap) scored 0 of 16 each without the image for both models. The text-only score is still above the 29% always-consistent baseline, so part of the task is text-solvable and the write-up should say so. On realism: PRISMM-Bench argues injected errors can be unrepresentative of real ones, so we frame ours as controlled probes of specific capabilities and make no claim about real failure frequency. The AWS blog's own failures (permission errors, filters skipping records, rendering issues) differ from our five types.

**Q5. "Your standard tier is saturated (Sonnet and Opus at 100%). What does the benchmark add?"**
A. Repo evidence (not re-audited): it separates model families even though it does not separate the top two Claude models. Gemini 2.5 Flash scored 61.5% on the standard tier and 49.0% on the hard tier, read dashboards well (97.9% on probes) but failed the audit (27.0%) by flagging 65 of 72 clean dashboards. That matches independent findings in related work: ScreenProof reports frontier models flagging 18-62% of clean real screenshots, and the AWS blog calls false positives the failure mode that "kills adoption". The honest summary is: a discriminating false-alarm and audit profile across families, a ceiling at the top, and a generator that can be made harder with new seeds, while a harder tier would break the validator's measurement-error floors.

---

## 8. Corrections to make

### Deck (`deck/DashGuard_Bench_Innodata_Template.pptx`, and `build_template_deck.py` / `build_final.py` if the text lives there)

1. **Slide 2, third KPI card:** "72 h -> < 1 h" to "up to 72 h -> under 1 h" (blog: "from up to 72 hours to less than 1 hour", bounded by the hourly scan cycle). Optionally add "802 failures found by an automated checker across 153,000 checks".
2. **Slide 2, source line:** correct as written (title, 2 Sep 2026). Optionally add "Yokoo, Sajonz and Hovhannisyan".
3. **Slide 3, "How different is it" box:**
   - Add MMIR (Findings of ACL 2025) as the closest prior work on planted inconsistencies, and ScreenProof (arXiv 2026) for injected UI faults with clean-page false alarms.
   - Qualify CrossCheck-Bench as e-commerce image+text, and DashboardQA as interactive QA on real dashboards.
   - Extend the disclaimer: "we do not claim to be first to plant inconsistencies, to use clean controls, or to derive answers from source data".
4. **Slide 3 bottom line:** do not say "full list in docs/TECHNICAL_EXPLANATION.md" until that document has a reference list with venues (below).

### Documents

5. **`docs/TECHNICAL_EXPLANATION.md` section 1 and `docs/DECLARATIONS.md` line 42:** add Beyond Single Plots, MMIR, Misleading ChartQA, Misviz, ScreenProof, UI-Lens and PRISMM-Bench. Add a reference table with authors, venue and URL (section 2 above). Replace "see CLAUDE.md section 6 for the verification status of author names" with "titles, venues and authors verified against ACL Anthology, arXiv, Crossref and the AWS page on 2026-12-06". Add "injected-inconsistency detection (MMIR) and UI fault detection (ScreenProof)" to the sentence listing established research.
6. **`docs/TECHNICAL_EXPLANATION.md` section 1, AWS sentence:** keep, but write "fewer than 1% of the 802 had a corresponding user report" and note that the failures were permission errors, filter errors and rendering issues, not DashGuard's fault types.
7. **`CLAUDE.md` section 6:**
   - Replace the three warnings with: AWS blog = Yokoo, Sajonz and Hovhannisyan (verified); CrossCheck-Bench = Baoliang Tian et al., 16 authors (verified); InterChart = Anirudh Iyengar Kaniyar Narayana Iyengar et al., IJCNLP-AACL 2025 (verified).
   - Update venues: CharXiv = NeurIPS 2024 Datasets and Benchmarks; ChartMuseum = NeurIPS 2025 Datasets and Benchmarks (the "per repo" hedge can go); InterChart = IJCNLP-AACL 2025.
   - Add MMIR as a second "critical overlap" next to Chartographer.
   - Add the PolyChartQA name-clash note.
8. **Do not use "Yokoo et al." as a scholarly citation style for the blog.** Cite it as a blog: "Yokoo, Sajonz and Hovhannisyan, AWS Machine Learning Blog, 2 Sep 2026".

---

## 9. NOT VERIFIED, and what I tried

- **Chartographer full-paper details:** the arXiv HTML was read for the first ~100k of ~133k characters, so details after that, including the exact judge protocol, are not confirmed.
- **CharXiv total question count:** not on the abstract page. A search snippet mentions 1,000 reasoning validation questions, but I did not confirm a total.
- **ChartQA chart count and metric, DVQA size, MultiChartQA size, FigureQA answer type:** not on the abstract pages I opened.
- **UI-Lens:** the CVF open-access page returned 403. Authors, size (4,759 pages) and model count come from the CVPR virtual poster page. How defects were produced, the F1 values and the proceedings page numbers are from search summaries only.
- **GlitchBench:** sizes and the LLM-judge detail are from search summaries; the abstract page gave only the title, authors and "CVPR 2024".
- **AAAI OJS page for CrossCheck-Bench:** "Access Denied" (bot protection). Confirmed through Crossref and arXiv instead.
- **MMIR clean controls:** I did not see clean (no-error) controls described. That is absence in what I read, not a confirmed absence.
- **CHARTOM venue:** none on the arXiv page.
- **Minor items** (ChartCheck, ChartFC, CHOCOLATE, ChartHal, CHART NOISe): search summaries only; authors and venues not confirmed.
- **Repo-reported figures in section 7** (Q4 and Q5): taken from `CLAUDE.md`, not re-checked here.
- **Search coverage:** searches on misleading charts, chart-text-table inconsistency, UI/GUI anomaly detection, chart fact-checking, dashboard benchmarks, scientific figure-text inconsistency, chart hallucination, and synthetic dashboards with fault injection. None returned a benchmark of synthetic operational dashboards with planted cross-widget faults. This is a limited, single-day search, so the claim must stay hedged.
