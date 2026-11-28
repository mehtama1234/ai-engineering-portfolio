# T09 — Scientific and biomedical AI

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T09-C`  
**Scope:** benign scientific and biomedical evidence/validation practices; no biological misuse work.

## What people in this area actually do

These roles connect scientific questions, measurements, datasets, models, uncertainty, domain constraints, and the next experiment. They curate and version data, align simulations with experiments, build predictive or generative models, quantify uncertainty, test distribution shift, design acquisition or screening strategies, and communicate whether a result is useful enough to guide a follow-up measurement.

## The simplest sensible approach

Begin with a domain baseline and a clearly defined measurement target. Establish provenance for samples, instruments, preprocessing, labels, simulation assumptions, and splits. Use a model only where it improves a decision such as prioritizing measurements, estimating a property, or identifying a candidate for review. Keep prediction, uncertainty, and experimental confirmation separate.

## Strong approaches and what they show

Materials-property benchmarks show why random held-out accuracy can be misleading: a model trained on one database version may degrade on newer compounds because the distribution changed. OOD tests, model disagreement, feature-space diagnostics, and query-by-committee can reveal where predictions are extrapolations. Uncertainty-aware models can help prioritize measurements, but calibrated uncertainty is not the same as guaranteed correctness.

The strongest scientific AI result is therefore not simply the lowest error. It is a traceable chain from data and measurement provenance through held-out generalization, uncertainty calibration, domain applicability, and an experimental or prospective check where feasible.

**Failure case:** a model ranks novel materials well on a benchmark drawn from the same distribution but fails on compounds outside the training manifold.  
**Practical response:** report in-distribution and OOD performance, uncertainty calibration, coverage, and the conditions under which a prediction should be rejected or escalated.

## Reliable practice

- Version datasets, measurements, simulations, preprocessing, and labels.
- Split by time, source, instrument, site, compound family, or subject where random splitting would leak near-duplicates.
- Report uncertainty, calibration, abstention, and domain of applicability.
- Compare against simple domain baselines and multiple seeds/models.
- Preserve negative results and failed measurements; selection bias can make a discovery pipeline look better than it is.
- Define what evidence would justify the next experiment before using the model to select it.
- Revalidate after instrument, population, protocol, or data-distribution changes.

## Practitioner skill map and comparison frame

Scientific AI practitioners must be bilingual: they work with model metrics, but they also understand how measurements are produced and how a domain expert would act on uncertainty. The critical skills are dataset and instrument provenance, split design, uncertainty calibration, domain-shift analysis, reproducible preprocessing, and experimental decision design. A low test error is only useful if the test set represents the next decision rather than a convenient historical slice.

Compare models using the same measurement definition, data version, split policy, compute budget, and downstream decision. Report both average error and performance by chemical family, instrument, site, time period, or other meaningful group. For uncertainty, ask whether intervals are calibrated, whether coverage changes under shift, and whether abstention improves the selection of what gets measured next. For active selection, evaluate the value of the selected measurements—not only the model's ranking confidence.

**Worked example:** a materials model ranks candidate compounds for measurement. The team should preserve the training database version, identify whether candidates are near known families, report uncertainty and applicability, and compare the selected set with a simple baseline. The result is a prioritization claim, not a discovery claim, until the measurements confirm it.

**Diagnostic failure case:** a model appears highly accurate because near-duplicate compounds cross the random split. A provenance-aware family or time split reveals poor extrapolation. The appropriate response is to revise the split, lower the confidence of the result, and specify what new measurement would reduce the uncertainty.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Random held-out benchmark | Data drawn from a defined historical distribution | Error or ranking score | In-distribution predictive performance | Extrapolation to new families, sites, or instruments |
| Time/family/site split | Shifted source, time, compound family, or instrument | Error by slice and degradation | Generalization under a specified shift | All future shifts or causal usefulness |
| Uncertainty/OOD method | Predictions with applicability and calibration checks | Coverage, calibration, abstention, OOD detection | Triage of where evidence is weak | Guaranteed correctness of uncertain predictions |
| Model-guided selection | Candidate ranking followed by measurement | Selection value and confirmed outcomes | Prioritization utility when measured | Discovery or causal effect without confirmation |

## What the repository demonstrates

The existing scientific/biomedical checkpoints and capability reports emphasize provenance, generalization, uncertainty, and model-to-experiment reasoning. They provide role and research context, not a new scientific experiment or biomedical claim.

## Reading path and open questions

- Review scientific and biomedical checkpoints in the repository.
- Read [materials-property generalization](https://arxiv.org/abs/2210.13597), [OOD materials prediction](https://arxiv.org/abs/2401.08032), and [uncertainty benchmarks](https://arxiv.org/abs/2211.02235).
- Read the [uncertainty-aware materials characterization study](https://www.nature.com/articles/s41598-026-51212-8).

Open questions: how should uncertainty be calibrated under domain shift; what is the right unit of generalization for a scientific dataset; and what evidence distinguishes useful prioritization from an attractive but unverified ranking?

## Claims requiring ledger support

- `T09-C01`: Benchmark accuracy can overstate scientific generalization under distribution shift. **Label:** primary materials research.
- `T09-C02`: Uncertainty, OOD detection, and provenance are decision evidence, not optional metadata. **Label:** primary research plus practice synthesis.
- `T09-C03`: Model results should specify what evidence would justify a next experiment. **Label:** repository evidence plus scientific practice synthesis.
