"""Core orchestration engine for DataForge: Post-Training Data Hygiene & Ablation Workbench."""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any

from ._bootstrap import PRODUCT_ROOT, WRAPPED_PACKAGES, bootstrap_packages

bootstrap_packages()

import ablation_ledger as al  # noqa: E402
import dpo_rlhf_sim as dpo  # noqa: E402
import leakage_detector as ld  # noqa: E402
import pref_pair_auditor as ppa  # noqa: E402
import synth_data_filter as sdf  # noqa: E402

SCENARIOS_PATH: Path = PRODUCT_ROOT / "data" / "sample_scenarios.json"
VALID_LANDSCAPES: tuple[str, ...] = (
    "clean",
    "noisy_preferences",
    "length_bias_hacking",
    "adversarial_overopt",
)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge override keys into a deep copy of base."""
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


class DataForgeEngine:
    """Composes all 5 post-training data hygiene & ablation packages into a single pipeline."""

    product_name: str = "dataforge"
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = scenarios_path or SCENARIOS_PATH
        self._raw_data = self._load_scenarios_file()
        self._scenarios_by_id: dict[str, dict[str, Any]] = {
            s["id"]: s for s in self._raw_data["scenarios"]
        }
        self._default_scenario_id: str = self._raw_data.get(
            "default_scenario", self._raw_data["scenarios"][0]["id"]
        )

    def _load_scenarios_file(self) -> dict[str, Any]:
        with self._scenarios_path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Return metadata and full definitions for all sample scenarios."""
        return [copy.deepcopy(s) for s in self._raw_data["scenarios"]]

    def get_scenario(self, scenario_id: str | None = None) -> dict[str, Any]:
        if scenario_id is not None and not isinstance(scenario_id, str):
            raise ValueError("scenario_id must be a string")
        sid = scenario_id or self._default_scenario_id
        if sid not in self._scenarios_by_id:
            valid = ", ".join(sorted(self._scenarios_by_id))
            raise ValueError(f"Unknown scenario_id '{sid}'. Valid scenarios: {valid}")
        return copy.deepcopy(self._scenarios_by_id[sid])

    def _run_pref_pair_stage(self, cfg: dict[str, Any], raw_pairs: list[dict[str, Any]]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("Section 'pref_audit_config' must be a JSON object")
        if not isinstance(raw_pairs, list) or not raw_pairs:
            raise ValueError("preference_pairs must be a non-empty list")
        for idx, item in enumerate(raw_pairs):
            if not isinstance(item, dict):
                raise ValueError(f"preference_pairs[{idx}] must be a JSON object")
        pairs = [ppa.PreferencePair.from_dict(item) for item in raw_pairs]
        audit_config = ppa.AuditConfig(
            length_bias_threshold=float(cfg.get("length_bias_threshold", 0.10)),
            p_value_alpha=float(cfg.get("p_value_alpha", 0.05)),
            max_tie_rate=float(cfg.get("max_tie_rate", 0.15)),
            max_flip_rate=float(cfg.get("max_flip_rate", 0.05)),
            min_agreement_rate=float(cfg.get("min_agreement_rate", 0.70)),
        )
        audit_report = ppa.audit_preference_pairs(pairs, config=audit_config)
        transitivity = ppa.detect_transitivity_violations(
            pairs, max_violation_rate=float(cfg.get("max_violation_rate", 0.0))
        )
        confusion = ppa.compute_annotator_confusion_matrix(pairs)
        debiased = ppa.sample_debiased_subset(
            pairs,
            target_longer_rate=float(cfg.get("target_longer_rate", 0.50)),
            max_pairs=cfg.get("max_debiased_pairs"),
            drop_ties=bool(cfg.get("drop_ties", True)),
            drop_flips=bool(cfg.get("drop_flips", True)),
            deduplicate=bool(cfg.get("deduplicate", True)),
            drop_cycles=bool(cfg.get("drop_cycles", True)),
            seed=int(cfg.get("seed", 42)),
        )
        audit_dict = audit_report.to_dict()
        trans_dict = transitivity.to_dict()
        return {
            "package": "pref-pair-auditor",
            "passed": bool(audit_report.passed and not transitivity.flagged),
            "warnings": list(audit_report.warnings),
            "total_pairs": audit_report.total_pairs,
            "longer_chosen_rate": round(float(audit_report.length_bias.longer_chosen_rate), 4),
            "tie_rate": round(float(audit_report.ties.tie_rate), 4),
            "flip_rate": round(float(audit_report.label_flips.flip_rate), 4),
            "transitivity_cycle_count": int(transitivity.cycle_count),
            "debiased_selected_count": int(debiased.selected_count),
            "audit": audit_dict,
            "transitivity": trans_dict,
            "annotator_confusion": confusion.to_dict(),
            "debiased_subset": debiased.to_summary_dict(),
        }

    def _run_synth_filter_stage(self, cfg: dict[str, Any], raw_samples: list[dict[str, Any]]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("Section 'synth_filter_config' must be a JSON object")
        if not isinstance(raw_samples, list) or not raw_samples:
            raise ValueError("synthetic_samples must be a non-empty list")
        for idx, item in enumerate(raw_samples):
            if not isinstance(item, dict):
                raise ValueError(f"synthetic_samples[{idx}] must be a JSON object")
            if item.get("metadata") is not None and not isinstance(item.get("metadata"), dict):
                raise ValueError(f"synthetic_samples[{idx}].metadata must be a JSON object")
        samples = [
            sdf.Sample(
                sample_id=str(item["sample_id"]),
                text=str(item["text"]),
                domain=str(item.get("domain", "general")),
                metadata=dict(item.get("metadata") or {}),
            )
            for item in raw_samples
        ]
        ngram_size = int(cfg.get("ngram_size", 3))
        jaccard_threshold = float(cfg.get("jaccard_threshold", 0.72))
        diversity_budget = cfg.get("diversity_budget")
        filter_config = sdf.FilterConfig(
            min_chars=int(cfg.get("min_chars", 24)),
            min_tokens=int(cfg.get("min_tokens", 6)),
            ngram_size=ngram_size,
            jaccard_threshold=jaccard_threshold,
            min_complexity=float(cfg.get("min_complexity", 0.30)),
            max_repetition_ratio=float(cfg.get("max_repetition_ratio", 0.40)),
            diversity_budget=int(diversity_budget) if diversity_budget is not None else None,
            max_domain_share=float(cfg.get("max_domain_share", 1.0)),
        )
        filter_report = sdf.filter_dataset(samples, config=filter_config)
        clustering = sdf.cluster_near_duplicates(
            samples,
            ngram_size=ngram_size,
            jaccard_threshold=jaccard_threshold,
        )
        kept_ids = {k.sample_id for k in filter_report.kept}
        kept_sample_objs = [s for s in samples if s.sample_id in kept_ids]
        curve_input = kept_sample_objs if len(kept_sample_objs) >= 2 else samples
        diversity_curve = sdf.compute_self_bleu_curve(
            curve_input,
            max_n=int(cfg.get("self_bleu_max_n", 4)),
            ngram_size=ngram_size,
        )
        balance_budget = int(cfg.get("balance_budget", max(1, min(len(curve_input), 6))))
        difficulty_balance = sdf.balance_difficulty_bins(
            curve_input,
            budget=balance_budget,
            ngram_size=ngram_size,
        )
        keep_rate = (
            filter_report.total_kept / filter_report.total_input
            if filter_report.total_input > 0
            else 0.0
        )
        return {
            "package": "synth-data-filter",
            "total_input": filter_report.total_input,
            "total_kept": filter_report.total_kept,
            "total_rejected": filter_report.total_rejected,
            "keep_rate": round(keep_rate, 4),
            "mean_complexity": round(float(filter_report.mean_complexity), 4),
            "dedup_reduction_ratio": round(float(clustering.dedup_reduction_ratio), 4),
            "diversity_index": round(float(diversity_curve.diversity_index), 4),
            "final_self_bleu": round(float(diversity_curve.final_self_bleu), 4),
            "filter_report": filter_report.to_dict(),
            "clustering": clustering.to_dict(),
            "diversity_curve": diversity_curve.to_dict(),
            "difficulty_balance": difficulty_balance.to_dict(),
        }

    def _run_leakage_stage(
        self,
        cfg: dict[str, Any],
        raw_corpus: list[dict[str, Any]],
        raw_benchmark: list[dict[str, Any]],
        item_scores: dict[str, float] | None,
    ) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("Section 'leakage_config' must be a JSON object")
        if (
            not isinstance(raw_corpus, list)
            or not raw_corpus
            or not isinstance(raw_benchmark, list)
            or not raw_benchmark
        ):
            raise ValueError("corpus_docs and benchmark_docs must both be non-empty lists")
        if item_scores is not None and not isinstance(item_scores, dict):
            raise ValueError("Section 'benchmark_item_scores' must be a JSON object")
        for list_name, docs in (("corpus_docs", raw_corpus), ("benchmark_docs", raw_benchmark)):
            for idx, item in enumerate(docs):
                if not isinstance(item, dict):
                    raise ValueError(f"{list_name}[{idx}] must be a JSON object")
                if item.get("metadata") is not None and not isinstance(item.get("metadata"), dict):
                    raise ValueError(f"{list_name}[{idx}].metadata must be a JSON object")
        corpus_docs = [
            ld.Document(
                doc_id=str(item["doc_id"]),
                text=str(item["text"]),
                metadata=dict(item.get("metadata") or {}),
            )
            for item in raw_corpus
        ]
        benchmark_docs = [
            ld.Document(
                doc_id=str(item["doc_id"]),
                text=str(item["text"]),
                metadata=dict(item.get("metadata") or {}),
            )
            for item in raw_benchmark
        ]
        scan_cfg = ld.ScanConfig(
            ngram_size=int(cfg.get("ngram_size", 5)),
            min_containment=float(cfg.get("min_containment", 0.25)),
            min_fuzzy_ratio=float(cfg.get("min_fuzzy_ratio", 0.72)),
            min_exact_span=int(cfg.get("min_exact_span", 6)),
        )
        standard_report = ld.ContaminationScanner(scan_cfg).scan(corpus_docs, benchmark_docs)

        lsh_cfg = ld.Scanner13GramConfig(
            exact_ngram_size=int(cfg.get("exact_ngram_size", 13)),
            min_exact_13gram_hits=int(cfg.get("min_exact_13gram_hits", 1)),
            min_paraphrase_containment=float(cfg.get("min_paraphrase_containment", 0.45)),
            min_minhash_similarity=float(cfg.get("min_minhash_similarity", 0.45)),
        )
        observed_score = cfg.get("observed_score")
        lsh_report = ld.MinHash13GramScanner(lsh_cfg).scan(
            corpus_docs,
            benchmark_docs,
            item_scores=item_scores,
            observed_score=float(observed_score) if observed_score is not None else None,
        )
        max_rate = max(
            float(standard_report.contamination_rate),
            float(lsh_report.contamination_rate),
        )
        max_allowed = float(cfg.get("max_allowed_contamination", 0.10))
        return {
            "package": "leakage-detector",
            "passed": max_rate <= max_allowed,
            "standard_contamination_rate": round(float(standard_report.contamination_rate), 4),
            "lsh_13gram_contamination_rate": round(float(lsh_report.contamination_rate), 4),
            "max_contamination_rate": round(max_rate, 4),
            "max_allowed_contamination": max_allowed,
            "contaminated_benchmark_count": max(
                int(standard_report.contaminated_benchmark_count),
                int(lsh_report.contaminated_count),
            ),
            "standard_scan": standard_report.to_dict(),
            "lsh_13gram_scan": lsh_report.to_dict(),
            "inflation_bounds": (
                lsh_report.inflation_bounds.to_dict()
                if lsh_report.inflation_bounds is not None
                else None
            ),
        }

    def _run_dpo_sim_stage(self, cfg: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("Section 'dpo_sim_config' must be a JSON object")
        num_pairs = int(cfg.get("num_pairs", 28))
        noise_rate = float(cfg.get("noise_rate", 0.10))
        num_steps = int(cfg.get("num_steps", 24))
        learning_rate = float(cfg.get("learning_rate", 0.25))
        beta = float(cfg.get("beta", 0.20))
        target_kl = float(cfg.get("target_kl", 0.15))
        simpo_gamma = float(cfg.get("simpo_gamma", 0.50))
        orpo_lambda = float(cfg.get("orpo_lambda", 0.20))
        kl_collapse_threshold = float(cfg.get("kl_collapse_threshold", 2.5))
        landscape = str(cfg.get("landscape", "adversarial_overopt"))
        seed = int(cfg.get("seed", 42))

        if landscape not in VALID_LANDSCAPES:
            raise ValueError(
                f"Invalid landscape '{landscape}'. Valid landscapes: {', '.join(VALID_LANDSCAPES)}"
            )

        pairs = dpo.generate_preference_dataset(
            num_pairs=num_pairs,
            noise_rate=noise_rate,
            seed=seed,
        )
        schedule_specs = [
            (
                dpo.BetaSchedule(name="dpo_constant", kind="constant", beta_start=beta),
                dpo.SimulationConfig(
                    objective="dpo",
                    num_steps=num_steps,
                    learning_rate=learning_rate,
                ),
            ),
            (
                dpo.BetaSchedule(
                    name="dpo_kl_adaptive",
                    kind="kl_adaptive",
                    beta_start=beta,
                    target_kl=target_kl,
                ),
                dpo.SimulationConfig(
                    objective="dpo",
                    num_steps=num_steps,
                    learning_rate=learning_rate,
                ),
            ),
            (
                dpo.BetaSchedule(
                    name="ipo_cosine",
                    kind="cosine_decay",
                    beta_start=max(beta * 1.4, 0.05),
                    beta_end=max(beta * 0.7, 0.03),
                ),
                dpo.SimulationConfig(
                    objective="ipo",
                    num_steps=num_steps,
                    learning_rate=learning_rate,
                ),
            ),
        ]
        sched_report = dpo.compare_schedules(pairs, schedule_specs)

        landscape_pairs = dpo.generate_reward_landscape(
            landscape=landscape,  # type: ignore[arg-type]
            num_pairs=num_pairs,
            seed=seed,
        )
        algo_report = dpo.compare_preference_algorithms(
            landscape_pairs,
            landscape=landscape,  # type: ignore[arg-type]
            num_steps=num_steps,
            learning_rate=learning_rate,
            beta=beta,
            simpo_gamma=simpo_gamma,
            orpo_lambda=orpo_lambda,
            kl_collapse_threshold=kl_collapse_threshold,
        )
        algo_dict = algo_report.to_dict()
        kl_collapsed = list(algo_dict.get("kl_collapsed_algorithms", []))
        hacking_algos = list(algo_dict.get("hacking_algorithms", []))
        return {
            "package": "dpo-rlhf-sim",
            "passed": len(kl_collapsed) == 0,
            "landscape": landscape,
            "best_schedule": sched_report.best_by_kl_penalized_reward,
            "lowest_kl_schedule": sched_report.lowest_kl,
            "best_algorithm": algo_report.best_by_kl_penalized_true_reward,
            "safest_against_hacking": algo_report.safest_against_hacking,
            "hacking_algorithms": hacking_algos,
            "kl_collapsed_algorithms": kl_collapsed,
            "schedule_comparison": sched_report.to_dict(),
            "algorithm_dynamics": algo_dict,
        }

    def _run_ablation_stage(
        self,
        cfg: dict[str, Any],
        raw_runs: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if not isinstance(cfg, dict):
            raise ValueError("Section 'ablation_config' must be a JSON object")
        if not isinstance(raw_runs, list) or not raw_runs:
            raise ValueError("ablation_runs must be a non-empty list")
        for idx, item in enumerate(raw_runs):
            if not isinstance(item, dict):
                raise ValueError(f"ablation_runs[{idx}] must be a JSON object")
        alpha = float(cfg.get("alpha", 0.05))
        bootstrap_samples = int(cfg.get("bootstrap_samples", 400))
        bootstrap_seed = int(cfg.get("bootstrap_seed", 42))
        ledger = al.AblationLedger(
            experiment_id=str(cfg.get("experiment_id", "dataforge_ablation")),
            baseline=str(cfg.get("baseline", raw_runs[0]["variant"])),
            metric_name=str(cfg.get("metric_name", "score")),
            higher_is_better=bool(cfg.get("higher_is_better", True)),
            alpha=alpha,
            budget_tolerance=float(cfg.get("budget_tolerance", 0.05)),
            min_seeds=int(cfg.get("min_seeds", 3)),
            bootstrap_samples=bootstrap_samples,
            bootstrap_seed=bootstrap_seed,
        )
        runs = [al.RunRecord.from_dict(item) for item in raw_runs]
        ledger.record_many(runs)

        report = ledger.evaluate()
        holm = al.apply_holm_bonferroni(report, alpha=alpha)
        md_table = al.render_markdown_table(report, holm=holm)

        # Compute explicit paired bootstrap tests per non-baseline variant
        baseline_name = ledger.baseline
        by_variant_seed: dict[str, dict[int, float]] = {}
        for r in runs:
            by_variant_seed.setdefault(r.variant, {})[r.seed] = r.metric
        base_map = by_variant_seed.get(baseline_name, {})
        bootstrap_results: dict[str, dict[str, Any]] = {}
        for variant in sorted(v for v in by_variant_seed if v != baseline_name):
            var_map = by_variant_seed[variant]
            shared_seeds = sorted(set(base_map) & set(var_map))
            diffs = [var_map[s] - base_map[s] for s in shared_seeds]
            if diffs:
                bs = al.bootstrap_paired_p_value(
                    diffs,
                    samples=bootstrap_samples,
                    seed=bootstrap_seed,
                    alpha=alpha,
                )
                bootstrap_results[variant] = bs.to_dict()

        report_dict = report.to_dict()
        budget_violations = [
            c.variant for c in report.comparisons if not c.budget_audit.matched
        ]
        seed_violations = [
            c.variant for c in report.comparisons if not c.seed_audit.complete
        ]
        return {
            "package": "ablation-ledger",
            "passed": len(budget_violations) == 0 and len(seed_violations) == 0,
            "experiment_id": report.experiment_id,
            "baseline": report.baseline,
            "promoted_variants": list(holm.promoted_variants),
            "demoted_variants": list(holm.demoted_variants),
            "budget_violations": budget_violations,
            "seed_violations": seed_violations,
            "ablation_report": report_dict,
            "holm_bonferroni": holm.to_dict(),
            "bootstrap_tests": bootstrap_results,
            "markdown_table": md_table,
        }

    def run_workflow(
        self,
        payload: dict[str, Any] | None = None,
        *,
        scenario_id: str | None = None,
    ) -> dict[str, Any]:
        """Run the full 5-package post-training data hygiene & ablation pipeline."""
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object (dict) or None")

        effective_payload = payload or {}
        chosen_scenario_id = scenario_id or effective_payload.get("scenario_id")
        scenario = self.get_scenario(chosen_scenario_id)

        # Merge nested overrides from payload onto scenario
        merged = _deep_merge(scenario, effective_payload)

        # Validate nested config sections and dataset fields before access
        for section_name in (
            "pref_audit_config",
            "synth_filter_config",
            "leakage_config",
            "dpo_sim_config",
            "ablation_config",
        ):
            if not isinstance(merged.get(section_name), dict):
                raise ValueError(f"Section '{section_name}' must be a JSON object")

        if merged.get("benchmark_item_scores") is not None and not isinstance(
            merged.get("benchmark_item_scores"), dict
        ):
            raise ValueError("Section 'benchmark_item_scores' must be a JSON object")

        for list_name in (
            "preference_pairs",
            "synthetic_samples",
            "corpus_docs",
            "benchmark_docs",
            "ablation_runs",
        ):
            if not isinstance(merged.get(list_name), list):
                raise ValueError(f"Section '{list_name}' must be a JSON array")

        # Support convenient top-level flat parameter overrides for UI/API ergonomics
        if "length_bias_threshold" in effective_payload:
            merged["pref_audit_config"]["length_bias_threshold"] = effective_payload["length_bias_threshold"]
        if "jaccard_threshold" in effective_payload:
            merged["synth_filter_config"]["jaccard_threshold"] = effective_payload["jaccard_threshold"]
        if "min_complexity" in effective_payload:
            merged["synth_filter_config"]["min_complexity"] = effective_payload["min_complexity"]
        if "max_allowed_contamination" in effective_payload:
            merged["leakage_config"]["max_allowed_contamination"] = effective_payload["max_allowed_contamination"]
        if "beta" in effective_payload:
            merged["dpo_sim_config"]["beta"] = effective_payload["beta"]
        if "learning_rate" in effective_payload:
            merged["dpo_sim_config"]["learning_rate"] = effective_payload["learning_rate"]
        if "landscape" in effective_payload:
            merged["dpo_sim_config"]["landscape"] = effective_payload["landscape"]
        if "kl_collapse_threshold" in effective_payload:
            merged["dpo_sim_config"]["kl_collapse_threshold"] = effective_payload["kl_collapse_threshold"]
        if "budget_tolerance" in effective_payload:
            merged["ablation_config"]["budget_tolerance"] = effective_payload["budget_tolerance"]
        if "alpha" in effective_payload:
            merged["ablation_config"]["alpha"] = effective_payload["alpha"]

        t0 = time.perf_counter()
        pref_stage = self._run_pref_pair_stage(
            merged["pref_audit_config"], merged["preference_pairs"]
        )
        synth_stage = self._run_synth_filter_stage(
            merged["synth_filter_config"], merged["synthetic_samples"]
        )
        leakage_stage = self._run_leakage_stage(
            merged["leakage_config"],
            merged["corpus_docs"],
            merged["benchmark_docs"],
            merged.get("benchmark_item_scores"),
        )
        dpo_stage = self._run_dpo_sim_stage(merged["dpo_sim_config"])
        ablation_stage = self._run_ablation_stage(
            merged["ablation_config"], merged["ablation_runs"]
        )
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Compute deterministic release gate decision
        block_reasons: list[str] = []
        warn_reasons: list[str] = []

        if not leakage_stage["passed"]:
            block_reasons.append(
                f"Benchmark contamination {leakage_stage['max_contamination_rate']:.2%} "
                f"exceeds threshold {leakage_stage['max_allowed_contamination']:.2%}"
            )
        if pref_stage["transitivity_cycle_count"] > 0:
            block_reasons.append(
                f"Detected {pref_stage['transitivity_cycle_count']} preference transitivity cycle(s)"
            )
        if pref_stage["flip_rate"] > float(merged["pref_audit_config"].get("max_flip_rate", 0.05)):
            block_reasons.append(
                f"Preference label flip rate {pref_stage['flip_rate']:.2%} exceeds cap"
            )
        elif not pref_stage["passed"]:
            warn_reasons.append("Preference pair audit raised hygiene warnings")

        if len(dpo_stage["kl_collapsed_algorithms"]) > 0:
            block_reasons.append(
                "KL collapse detected in algorithms: "
                + ", ".join(dpo_stage["kl_collapsed_algorithms"])
            )
        elif len(dpo_stage["hacking_algorithms"]) > 0:
            warn_reasons.append(
                "Reward hacking observed in algorithms: "
                + ", ".join(dpo_stage["hacking_algorithms"])
            )

        if ablation_stage["budget_violations"] or ablation_stage["seed_violations"]:
            block_reasons.append(
                "Ablation ledger audit violations "
                f"(budget={ablation_stage['budget_violations']}, "
                f"seeds={ablation_stage['seed_violations']})"
            )
        elif not ablation_stage["promoted_variants"]:
            warn_reasons.append("No ablation variant promoted after Holm-Bonferroni correction")

        if synth_stage["keep_rate"] < 0.50:
            warn_reasons.append(
                f"Low synthetic keep rate ({synth_stage['keep_rate']:.2%}) after dedup/complexity filtering"
            )

        if block_reasons:
            decision = "block"
        elif warn_reasons:
            decision = "warn"
        else:
            decision = "pass"

        return {
            "product": self.product_name,
            "status": "ok",
            "decision": decision,
            "scenario_id": scenario["id"],
            "scenario_name": scenario["name"],
            "wrapped_packages": list(self.wrapped_packages),
            "elapsed_ms": elapsed_ms,
            "stages": {
                "pref_pair_auditor": pref_stage,
                "synth_data_filter": synth_stage,
                "leakage_detector": leakage_stage,
                "dpo_rlhf_sim": dpo_stage,
                "ablation_ledger": ablation_stage,
            },
            "summary": {
                "decision": decision,
                "block_reasons": block_reasons,
                "warn_reasons": warn_reasons,
                "pref_longer_chosen_rate": pref_stage["longer_chosen_rate"],
                "pref_transitivity_cycles": pref_stage["transitivity_cycle_count"],
                "pref_debiased_count": pref_stage["debiased_selected_count"],
                "synth_keep_rate": synth_stage["keep_rate"],
                "synth_diversity_index": synth_stage["diversity_index"],
                "leakage_max_contamination_rate": leakage_stage["max_contamination_rate"],
                "dpo_best_schedule": dpo_stage["best_schedule"],
                "dpo_best_algorithm": dpo_stage["best_algorithm"],
                "dpo_kl_collapsed_count": len(dpo_stage["kl_collapsed_algorithms"]),
                "ablation_promoted_variants": ablation_stage["promoted_variants"],
                "ablation_budget_violations": ablation_stage["budget_violations"],
            },
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Execute the default or named scenario."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Run deterministic benchmarks across all 5 wrapped packages."""
        t0 = time.perf_counter()
        results = {
            "pref-pair-auditor": ppa.run_benchmark(num_pairs=200, seed=42),
            "dpo-rlhf-sim": dpo.run_benchmark(num_pairs=24, num_steps=16, seed=42),
            "synth-data-filter": sdf.run_benchmark(num_samples=32, budget=12, seed=42),
            "leakage-detector": ld.run_benchmark(corpus_size=60, benchmark_size=20),
            "ablation-ledger": al.run_benchmark(
                num_variants=6, num_seeds=6, bootstrap_samples=150, seed=42
            ),
        }
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "product": self.product_name,
            "status": "ok",
            "elapsed_ms": elapsed_ms,
            "packages_benchmarked": len(self.wrapped_packages),
            "results": results,
        }


# Canonical alias required by PROJECT.md
ProductEngine = DataForgeEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    """Module-level convenience wrapper for DataForgeEngine().run_demo()."""
    return DataForgeEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    """Module-level convenience wrapper for DataForgeEngine().run_benchmark()."""
    return DataForgeEngine().run_benchmark()
