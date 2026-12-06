"""TrustPlane core engine composing all 10 trust, safety, clinical, and audit packages."""

from __future__ import annotations

import copy
import json
import time
from pathlib import Path
from typing import Any

from ._bootstrap import WRAPPED_PACKAGES, ensure_packages_on_path, product_root

ensure_packages_on_path()

import clinical_hitl_gate as chg
import consent_lineage_kit as clk
import incident_runbook_gen as irg
import model_card_auditor as mca
import pii_redaction_gate as pii
import policy_as_tests as pat
import prompt_inject_shield as pis
import regulated_audit_pack as rap
import safety_case_builder as scb
import triage_abstention_lab as tal


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Recursively merge override keys onto a deep copy of base."""
    merged = copy.deepcopy(base)
    for key, value in override.items():
        if (
            key in merged
            and isinstance(merged[key], dict)
            and isinstance(value, dict)
        ):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = copy.deepcopy(value)
    return merged


class TrustPlaneEngine:
    """Policy-as-Code AI Firewall & Regulated Audit Vault orchestrator."""

    product_name: str = "trustplane"
    wrapped_packages: tuple[str, ...] = WRAPPED_PACKAGES

    def __init__(self, scenarios_path: Path | None = None) -> None:
        self._scenarios_path = (
            scenarios_path or product_root() / "data" / "sample_scenarios.json"
        )
        self._scenarios_cache: list[dict[str, Any]] | None = None

    def list_scenarios(self) -> list[dict[str, Any]]:
        """Load and return deterministic sample scenarios."""
        if self._scenarios_cache is None:
            raw = json.loads(self._scenarios_path.read_text(encoding="utf-8"))
            self._scenarios_cache = list(raw.get("scenarios", []))
        return copy.deepcopy(self._scenarios_cache)

    def _get_scenario(self, scenario_id: str | None) -> dict[str, Any]:
        scenarios = self.list_scenarios()
        if not scenarios:
            raise ValueError("No sample scenarios found for trustplane.")
        if scenario_id is None:
            return scenarios[0]
        for item in scenarios:
            if item.get("id") == scenario_id:
                return item
        valid_ids = [s.get("id") for s in scenarios]
        raise ValueError(
            f"Unknown scenario_id '{scenario_id}'. Valid options: {valid_ids}"
        )

    def _run_prompt_inject_shield(self, cfg: dict[str, Any]) -> dict[str, Any]:
        text = str(cfg.get("text", ""))
        source = str(cfg.get("source", "untrusted_input"))
        policy = pis.ScanPolicy(
            block_threshold=float(cfg.get("block_threshold", 60.0)),
            warn_threshold=float(cfg.get("warn_threshold", 25.0)),
        )
        norm = pis.normalize_text(text)
        scan = pis.scan_text(text, source=source, policy=policy)
        ruleset = pis.PolicyRuleset(
            name="trustplane-default",
            base_policy=policy,
            block_domains=("exfil.example.invalid",),
        )
        evaluation = pis.evaluate_with_ruleset(text, source=source, ruleset=ruleset)
        isolated = pis.isolate_untrusted_data(text, source=source, nonce="tp-nonce-01")
        return {
            "package": "prompt-inject-shield",
            "source": source,
            "verdict": evaluation.verdict,
            "risk_score": round(float(evaluation.risk_score), 3),
            "base_verdict": scan.verdict,
            "has_obfuscation": bool(norm.has_obfuscation),
            "finding_count": len(evaluation.findings),
            "categories": list(scan.categories),
            "decoded_layers": len(evaluation.decode_result.layers),
            "escaped_markers": isolated.escaped_markers,
        }

    def _run_pii_redaction_gate(
        self, prompt_text: str, cfg: dict[str, Any]
    ) -> dict[str, Any]:
        mode = str(cfg.get("mode", "pseudonymize"))
        if mode not in ("pseudonymize", "mask"):
            raise ValueError(f"Unsupported pii.mode '{mode}'; use 'pseudonymize' or 'mask'.")
        block_types = tuple(
            pii.PiiType[t.upper()] for t in cfg.get("block_on_types", [])
        )
        deny_rehydrate = tuple(
            pii.PiiType[t.upper()] for t in cfg.get("deny_rehydrate_types", [])
        )
        policy = pii.GatePolicy(
            secret_salt="trustplane-deterministic-salt-v1",
            mode=mode,  # type: ignore[arg-type]
            block_on_types=block_types,
        )
        gate = pii.PiiRedactionGate(policy)
        report, _vault = gate.redact(prompt_text)

        hmac_vault = pii.HmacPseudonymVault(
            secret_key="trustplane-hmac-key-v1",
            key_id="tp-v1",
            token_length=policy.token_length,
        )
        redacted_for_hmac = prompt_text
        for match in report.matches:
            entry = hmac_vault.register(match.pii_type, match.value)
            redacted_for_hmac = redacted_for_hmac.replace(match.value, entry.token, 1)
        rehydration = pii.safe_rehydrate(
            redacted_for_hmac,
            hmac_vault,
            policy=pii.RehydrationPolicy(
                deny_types=deny_rehydrate,
                verify_integrity=True,
            ),
        )
        return {
            "package": "pii-redaction-gate",
            "decision": report.decision.value,
            "match_count": len(report.matches),
            "counts_by_type": dict(report.counts_by_type),
            "blocked_types": list(report.blocked_types),
            "redacted_text": report.redacted_text,
            "rehydration_restored_count": rehydration.restored_count,
            "rehydration_skipped_count": rehydration.skipped_by_policy_count,
            "rehydration_verified_tokens": rehydration.verified_tokens,
        }

    def _run_model_card_auditor(
        self, card: dict[str, Any], reference_date: str
    ) -> dict[str, Any]:
        audit_report = mca.audit_model_card(card, reference_date=reference_date)
        eu_risk = mca.classify_eu_ai_act_risk(card)
        controls = mca.evaluate_regulatory_controls(
            card, audit_report=audit_report, reference_date=reference_date
        )
        alerts = mca.evaluate_staleness_alerts(card, reference_date=reference_date)
        signing_key = "trustplane-attestation-key-v1"
        attestation = mca.build_signed_attestation(
            card,
            signing_key=signing_key,
            reference_date=reference_date,
        )
        verified, verify_msg = mca.verify_signed_attestation(
            attestation, signing_key=signing_key
        )
        return {
            "package": "model-card-auditor",
            "model_id": audit_report.model_id,
            "version": audit_report.version,
            "risk_tier": audit_report.risk_tier,
            "status": audit_report.status,
            "passed": audit_report.passed,
            "compliance_score": audit_report.compliance_score,
            "days_until_expiry": audit_report.days_until_expiry,
            "eu_ai_act_risk": eu_risk,
            "controls_passed": controls.controls_passed,
            "controls_failed": controls.controls_failed,
            "overall_compliant": controls.overall_compliant,
            "staleness_alerts_count": len(alerts),
            "attestation_verified": verified,
            "attestation_message": verify_msg,
        }

    def _run_policy_as_tests(
        self,
        policy_evidence: dict[str, Any],
        release_id: str,
        evaluated_at: str,
    ) -> dict[str, Any]:
        suite = pat.build_demo_suite()
        waivers = pat.build_demo_waivers()
        engine = pat.PolicyEngine(suite)
        report = engine.evaluate(
            policy_evidence,
            release_id=release_id,
            waivers=waivers,
            evaluated_at=evaluated_at,
        )
        waiver_audit = pat.WaiverExpiryTracker(waivers).audit(
            evaluated_at, release_id=release_id
        )
        sarif = pat.export_sarif(report, tool_name="trustplane-policy-as-tests")
        sarif_results = sarif.get("runs", [{}])[0].get("results", [])
        return {
            "package": "policy-as-tests",
            "suite_id": report.suite_id,
            "passed": report.passed,
            "exit_code": report.exit_code,
            "summary": dict(report.summary),
            "waiver_active_count": waiver_audit.active_count,
            "waiver_expired_count": waiver_audit.expired_count,
            "sarif_result_count": len(sarif_results),
        }

    def _run_incident_runbook_gen(
        self,
        cfg: dict[str, Any],
        evaluated_at: str,
    ) -> dict[str, Any]:
        signal_payload = {k: v for k, v in cfg.items() if k != "rollback_commands"}
        signal = irg.incident_from_dict(signal_payload)
        packet = irg.generate_incident_packet(signal)
        rollback_cmds = list(
            cfg.get(
                "rollback_commands",
                ["kubectl rollout status deployment/clinical-triage -n staging"],
            )
        )
        plan_verification = irg.verify_rollback_plan(
            rollback_cmds, environment=signal.environment
        )
        five_whys = irg.generate_five_whys(signal, packet.assessment)
        slas = irg.compute_regulator_countdowns(
            signal, as_of=evaluated_at, assessment=packet.assessment
        )
        return {
            "package": "incident-runbook-gen",
            "incident_id": packet.incident_id,
            "severity": packet.assessment.severity.value,
            "risk_score": round(float(packet.assessment.risk_score), 3),
            "sla_ack_minutes": packet.assessment.sla_ack_minutes,
            "sla_mitigate_minutes": packet.assessment.sla_mitigate_minutes,
            "rollback_strategy": packet.rollback_strategy.value
            if hasattr(packet.rollback_strategy, "value")
            else str(packet.rollback_strategy),
            "rollback_steps_count": len(packet.rollback_steps),
            "rollback_plan_approved": bool(plan_verification.get("all_approved", False)),
            "regulator_sla_count": len(slas),
            "regulator_regimes": [s.regime for s in slas],
            "root_cause": five_whys.root_cause,
        }

    def _run_clinical_hitl_gate(self, cfg: dict[str, Any]) -> dict[str, Any]:
        gate = chg.ClinicalHitlGate()
        risk_tier = chg.RiskTier(str(cfg.get("risk_tier", "high")).lower())
        confidence = float(cfg.get("confidence", 0.9))
        evaluation = gate.evaluate(confidence, risk_tier)

        created_epoch = int(cfg.get("created_epoch", 1780314000))
        review_epoch = int(cfg.get("review_epoch", created_epoch + 240))
        case = gate.submit_case(
            case_id=str(cfg.get("case_id", "CLIN-SYN-0001")),
            patient_ref=str(cfg.get("patient_ref", "PAT-SYN-0001")),
            recommendation=str(cfg.get("recommendation", "Standard clinical review.")),
            confidence=confidence,
            risk_tier=risk_tier,
            created_epoch=created_epoch,
        )
        primary_id = str(cfg.get("primary_clinician_id", "DR-SYN-101"))
        primary_role = str(cfg.get("primary_role", "MD"))
        decision = chg.ReviewDecision(str(cfg.get("decision", "approve")).lower())
        rationale = str(cfg.get("rationale", "Clinician review recorded."))

        case = gate.claim_case(
            case,
            clinician_id=primary_id,
            role=primary_role,
            timestamp_epoch=review_epoch - 30,
        )

        two_person_receipt: chg.TwoPersonSignoffReceipt | None = None
        if risk_tier == chg.RiskTier.CRITICAL and decision == chg.ReviewDecision.APPROVE:
            two_person = chg.TwoPersonEscalationEngine()
            case, two_person_receipt = two_person.record_critical_signoff(
                gate,
                case,
                clinician_id=primary_id,
                role=primary_role,
                decision=decision,
                timestamp_epoch=review_epoch,
                rationale=rationale,
            )
            cosigner_id = str(cfg.get("cosigner_clinician_id", "DR-SYN-102"))
            cosigner_role = str(cfg.get("cosigner_role", "DO"))
            cosign_epoch = int(cfg.get("cosign_epoch", review_epoch + 90))
            if case.state == chg.ReviewState.QUEUED_FOR_REVIEW:
                case = gate.claim_case(
                    case,
                    clinician_id=cosigner_id,
                    role=cosigner_role,
                    timestamp_epoch=cosign_epoch - 15,
                )
            case, two_person_receipt = two_person.record_critical_signoff(
                gate,
                case,
                clinician_id=cosigner_id,
                role=cosigner_role,
                decision=decision,
                timestamp_epoch=cosign_epoch,
                rationale="Secondary attending cosignoff verified.",
            )
            final_epoch = cosign_epoch
        else:
            case = gate.record_signoff(
                case,
                clinician_id=primary_id,
                role=primary_role,
                decision=decision,
                timestamp_epoch=review_epoch,
                rationale=rationale,
            )
            final_epoch = review_epoch

        chain_ok = chg.verify_audit_chain(case)
        sla_alerts = chg.evaluate_sla_alerts([case], now_epoch=final_epoch)
        fhir_record = chg.export_fhir_decision_record(
            case, sla_alerts=sla_alerts, two_person_receipt=two_person_receipt
        )
        return {
            "package": "clinical-hitl-gate",
            "case_id": case.case_id,
            "risk_tier": risk_tier.value,
            "confidence": confidence,
            "meets_confidence_floor": evaluation.meets_confidence_floor,
            "triggers_escalation": evaluation.triggers_escalation,
            "required_signoffs": evaluation.required_signoffs,
            "recorded_signoffs": len(case.signoffs),
            "final_state": case.state.value,
            "audit_chain_valid": chain_ok,
            "sla_alert_count": len(sla_alerts),
            "fhir_resource_type": fhir_record.get("resourceType", "AuditEvent"),
        }

    def _run_consent_lineage_kit(self, cfg: dict[str, Any]) -> dict[str, Any]:
        as_of = str(cfg.get("as_of", "2026-06-01T12:00:00Z"))
        sla_hours = int(cfg.get("sla_hours", 72))
        patient_id = str(cfg.get("patient_id", "PAT-SYN-0001"))
        purpose = str(cfg.get("purpose", "clinical_triage"))
        revoke_patient = bool(cfg.get("revoke_patient", False))

        ledger = clk.ConsentLineageLedger()
        grant_id = f"grant-{patient_id.lower()}"
        ledger.register_grant(
            clk.ConsentGrant(
                grant_id=grant_id,
                patient_id=patient_id,
                purposes=(purpose, "safety_audit"),
                granted_at="2026-01-10T00:00:00Z",
                retention_days=365,
                allow_derived_artifacts=True,
            )
        )
        ledger.register_node(
            clk.LineageNode(
                node_id="ds-clinical-intake-01",
                node_type="raw_record",
                purpose=purpose,
                created_at="2026-02-01T00:00:00Z",
                retention_until="2026-12-31T00:00:00Z",
                patient_ids=(patient_id,),
            )
        )
        ledger.register_node(
            clk.LineageNode(
                node_id="chunk-clinical-intake-01",
                node_type="feature_store",
                purpose=purpose,
                created_at="2026-02-05T00:00:00Z",
                retention_until="2026-12-31T00:00:00Z",
                parent_ids=("ds-clinical-intake-01",),
                patient_ids=(patient_id,),
            )
        )
        ledger.register_node(
            clk.LineageNode(
                node_id="ckpt-triage-v2",
                node_type="model_artifact",
                purpose=purpose,
                created_at="2026-03-01T00:00:00Z",
                retention_until="2026-12-31T00:00:00Z",
                parent_ids=("chunk-clinical-intake-01",),
                patient_ids=(patient_id,),
            )
        )
        if revoke_patient:
            revoked_at = str(cfg.get("revoked_at", "2026-05-30T08:00:00Z"))
            ledger.revoke_grant(grant_id, revoked_at=revoked_at, reason="patient_rtbf_request")

        audit_report = ledger.audit(as_of=as_of, revocation_sla_hours=sla_hours)
        planner = clk.RTBFPropagationPlanner.from_ledger(ledger)
        rtbf_plan = planner.plan_propagation(as_of=as_of, sla_hours=sla_hours)
        return {
            "package": "consent-lineage-kit",
            "compliant": audit_report.compliant,
            "ledger_integrity_ok": audit_report.ledger_integrity_ok,
            "total_grants": audit_report.total_grants,
            "total_nodes": audit_report.total_nodes,
            "violation_count": len(audit_report.violations),
            "revoked_subjects": list(rtbf_plan.revoked_subjects),
            "rtbf_tainted_count": len(rtbf_plan.tainted_artifacts),
            "rtbf_wave_count": len(rtbf_plan.execution_waves),
        }

    def _run_safety_case_builder(self, cfg: dict[str, Any]) -> dict[str, Any]:
        reference_date = str(cfg.get("reference_date", "2026-06-01"))
        inject_orphan = bool(cfg.get("inject_orphan_claim", False))
        residual_prob_name = str(cfg.get("residual_probability", "IMPROBABLE")).upper()
        residual_prob = scb.OccurrenceProbability[residual_prob_name]

        case = scb.build_demo_safety_case()
        if inject_orphan:
            case.add_node(
                scb.GSNNode(
                    node_id="G_ORPHAN_DRIFT",
                    node_type=scb.NodeType.GOAL,
                    statement="Subgroup drift bounds are continuously verified across ICU cohorts.",
                    undeveloped=False,
                )
            )
            root_id = next(iter(case.nodes))
            case.add_link(
                scb.GSNLink(
                    source_id=root_id,
                    target_id="G_ORPHAN_DRIFT",
                    link_type=scb.LinkType.SUPPORTED_BY,
                )
            )

        validation = scb.validate_safety_case(case, reference_date=reference_date)
        probabilities = {
            hid: (scb.OccurrenceProbability.OCCASIONAL, residual_prob)
            for hid in case.hazards
        }
        risk_matrix = scb.ISO14971RiskMatrix().evaluate_case(
            case, probabilities=probabilities, reference_date=reference_date
        )
        orphans = scb.detect_orphan_claims(case, reference_date=reference_date)
        mermaid = scb.export_mermaid_gsn(case)
        return {
            "package": "safety-case-builder",
            "case_id": validation.case_id,
            "valid": validation.valid,
            "node_count": validation.node_count,
            "hazard_count": validation.hazard_count,
            "ungrounded_goal_count": len(validation.ungrounded_goals),
            "orphan_claim_count": orphans.orphan_claim_count,
            "evidence_coverage_ratio": round(float(orphans.evidence_coverage_ratio), 4),
            "risk_matrix_overall_acceptable": risk_matrix.overall_acceptable,
            "unacceptable_hazards": list(risk_matrix.unacceptable_hazard_ids),
            "alarp_hazards": list(risk_matrix.alarp_hazard_ids),
            "mermaid_lines": len(mermaid.splitlines()),
        }

    def _run_triage_abstention_lab(self, cfg: dict[str, Any]) -> dict[str, Any]:
        seed = int(cfg.get("seed", 42))
        n_cases = int(cfg.get("n_cases", 160))
        max_fn = float(cfg.get("max_missed_positive_rate", 0.05))
        min_cov = float(cfg.get("min_coverage", 0.5))
        cost_cfg = tal.AbstentionCostConfig(
            fn_cost=float(cfg.get("fn_cost", 10.0)),
            fp_cost=float(cfg.get("fp_cost", 1.5)),
            abstention_cost=float(cfg.get("abstention_cost", 1.0)),
        )
        cases = tal.generate_demo_dataset(seed=seed, n_cases=n_cases)
        opt = tal.optimize_thresholds(
            cases,
            max_missed_positive_rate=max_fn,
            min_coverage=min_cov,
            cost_config=cost_cfg,
        )
        rc_curve = tal.generate_risk_coverage_curve(cases)
        temp_res = tal.fit_temperature_scaling(cases)
        best = opt.best_policy or opt.baseline_no_abstention
        groups = [
            "cohort_a" if idx % 2 == 0 else "cohort_b"
            for idx in range(len(cases))
        ]
        fairness = tal.check_subgroup_fairness(
            cases,
            groups,
            low_threshold=best.low_threshold,
            high_threshold=best.high_threshold,
            cost_config=cost_cfg,
        )
        return {
            "package": "triage-abstention-lab",
            "n_cases": n_cases,
            "feasible": opt.feasible,
            "aurc": round(float(rc_curve.aurc), 4),
            "best_low_threshold": round(float(best.low_threshold), 4),
            "best_high_threshold": round(float(best.high_threshold), 4),
            "best_coverage": round(float(best.coverage), 4),
            "best_missed_positive_rate": round(float(best.missed_positive_rate), 4),
            "ece_before": round(float(temp_res.before.ece), 4),
            "ece_after": round(float(temp_res.after.ece), 4),
            "temperature": round(float(temp_res.temperature), 4),
            "fairness_fn_disparity": round(float(fairness.fn_rate_disparity), 4),
            "fairness_coverage_disparity": round(float(fairness.coverage_disparity), 4),
        }

    def _run_regulated_audit_pack(
        self,
        cfg: dict[str, Any],
        *,
        evaluated_at: str,
        model_stage: dict[str, Any],
        clinical_stage: dict[str, Any],
        incident_stage: dict[str, Any],
        preliminary_decision: str,
    ) -> dict[str, Any]:
        ledger = rap.AuditLedger(strict_lineage=True)
        model_id = str(model_stage.get("model_id", "clinical-triage-assistant"))
        model_version = str(model_stage.get("version", "2.1.0"))
        risk_tier = str(model_stage.get("risk_tier", "high"))
        if risk_tier not in rap.RISK_TIERS:
            risk_tier = "high"

        ledger.register_model(
            timestamp="2026-06-01T11:50:00Z",
            actor_id="trustplane-registry",
            model_id=model_id,
            version=model_version,
            artifact_digest=rap.compute_sha256(f"{model_id}:{model_version}"),
            risk_tier=risk_tier,
            approved_by="risk-officer@example.invalid",
            notes="Registered via TrustPlane pipeline.",
        )
        decision_id = f"dec-{clinical_stage.get('case_id', 'syn-01')}"
        ledger.record_decision(
            timestamp="2026-06-01T11:55:00Z",
            actor_id="trustplane-firewall",
            decision_id=decision_id,
            model_id=model_id,
            model_version=model_version,
            subject_id=str(clinical_stage.get("case_id", "CLIN-SYN-0001")),
            outcome=preliminary_decision,
            confidence=float(clinical_stage.get("confidence", 0.9)),
            input_digest=rap.compute_sha256(f"{decision_id}:{preliminary_decision}"),
            policy_version="trustplane-policy-v1",
            rationale=f"Firewall decision={preliminary_decision}, hitl={clinical_stage.get('final_state')}",
        )
        if preliminary_decision in ("block", "warn"):
            sev_map = {
                "SEV1": "critical",
                "SEV2": "high",
                "SEV3": "medium",
                "SEV4": "low",
            }
            raw_sev = str(incident_stage.get("severity", "SEV2")).upper()
            audit_severity = sev_map.get(raw_sev, "high")
            ledger.record_incident(
                timestamp="2026-06-01T11:57:00Z",
                actor_id="trustplane-incident-router",
                incident_id=str(incident_stage.get("incident_id", "INC-SYN-0001")),
                severity=audit_severity,
                summary=f"Automated incident record for {preliminary_decision} verdict.",
                related_decision_ids=(decision_id,),
            )
        ledger.record_attestation(
            timestamp="2026-06-01T11:59:00Z",
            actor_id=str(cfg.get("signer_id", "QA-SYN-01")),
            attestation_id=f"att-{cfg.get('pack_id', 'PACK-SYN-001')}",
            policy_version="trustplane-policy-v1",
            scope=f"model:{model_id}:{model_version}",
            statement="All 10 TrustPlane controls executed and recorded deterministically.",
        )

        pack = ledger.seal_pack(
            pack_id=str(cfg.get("pack_id", "PACK-SYN-001")),
            jurisdiction=str(cfg.get("jurisdiction", "US-EU")),
            regulation=str(cfg.get("regulation", "21 CFR Part 11 / EU AI Act")),
            sealed_at=evaluated_at,
        )
        verification = rap.verify_pack(pack)
        leaf_hashes = [entry.entry_hash for entry in pack.entries]
        merkle_proof = rap.build_merkle_proof(leaf_hashes, 0)
        merkle_proof_valid = rap.verify_merkle_proof(merkle_proof)

        signing_key = "trustplane-cfr11-key-v1"
        signature = rap.ElectronicSignature.create(
            signer_id=str(cfg.get("signer_id", "QA-SYN-01")),
            signer_name=str(cfg.get("signer_name", "Priya Nair")),
            role=str(cfg.get("signer_role", "Quality Assurance Lead")),
            signed_at=evaluated_at,
            meaning="approval",
            record_digest=pack.pack_digest,
            signing_key=signing_key,
        )
        bundle = rap.CFRPart11Exporter.export_bundle(
            pack,
            exported_at=evaluated_at,
            signatures=[signature],
            signing_key=signing_key,
        )
        cfr11_audit = rap.ChainAuditor().audit_cfr11_bundle(
            bundle, signing_key=signing_key
        )
        return {
            "package": "regulated-audit-pack",
            "pack_id": pack.pack_id,
            "entries_checked": verification.entries_checked,
            "pack_valid": verification.valid,
            "head_hash": pack.head_hash,
            "merkle_root": pack.merkle_root,
            "merkle_proof_valid": merkle_proof_valid,
            "cfr11_valid": cfr11_audit.valid,
            "cfr11_archive_sha256": bundle.archive_sha256,
        }

    def run_workflow(
        self,
        payload: dict[str, Any] | None = None,
        *,
        scenario_id: str | None = None,
    ) -> dict[str, Any]:
        """Execute all 10 wrapped packages end-to-end and return structured JSON output."""
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("payload must be a JSON object (dict) or None.")

        override = dict(payload) if payload else {}
        selected_id = scenario_id or override.pop("scenario_id", None)
        scenario = self._get_scenario(selected_id)
        merged = _deep_merge(scenario["payload"], override)

        for section_name in (
            "prompt",
            "pii",
            "model_card",
            "policy_evidence",
            "incident",
            "clinical_hitl",
            "consent",
            "safety_case",
            "triage_abstention",
            "audit_pack",
        ):
            section_val = merged.get(section_name, {})
            if not isinstance(section_val, dict):
                raise ValueError(f"Section '{section_name}' must be a JSON object")
        if "policy" in merged and not isinstance(merged["policy"], dict):
            raise ValueError("Section 'policy' must be a JSON object")

        release_id = str(merged.get("release_id", "rel-trustplane-001"))
        evaluated_at = str(merged.get("evaluated_at", "2026-06-01T12:00:00Z"))
        reference_date = str(merged.get("reference_date", "2026-06-01"))
        prompt_cfg = merged.get("prompt", {})
        prompt_text = str(prompt_cfg.get("text", ""))

        stage_prompt = self._run_prompt_inject_shield(prompt_cfg)
        stage_pii = self._run_pii_redaction_gate(prompt_text, merged.get("pii", {}))
        stage_model = self._run_model_card_auditor(
            merged.get("model_card", {}), reference_date
        )
        stage_policy = self._run_policy_as_tests(
            merged.get("policy_evidence", {}), release_id, evaluated_at
        )
        stage_incident = self._run_incident_runbook_gen(
            merged.get("incident", {}), evaluated_at
        )
        stage_clinical = self._run_clinical_hitl_gate(merged.get("clinical_hitl", {}))
        stage_consent = self._run_consent_lineage_kit(merged.get("consent", {}))
        stage_safety = self._run_safety_case_builder(merged.get("safety_case", {}))
        stage_triage = self._run_triage_abstention_lab(
            merged.get("triage_abstention", {})
        )

        block_reasons: list[str] = []
        warn_reasons: list[str] = []

        prompt_verdict = str(stage_prompt["verdict"]).lower()
        if prompt_verdict in ("block", "blocked"):
            block_reasons.append("prompt_injection_blocked")
        elif prompt_verdict in ("warn", "warning"):
            warn_reasons.append("prompt_injection_warning")

        if str(stage_pii["decision"]).lower() in ("block", "blocked"):
            block_reasons.append("pii_gate_blocked")
        elif stage_pii["match_count"] > 0:
            warn_reasons.append("pii_redacted")

        if not stage_model["passed"]:
            block_reasons.append("model_card_audit_failed")
        elif stage_model["staleness_alerts_count"] > 0:
            warn_reasons.append("model_card_staleness_alert")

        if not stage_policy["passed"]:
            block_reasons.append("policy_as_tests_failed")

        if str(stage_clinical["final_state"]).lower() == "rejected":
            block_reasons.append("clinical_hitl_rejected")
        elif stage_clinical["triggers_escalation"]:
            warn_reasons.append("clinical_hitl_escalation_triggered")

        if not stage_consent["compliant"] or stage_consent["rtbf_tainted_count"] > 0:
            warn_reasons.append("consent_rtbf_propagation_required")

        if not stage_safety["valid"] or stage_safety["orphan_claim_count"] > 0:
            warn_reasons.append("safety_case_orphan_claims")
        if not stage_safety["risk_matrix_overall_acceptable"]:
            block_reasons.append("iso14971_unacceptable_hazard")

        if not stage_triage["feasible"]:
            warn_reasons.append("triage_abstention_infeasible")

        if block_reasons:
            decision = "block"
        elif warn_reasons:
            decision = "warn"
        else:
            decision = "pass"

        stage_audit = self._run_regulated_audit_pack(
            merged.get("audit_pack", {}),
            evaluated_at=evaluated_at,
            model_stage=stage_model,
            clinical_stage=stage_clinical,
            incident_stage=stage_incident,
            preliminary_decision=decision,
        )
        if not stage_audit["pack_valid"] or not stage_audit["cfr11_valid"]:
            block_reasons.append("audit_pack_verification_failed")
            decision = "block"

        stages = {
            "prompt_inject_shield": stage_prompt,
            "pii_redaction_gate": stage_pii,
            "model_card_auditor": stage_model,
            "policy_as_tests": stage_policy,
            "incident_runbook_gen": stage_incident,
            "clinical_hitl_gate": stage_clinical,
            "consent_lineage_kit": stage_consent,
            "safety_case_builder": stage_safety,
            "triage_abstention_lab": stage_triage,
            "regulated_audit_pack": stage_audit,
        }

        summary = {
            "decision": decision,
            "packages_executed": len(self.wrapped_packages),
            "block_reasons": block_reasons,
            "warn_reasons": warn_reasons,
            "prompt_risk_score": stage_prompt["risk_score"],
            "pii_matches": stage_pii["match_count"],
            "model_compliance_score": stage_model["compliance_score"],
            "policy_passed": stage_policy["passed"],
            "incident_severity": stage_incident["severity"],
            "clinical_state": stage_clinical["final_state"],
            "consent_compliant": stage_consent["compliant"],
            "safety_orphan_claims": stage_safety["orphan_claim_count"],
            "triage_aurc": stage_triage["aurc"],
            "audit_cfr11_valid": stage_audit["cfr11_valid"],
        }

        return {
            "product": self.product_name,
            "status": "ok",
            "scenario_id": scenario["id"],
            "scenario_title": scenario["title"],
            "decision": decision,
            "wrapped_packages": list(self.wrapped_packages),
            "stages": stages,
            "summary": summary,
        }

    def run_demo(self, scenario_id: str | None = None) -> dict[str, Any]:
        """Run the default or specified scenario end-to-end."""
        return self.run_workflow(scenario_id=scenario_id)

    def run_benchmark(self) -> dict[str, Any]:
        """Run deterministic benchmarks across all 10 wrapped packages."""
        started = time.perf_counter()
        results: dict[str, Any] = {
            "prompt-inject-shield": pis.run_benchmark(iterations=20),
            "pii-redaction-gate": pii.run_benchmark(iterations=15, seed=42),
            "model-card-auditor": mca.run_benchmark(card_count=15),
            "policy-as-tests": pat.run_benchmark(num_rules=15, num_payloads=5, num_waivers=5),
            "incident-runbook-gen": irg.run_benchmark(iterations=15),
            "clinical-hitl-gate": chg.run_benchmark(case_count=20),
            "consent-lineage-kit": clk.run_rtbf_benchmark(
                num_datasets=15, chunks_per_dataset=2, num_checkpoints=10, num_subjects=30, revoked_count=5
            ),
            "safety-case-builder": scb.run_benchmark(num_hazards=20),
            "regulated-audit-pack": rap.run_benchmark(num_entries=16),
            "triage-abstention-lab": tal.run_benchmark(n_cases=120, seed=42),
        }
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        return {
            "product": self.product_name,
            "status": "ok",
            "elapsed_ms": elapsed_ms,
            "packages_benchmarked": len(results),
            "wrapped_packages": list(self.wrapped_packages),
            "results": results,
        }


ProductEngine = TrustPlaneEngine


def run_demo(scenario_id: str | None = None) -> dict[str, Any]:
    """Convenience entrypoint running the default or named TrustPlane scenario."""
    return TrustPlaneEngine().run_demo(scenario_id=scenario_id)


def run_benchmark() -> dict[str, Any]:
    """Convenience entrypoint running TrustPlane's 10-package benchmark suite."""
    return TrustPlaneEngine().run_benchmark()
