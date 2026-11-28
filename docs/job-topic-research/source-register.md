# AI Jobs topic research source register

Snapshot date: 2026-11-23

| Source ID | Topic | Source | What was read | Evidence label | Limitation |
|---|---|---|---|---|---|
| T01-S01 | T01 | `tutorials/notes/llm-evaluation-and-safety.md` | Full repository note | repository role/research evidence | Existing synthesis; not independent proof of performance |
| T01-S02 | T01 | `reports/adjudicated-capability-report.md` | Targeted evaluation/observability hits | adjudicated job evidence | Bounded sample; not labor-market prevalence |
| T01-S03 | T01 | https://arxiv.org/abs/2211.09110 | Abstract and framework description | primary paper | Framework breadth does not prove deployment validity |
| T01-S04 | T01 | https://crfm-helm.readthedocs.io/en/latest/ | Official framework documentation | official artifact documentation | Documentation describes capabilities, not every result's reproducibility |
| T01-S05 | T01 | https://arxiv.org/abs/2406.12624 | Abstract and reported judge-alignment findings | primary paper | Controlled task setting; results may not transfer to every domain |
| T01-S06 | T01 | https://github.com/openai/evals | Framework and registry description | official open-source artifact | Framework availability is not evidence that a custom eval is valid |
| T01-S07 | T01 | https://github.com/openai/evals/blob/main/docs/build-eval.md | Basic and custom eval guidance | official documentation | Guidance, not an independent benchmark result |
| T01-S08 | T01 | https://opentelemetry.io/docs/concepts/signals/ | Definitions of traces, metrics, logs, baggage | official documentation | General observability specification |
| T01-S09 | T01 | https://opentelemetry.io/docs/concepts/observability-primer/ | Instrumentation and trace/metric/log roles | official documentation | Does not prescribe AI-specific evaluation |
| T01-S10 | T01 | https://opentelemetry.io/docs/concepts/signals/metrics/ | Cardinality and metric-cost guidance | official documentation | Operational guidance, not a measured AI deployment study |
| T02-S01 | T02 | `tutorials/notes/rag-and-context-engineering.md` | Existing repository note | repository research evidence | Existing synthesis; not independent proof of performance |
| T02-S02 | T02 | `tutorials/notes/ai-data-and-platform-engineering.md` | Existing repository note | repository role/research evidence | Bounded job corpus and synthesis |
| T02-S03 | T02 | https://arxiv.org/abs/2405.07437 | Survey abstract and evaluation framing | research survey | Survey synthesis; benchmark conclusions remain task-dependent |
| T02-S04 | T02 | https://docs.opensearch.org/latest/vector-search/ai-search/hybrid-search/ | Hybrid ingestion, fusion, normalization, and RRF documentation | official documentation | Vendor documentation, not an independent comparative result |
| T02-S05 | T02 | https://docs.opensearch.org/latest/search-plugins/keyword-search/ | BM25 description | official documentation | General search documentation |
| T02-S06 | T02 | https://docs.opensearch.org/latest/search-plugins/search-relevance/optimize-hybrid-search/ | Need for query sets and judgments when tuning hybrid search | official documentation | Guidance, not proof of a universal configuration |
| T02-S07 | T02 | https://www.postgresql.org/docs/current/textsearch.html | Full-text search capabilities | official documentation | Database documentation; workload fit remains local |
| T02-S08 | T02 | https://arxiv.org/abs/2604.01733 | Text-and-table retrieval comparison abstract | primary benchmark paper | Financial QA workload; not universal |
| T03-S01 | T03 | `tutorials/notes/agents-and-tool-systems.md` | Existing repository note | repository role/research evidence | Existing synthesis; not independent production proof |
| T03-S02 | T03 | https://arxiv.org/abs/2601.06112 | Reliability dimensions and benchmark abstract | primary benchmark paper | Limited domains/models; reported abstract results need full-paper audit |
| T03-S03 | T03 | https://arxiv.org/abs/2206.10498 | Planning benchmark framing | primary benchmark paper | Planning results do not alone prove end-to-end reliability |
| T04-S01 | T04 | `tutorials/notes/inference-and-serving.md` | Existing repository note | repository role/research evidence | Existing synthesis; no new benchmark run |
| T04-S02 | T04 | https://arxiv.org/abs/2309.06180 | PagedAttention method and reported comparison | primary systems paper | Specific systems/workloads; not universal |
| T04-S03 | T04 | https://www.usenix.org/conference/osdi22/presentation/yu | Iteration-level scheduling | primary systems paper | Historical system and workload conditions |
| T04-S04 | T04 | https://docs.vllm.ai/en/v0.10.0/ | Current serving features | official documentation | Capability listing, not independent performance evidence |
| T04-S05 | T04 | https://arxiv.org/abs/2402.01528 | Draft-model latency dependence in speculative decoding | primary paper | Technique-specific analysis; deployment fit remains local |
| T05-S01 | T05 | `tutorials/notes/post-training-and-preference-optimization.md` | Existing repository note | repository research evidence | Existing synthesis; no new training run |
| T05-S02 | T05 | https://arxiv.org/abs/2305.18290 | DPO formulation and reported results | primary paper | Results are setting- and budget-dependent |
| T05-S03 | T05 | https://arxiv.org/abs/2403.01857 | RLHF/DPO comparative analysis | primary paper | Theoretical/experimental comparison; not a universal ranking |
| T06-S01 | T06 | `tutorials/notes/ai-governance-and-responsible-delivery.md` | Existing repository note | repository role/research evidence | Existing synthesis; not a security certification |
| T06-S02 | T06 | https://airc.nist.gov/airmf-resources/airmf/ | AI RMF purpose and lifecycle framing | official guidance | Voluntary framework; does not certify a system |
| T06-S03 | T06 | https://genai.owasp.org/top-10-for-llm-applications-2026/ | Current LLM application risk categories | official defensive guidance | Risk taxonomy and mitigations, not deployment proof |
| T06-S04 | T06 | https://genai.owasp.org/llm2026/llm012026-prompt-injection/ | Prompt-injection boundary and impacts | official defensive guidance | Guidance; residual risk remains context-dependent |
| T07-S01 | T07 | `reports/research-entry-2026-11-17.md` | Robotics and physical-AI checkpoints | repository research evidence | Existing synthesis; no new robot experiment |
| T07-S02 | T07 | https://arxiv.org/abs/2307.15320 | Visual sim-to-real benchmark and transfer results | primary robotics paper | Robot/task/simulator-specific |
| T07-S03 | T07 | https://arxiv.org/abs/2103.11881 | Uncertainty-based failure recovery | primary robotics paper | Task-specific recovery evidence |
| T07-S04 | T07 | https://arxiv.org/abs/2409.14674 | Language-guided recovery policy | primary robotics paper | Reported settings require full-paper inspection |
| T08-S01 | T08 | `reports/research-entry-2026-11-17.md` | Hardware/accelerator checkpoints | repository research evidence | Existing synthesis; no new hardware experiment |
| T08-S02 | T08 | https://mlcommons.org/working-groups/benchmarks/inference/ | MLPerf purpose and benchmark methodology | official benchmark guidance | Benchmark suite is not every workload |
| T08-S03 | T08 | https://mlcommons.org/benchmarks/inference-edge/ | Scenarios, metrics, quality targets | official benchmark guidance | Rules remain the authoritative source |
| T08-S04 | T08 | https://github.com/mlcommons/inference_policies/blob/master/inference_rules.adoc | Official inference rules | official benchmark rules | Results are conditional on compliance and scenario |
| T09-S01 | T09 | `reports/research-entry-2026-11-17.md` | Scientific/biomedical checkpoints | repository research evidence | Existing synthesis; no new experiment |
| T09-S02 | T09 | https://arxiv.org/abs/2210.13597 | Materials-property distribution-shift analysis | primary research | Materials-specific result |
| T09-S03 | T09 | https://arxiv.org/abs/2401.08032 | OOD materials-property benchmark | primary research | Domain-specific benchmark |
| T09-S04 | T09 | https://arxiv.org/abs/2211.02235 | Uncertainty quantification benchmark | primary research | Methods and tasks are materials-specific |
| T09-S05 | T09 | https://www.nature.com/articles/s41598-026-51212-8 | Uncertainty-aware simulation/experiment study | primary research | Proof-of-concept; not comprehensive OOD validation |
| T10-S01 | T10 | `tutorials/notes/healthcare-and-regulated-ai.md` | Existing repository note | repository role/research evidence | Existing synthesis; not clinical validation |
| T10-S02 | T10 | https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software | Current FDA CDS guidance | official regulator guidance | Guidance is not legal advice or approval |
| T10-S03 | T10 | https://www.fda.gov/medical-devices/artificial-intelligence-enabled-medical-devices/transparency-machine-learning-enabled-medical-devices-guiding-principles | FDA transparency principles | official regulator guidance | Principles, not a deployment outcome |
| T10-S04 | T10 | https://www.who.int/Publications/i/item/9789240029200 | WHO ethics and governance guidance | official public guidance | Global guidance; local requirements vary |
| T11-S01 | T11 | `tutorials/notes/ai-product-and-transformation.md` | Existing product/transformation note | repository role/research evidence | Existing synthesis; no causal ROI proof |
| T11-S02 | T11 | `reports/research-entry-2026-11-17.md` | Applied product and workflow checkpoints | repository research evidence | Bounded job evidence; not market prevalence |
| T12-S01 | T12 | `reports/research-entry-2026-11-17.md` | Voice/audio/multimodal checkpoints | repository research evidence | Existing synthesis; no new live evaluation |
| T12-S02 | T12 | https://arxiv.org/abs/2608.25218 | Turn-taking benchmark and interaction-style findings | primary benchmark paper | Benchmark protocol and date-specific systems |
| T12-S03 | T12 | https://arxiv.org/abs/2611.02430 | Multi-dimensional real-time voice benchmark | primary benchmark paper | Benchmark protocol and system versions are specific |
| T12-S04 | T12 | https://developers.googleblog.com/en/achieve-real-time-interaction-build-with-the-live-api/ | VAD, interruption, streaming, session resumption | official engineering guidance | Vendor guidance, not independent performance evidence |
| T12-S05 | T12 | https://developers.googleblog.com/how-to-evaluate-live-voice-agents-in-adk/ | Spoken-dialogue evaluation loop | official engineering guidance | Vendor guidance; useful method lead |
| T13-S01 | T13 | `reports/research-entry-2026-11-17.md` | Energy/climate/infrastructure checkpoints | repository research evidence | Existing synthesis; no live control change |
| T13-S02 | T13 | https://www.nature.com/articles/s41467-026-69015-w | Probabilistic day-ahead energy forecasting and reserve allocation | primary research | Region/data/decision setting specific |
| T13-S03 | T13 | https://www.nature.com/articles/s41467-026-73817-3 | PV forecasting across plants and horizons | primary research | Plant and dataset setting specific |
| T13-S04 | T13 | https://arxiv.org/abs/2007.12129 | Energy-management digital twin | primary research | Case-study and simulation conditions |
| T14-S01 | T14 | `reports/research-entry-2026-11-17.md` | Autonomy/inspection/assurance checkpoints | repository research evidence | Existing synthesis; no field deployment |
| T14-S02 | T14 | https://arxiv.org/abs/2302.02885 | Runtime assurance for spacecraft inspection | primary assurance research | Translational research setting |
| T14-S03 | T14 | https://www.faa.gov/aircraft/air_cert/step/roadmap_for_AI_safety_assurance | FAA AI safety-assurance roadmap | official regulator guidance | Roadmap, not a certification decision |

