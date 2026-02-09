# NeuroReplicatorX

## 1. Project Overview
NeuroReplicatorX is a reproducible framework for evaluating whether transcriptomic programs associated with pallial- versus subpallial-like neuronal identities are conserved across species. The system provides two complementary workflows: **hypothesis exploration**, which probes parameter space (species, regions, marker sets) using deterministic logic, and **public-data validation**, which reuses cached single-cell or single-nucleus RNA-seq matrices from GEO. NeuroReplicatorX does **not** claim experimental confirmation; it ranks hypotheses, identifies gaps, and documents evidence needed before laboratory validation.

## 2. Conceptual Pipeline
1. **Seed signatures** – curated marker sets representing excitatory, inhibitory, pallial-like, and subpallial-like neuronal programs.  
2. **Species / region targeting** – explicit selection of source species and anatomical targets (e.g., mouse vs rat, BNST vs hypothalamus).  
3. **Public GEO dataset ingestion (optional)** – if cached expression matrices (`data/geo_cache/<GSE>/expression.tsv`) exist, the pipeline scores real data; otherwise it remains in logical mode.  
4. **Quality control & neuronal filtering** – cells failing minimal gene-expression thresholds or with weak neuron signatures are removed; glial signatures can be excluded entirely.  
5. **Signature scoring** – surviving cells are scored against each marker set using transparent averages.  
6. **Lightweight clustering** – per-cell signature vectors are clustered (deterministic k-means) to reveal dominant programs.  
7. **Dataset-level verdicts** – each dataset yields an interpretable verdict (“pallial_like_supported”, “subpallial_like_supported”, “no_support”, or “inconclusive”) with textual justification.  
8. **Cross-dataset consensus** – when multiple GEO datasets are available, their verdicts are combined with explicit voting rules (“high/medium/low” confidence).  

Every stage emits structured JSON and Markdown describing assumptions, filters, and outcomes so that reviewers can audit the logic.

## 3. Example: Focused Discovery Run (Trial 013)
Trial 013 (from a recent fuzz run) targeted **mouse + rat** species in the **BNST** and **hypothalamus**. These regions are subpallial-derived and are expected to harbor GABAergic/subpallial markers. The pipeline issued a **`subpallial_like_supported`** verdict, indicating that the supplied marker sets are more consistent with subpallial programs than with glial or pallial alternatives.

```bash
py -m neuroreplicatorx discover \
  --profile studies/_examples/discovery_mouse_to_rat.yaml \
  --target-species rat --target-species mouse \
  --target-region BNST --target-region Hypothalamus \
  --neuronal-only \
  --run-id trial_013
```

Interpretation (conservative): the marker hierarchy used in Trial 013 is consistent with known subpallial-derived regions (BNST, hypothalamus). This provides **preliminary evidence** that the signatures retain discriminatory power, but it is **not** a claim of experimental replication.

## 4. Robustness Testing via Fuzzing
NeuroReplicatorX includes a fuzzing harness (`nrpx fuzz`) that randomly samples species and regions, executes the discovery pipeline repeatedly, and records summarized metrics. Fuzzing verifies:
- pipeline stability under diverse parameter choices,
- deterministic decision-making,
- graceful failure/skip handling (e.g., missing GEO matrices).

When no GEO expression matrices are provided, trials run purely in logical mode; consequently, `cells_neuronal` and `cluster_count` may be zero. This is expected and scientifically acceptable: such runs probe decision logic, not biological validation.

## 5. Interpreting the Metrics
- **`cells_neuronal`** – number of cells retained after QC + neuronal filtering; zero indicates logical-only runs or missing matrices.  
- **`cluster_count`** – number of lightweight clusters; zero if no cells passed QC.  
- **`consensus_verdict_code`** – dataset-level or cross-dataset verdict (logical and explainable).  
- **`skip_reason`** – present when a dataset lacks usable data (e.g., missing `expression.tsv`).  

Logical verdicts (mock mode) ensure transparency of the rule-set; biologically validated verdicts require cached public matrices and successful QC.

## 6. Reproducibility
- Deterministic seeds for fuzzing (`--seed`) and timestamped run IDs (`outputs/<run_id>`).  
- YAML-based profiles (`studies/.../study.yaml` + `markers.yaml`) keep parameters version-controlled.  
- GEO data caching (`data/geo_cache/<GSE>/expression.tsv` + metadata) ensures offline reproducibility.  
- Structured outputs (`report.md`, `metrics.json`, `summary.csv/json`) document every run.

## 7. Limitations
- Designed for relatively small marker-driven datasets; no large-scale batching yet.  
- Marker-based scoring only; no differential expression or pathway enrichment.  
- No trajectory inference or integration with latent-space models.  
- Does not claim cell-type discovery or experimental replication—only prioritization.

## 8. Roadmap (V1.4+)
- Weighted consensus across multiple GEO datasets (e.g., size- or quality-aware voting).  
- Optional Scanpy/AnnData integration for richer clustering and visualization.  
- Expression-aware fuzzing that pulls from cached matrices.  
- Optional statistical testing (e.g., permutation-based signature separation metrics).

---
NeuroReplicatorX welcomes collaboration with academic and industrial labs seeking transparent hypothesis-prioritization tooling; the project is evolving and intentionally conservative rather than production-certified.*** End Patch*** End Patch to=functions.apply_patch"][commentary to=functions.apply_patch code="*** Begin Patch*** Add File: README.md
# NeuroReplicatorX

