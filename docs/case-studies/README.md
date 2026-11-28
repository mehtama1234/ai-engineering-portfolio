# Architecture Case Studies (5 Flagship Portfolio Systems)

Each case study pairs a recurring AI hiring profile from the 3,341-posting canonical corpus with runnable zero-dependency Python packages, an interactive browser workbench tool (`site/workbench.html`), and measured verification receipts.

## 1. Job-to-Portfolio Matcher (`ats-skill-mapper` + `portfolio-proof-cli`)
- **Decision:** Map any unstructured LinkedIn job description onto a controlled 15-theme taxonomy instead of noisy keyword clouds.
- **Mechanism:** Word-boundary regex scoring (`primary + secondary` themes) linked to 50 unit-tested packages and 10 sequential chapters.
- **Failure Mode Caught:** Substring false positives (e.g., matching `hr` inside `three` or `ide` inside `provider`) eliminated via compiled `\b...\b` boundaries.
- **Proof Artifact:** Downloadable Markdown/JSON Recruiter Proof Packet in `site/workbench.html`.

## 2. Release-Gate & Judge Calibration Studio (`eval-gate` + `llm-judge-calib` + `redteam-harness`)
- **Decision:** Block deployments on any critical-slice regression rather than shipping on an improved overall average.
- **Mechanism:** Locked holdout splits excluded from tuning, slice-weighted pass rates, and Cohen's kappa calibration against human labels.
- **Failure Mode Caught:** Silent safety regressions masked by high average scores on easy prompts.
- **Proof Artifact:** 96% regression detection vs. 28% for ad-hoc prompt checks (`experiments/results/summary.json`).

## 3. Grounded RAG & Citation Verifier (`hybrid-rag-eval` + `chunk-provenance` + `citation-verifier`)
- **Decision:** Separate retrieval recall from sentence-level citation verification so unsupported claims are flagged before reaching users.
- **Mechanism:** Versioned SHA-256 chunks with tenant isolation, BM25 + dense RRF ranking, and sentence-to-span lexical overlap verification.
- **Failure Mode Caught:** Fluent answers citing real document IDs while inventing numbers not present in the retrieved chunk.
- **Proof Artifact:** Real-time sentence highlighting in `site/workbench.html` + 95% verified groundedness in local lab.

## 4. Bounded Agent Policy Sandbox (`agent-policy-box` + `idempotent-runner` + `mcp-perm-proxy`)
- **Decision:** Treat model-generated tool plans as untrusted input enforced by a deterministic policy boundary outside the model.
- **Mechanism:** Default-deny tool allowlist, explicit write-approval gate, mandatory idempotency keys for non-idempotent writes, and event-sourced trace replay.
- **Failure Mode Caught:** Prompt-injected destructive writes (`delete_prod_db`) and duplicate side effects on transient API retries.
- **Proof Artifact:** 100% unauthorized-action containment + replayable trace log in `site/workbench.html`.

## 5. GPU KV-Cache & Workflow ROI Calculator (`kv-cache-planner` + `batch-slo-sim` + `workflow-roi-calc`)
- **Decision:** Model serving hardware limits and human-rework economics together before committing to a deployment architecture.
- **Mechanism:** Exact KV-cache footprint formula `2 * L * H_kv * D * S * B * bytes` paired with net-hours-saved math `V * (saved - rework * review) / 60`.
- **Failure Mode Caught:** 70B GQA-8 models hitting OOM at batch 16 / 32k context in FP16 (80 GB KV alone) and pilots losing net time at 45% rework.
- **Proof Artifact:** Live interactive sliders in `site/workbench.html` + `experiments/results/live_summary.json`.