## Source inspection appendix

The table above is the compact register. This appendix records the audit date, inspection location, finding, and access gap for every registered source. `Abstract / landing page` means the full artifact was not inspected; `official page or documentation` means the cited guidance or rules page was read; repository entries identify the existing file or checkpoint as the inspected location. Dates are retrieval/inspection dates, not publication dates.

| Source ID | Inspected | Location | Finding | Access gap / limit |
|---|---|---|---|---|
| T01-S01 | 2026-11-17 | repository note | Existing evaluation role and practice synthesis | Not independent performance proof |
| T01-S02 | 2026-11-17 | adjudicated report | Role evidence for reproducible evaluation and observability | Bounded job sample |
| T01-S03 | 2026-11-23 | abstract / landing page | HELM frames scenario and multi-metric evaluation | Deployment validity not established |
| T01-S04 | 2026-11-23 | official documentation | HELM artifacts and framework structure | Not every result independently checked |
| T01-S05 | 2026-11-23 | abstract / landing page | Judge agreement varies by judge and protocol | Controlled study scope |
| T01-S06 | 2026-11-23 | official repository page | Evals supports reference and custom evaluators | Framework availability does not validate a custom eval |
| T01-S07 | 2026-11-23 | official build-eval guide | Basic and custom eval construction guidance | Guidance, not benchmark evidence |
| T01-S08 | 2026-11-23 | official signals documentation | Traces, metrics, logs, and baggage have distinct roles | General observability specification |
| T01-S09 | 2026-11-23 | official primer | Instrumentation links traces, metrics, and logs | Not AI-specific evaluation guidance |
| T01-S10 | 2026-11-23 | official metrics documentation | High cardinality increases metric cost | Operational guidance, not deployment study |
| T02-S01 | 2026-11-17 | repository note | Retrieval/context-engineering practice synthesis | Not independent performance proof |
| T02-S02 | 2026-11-17 | repository note | Data/platform role evidence | Bounded corpus and synthesis |
| T02-S03 | 2026-11-23 | abstract / landing page | RAG evaluation needs component and end-to-end measures | Survey conclusions remain task-dependent |
| T02-S04 | 2026-11-23 | official hybrid-search documentation | Hybrid fusion, normalization, and RRF are supported patterns | Vendor documentation, not comparison |
| T02-S05 | 2026-11-23 | official keyword-search documentation | BM25 is a simple lexical baseline | Workload fit remains local |
| T02-S06 | 2026-11-23 | official relevance documentation | Query sets and judgments are needed for tuning | No universal configuration proof |
| T02-S07 | 2026-11-23 | official PostgreSQL text-search documentation | Database full-text search can be the simpler baseline | Local workload and schema determine fit |
| T02-S08 | 2026-11-23 | abstract / landing page | Text/table retrieval comparison is workload-specific | Financial-QA scope |
| T03-S01 | 2026-11-17 | repository note | Agent/tool role and practice synthesis | Not independent production proof |
| T03-S02 | 2026-11-23 | abstract / landing page | Reliability includes more than task success | Full-paper artifact inspection remains open |
| T03-S03 | 2026-11-23 | abstract / landing page | Planning benchmark isolates planning behavior | Does not prove end-to-end agent reliability |
| T04-S01 | 2026-11-17 | repository note | Serving role and performance tradeoff synthesis | No new benchmark run |
| T04-S02 | 2026-11-23 | abstract / landing page | PagedAttention targets KV-cache memory and serving throughput | Workload/system-specific |
| T04-S03 | 2026-11-23 | conference paper page | Iteration-level scheduling addresses interference | Historical workload conditions |
| T04-S04 | 2026-11-23 | official vLLM documentation | Current serving features and configuration surface | Capability list, not independent performance evidence |
| T04-S05 | 2026-11-23 | abstract / landing page | Speculative decoding depends on draft-model acceptance and overhead | Deployment fit remains local |
| T05-S01 | 2026-11-17 | repository note | Post-training and preference-optimization practice synthesis | No new training run |
| T05-S02 | 2026-11-23 | abstract / landing page | DPO provides a preference-optimization formulation with reported task results | Setting and budget dependent |
| T05-S03 | 2026-11-23 | abstract / landing page | RLHF/DPO tradeoffs depend on comparison design and budget | No universal ranking |
| T06-S01 | 2026-11-17 | repository note | Governance and responsible-delivery practice synthesis | Not a security certification |
| T06-S02 | 2026-11-23 | official AI RMF documentation | Risk management is organized across lifecycle functions | Voluntary framework |
| T06-S03 | 2026-11-23 | official OWASP guidance | LLM application risks and defensive controls are categorized | Taxonomy, not deployment proof |
| T06-S04 | 2026-11-23 | official prompt-injection guidance | Untrusted instructions can cross data/action boundaries | Residual risk is context-dependent |
| T07-S01 | 2026-11-17 | repository research-entry checkpoints | Civilian physical-AI role and assurance synthesis | No new robot experiment |
| T07-S02 | 2026-11-23 | abstract / landing page | Sim-to-real transfer is sensitive to robot/task/simulator conditions | Full setting comparison remains limited |
| T07-S03 | 2026-11-23 | abstract / landing page | Uncertainty can trigger recovery behavior | Task-specific evidence |
| T07-S04 | 2026-11-23 | abstract / landing page | Language-guided recovery is a reported approach | Full-paper inspection remains open |
| T08-S01 | 2026-11-17 | repository research-entry checkpoints | Accelerator systems synthesis emphasizes memory, workload, and measurement layers | No new hardware measurement |
| T08-S02 | 2026-11-23 | official MLPerf methodology | Inference benchmarks define workload/scenario/metric conventions | Suite does not cover every workload |
| T08-S03 | 2026-11-23 | official edge benchmark page | Edge scenarios include quality and performance targets | Rules remain authoritative |
| T08-S04 | 2026-11-23 | official inference rules | Fair comparisons require compliance with scenario rules | Results conditional on compliance |
| T09-S01 | 2026-11-17 | repository research-entry checkpoints | Scientific/biomedical role and evidence synthesis | No new experiment |
| T09-S02 | 2026-11-23 | abstract / landing page | Materials models can degrade under distribution shift | Materials-specific result |
| T09-S03 | 2026-11-23 | abstract / landing page | OOD materials-property evaluation isolates generalization risk | Domain-specific benchmark |
| T09-S04 | 2026-11-23 | abstract / landing page | Uncertainty methods need task-level comparison | Materials-specific methods/tasks |
| T09-S05 | 2026-11-23 | abstract / landing page | Uncertainty-aware simulation/experiment loop is a proof of concept | Not comprehensive OOD validation |
| T10-S01 | 2026-11-17 | repository healthcare note | Regulated-AI role and validation synthesis | Not clinical validation |
| T10-S02 | 2026-11-23 | official FDA guidance page | CDS scope and non-device/device distinctions matter | Guidance is not legal advice or approval |
| T10-S03 | 2026-11-23 | official FDA transparency page | Transparency should cover intended use, performance, and limitations | Principles, not deployment outcome |
| T10-S04 | 2026-11-23 | official WHO publication page | Health-AI governance requires ethics, oversight, and accountability | Local requirements vary |
| T11-S01 | 2026-11-17 | repository product note | Product deployment requires workflow, baseline, adoption, and value measures | No causal ROI proof |
| T11-S02 | 2026-11-17 | repository research-entry checkpoints | Applied product role evidence and workflow themes | Bounded job evidence |
| T12-S01 | 2026-11-17 | repository voice/multimodal checkpoints | Realtime role evidence emphasizes interaction quality | No new live evaluation |
| T12-S02 | 2026-11-23 | abstract / landing page | Turn-taking benchmark measures interaction behavior beyond transcription | Protocol and systems are date-specific |
| T12-S03 | 2026-11-23 | abstract / landing page | Realtime voice requires multidimensional interaction measures | Protocol and versions are specific |
| T12-S04 | 2026-11-23 | official Live API guidance | VAD, interruption, streaming, and session resumption are engineering concerns | Vendor guidance, not independent performance evidence |
| T12-S05 | 2026-11-23 | official evaluation guidance | Spoken-dialogue evaluation should include interaction behavior | Vendor method lead |
| T13-S01 | 2026-11-17 | repository energy checkpoints | Energy/climate role synthesis emphasizes forecasts, constraints, and savings | No live control change |
| T13-S02 | 2026-11-23 | journal article page | Probabilistic forecasts can support reserve/decision allocation | Region/data/decision-specific |
| T13-S03 | 2026-11-23 | journal article page | PV forecasting evidence varies across plants and horizons | Plant and dataset-specific |
| T13-S04 | 2026-11-23 | abstract / landing page | Digital twins connect models to energy-management decisions | Case-study/simulation conditions |
| T14-S01 | 2026-11-17 | repository autonomy checkpoints | Civilian assurance role synthesis emphasizes aborts, overrides, and field evidence | No field deployment |
| T14-S02 | 2026-11-23 | abstract / landing page | Runtime assurance can constrain autonomous inspection behavior | Translational research setting |
| T14-S03 | 2026-11-23 | official FAA roadmap page | AI safety assurance needs a roadmap beyond model accuracy | Roadmap, not certification decision |