## 1. Project Overview
NeuroReplicatorX is a reproducible framework for evaluating whether transcriptomic programs associated with pallial- versus subpallial-like neuronal identities are conserved across species. The system provides two complementary workflows: **hypothesis exploration**, which probes parameter space (species, regions, marker sets) using deterministic logic, and **public-data validation**, which reuses cached single-cell or single-nucleus RNA-seq matrices from GEO. NeuroReplicatorX does **not** claim experimental confirmation; it ranks hypotheses, identifies gaps, and documents evidence needed before laboratory validation.

## 2. Conceptual Pipeline
1. **Seed signatures** – curated marker sets representing excitatory, inhibitory, pallial-like, and subpallial-like neuronal programs.  
2. **Species / region targeting** – explicit selection of source species and anatomical targets (e.g., mouse vs rat, BNST vs hypothalamus).  
3. **Public GEO dataset ingestion (optional)** – if cached expression matrices (`data/geo_cache/<GSE>/expression.tsv`) exist, the pipeline scores real data; otherwise it remains in logical mode.  
4. **Quality control & neuronal filtering** – cells failing minimal gene-expression thresholds or with weak neuron signatures are removed; glial signatures can be excluded entirely.  
5. **Signature scoring** – surviving cells are scored against each marker set using transparent averages.  
6. **Lightweight clustering** – per-cell signature vectors are clustered (deterministic k-means) to reveal dominant programs.  
7. **Dataset-level verdicts** – each dataset yields an interpretable verdict (“pallial_like_supported”, “subpallial_like_supported”, “no_support”, or “inconclusive”) with textual justification.  
8. **Cross-dataset consensus** – when multiple GEO datasets are available, their verdicts are combined with explicit voting rules (“high/medium/low” confidence).  

Every stage emits structured JSON and Markdown describing assumptions, filters, and outcomes so that reviewers can audit the logic.

## 3. Example: Focused Discovery Run (Trial 013)
Trial 013 (from a recent fuzz run) targeted **mouse + rat** species in the **BNST** and **hypothalamus**. These regions are subpallial-derived and are expected to harbor GABAergic/subpallial markers. The pipeline issued a **`subpallial_like_supported`** verdict, indicating that the supplied marker sets are more consistent with subpallial programs than with glial or pallial alternatives.

```bash
py -m neuroreplicatorx discover \
  --profile studies/_examples/discovery_mouse_to_rat.yaml \
  --target-species rat --target-species mouse \
  --target-region BNST --target-region Hypothalamus \
  --neuronal-only \
  --run-id trial_013
```

Interpretation (conservative): the marker hierarchy used in Trial 013 is consistent with known subpallial-derived regions (BNST, hypothalamus). This provides **preliminary evidence** that the signatures retain discriminatory power, but it is **not** a claim of experimental replication.

## 4. Robustness Testing via Fuzzing
NeuroReplicatorX includes a fuzzing harness (`nrpx fuzz`) that randomly samples species and regions, executes the discovery pipeline repeatedly, and records summarized metrics. Fuzzing verifies:
- pipeline stability under diverse parameter choices,
- deterministic decision-making,
- graceful failure/skip handling (e.g., missing GEO matrices).

When no GEO expression matrices are provided, trials run purely in logical mode; consequently, `cells_neuronal` and `cluster_count` may be zero. This is expected and scientifically acceptable: such runs probe decision logic, not biological validation.

## 5. Interpreting the Metrics
- **`cells_neuronal`** – number of cells retained after QC + neuronal filtering; zero indicates logical-only runs or missing matrices.  
- **`cluster_count`** – number of lightweight clusters; zero if no cells passed QC.  
- **`consensus_verdict_code`** – dataset-level or cross-dataset verdict (logical and explainable).  
- **`skip_reason`** – present when a dataset lacks usable data (e.g., missing `expression.tsv`).  

Logical verdicts (mock mode) ensure transparency of the rule-set; biologically validated verdicts require cached public matrices and successful QC.

## 6. Reproducibility
- Deterministic seeds for fuzzing (`--seed`) and timestamped run IDs (`outputs/<run_id>`).  
- YAML-based profiles (`studies/.../study.yaml` + `markers.yaml`) keep parameters version-controlled.  
- GEO data caching (`data/geo_cache/<GSE>/expression.tsv` + metadata) ensures offline reproducibility.  
- Structured outputs (`report.md`, `metrics.json`, `summary.csv/json`) document every run.

## 7. Limitations
- Designed for relatively small marker-driven datasets; no large-scale batching yet.  
- Marker-based scoring only; no differential expression or pathway enrichment.  
- No trajectory inference or integration with latent-space models.  
- Does not claim cell-type discovery or experimental replication—only prioritization.

## 8. Roadmap (V1.4+)
- Weighted consensus across multiple GEO datasets (e.g., size- or quality-aware voting).  
- Optional Scanpy/AnnData integration for richer clustering and visualization.  
- Expression-aware fuzzing that pulls from cached matrices.  
- Optional statistical testing (e.g., permutation-based signature separation metrics).

---
NeuroReplicatorX welcomes collaboration with academic and industrial labs seeking transparent hypothesis-prioritization tooling; the project is evolving and intentionally conservative rather than production-certified.
