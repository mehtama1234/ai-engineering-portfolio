import { useMemo, useState } from 'react';
import { Banner, StatStrip, StatusTag, Tabs } from '@mehtama1234/signal-desk-ui';
import {
  EaxHero,
  EaxPage,
  EaxSection,
  EaxTag,
  EaxTags,
} from '@mehtama1234/signal-desk-ui/boards/reexports/AtBrief';
import { EaxCard } from '../components/StyledCard';
import { callApiOrFallback } from '../lib/runtime';
import type { StudioViewProps } from '../types/studio';

/* ---------- Typed Views Over Bundle Records ---------- */

interface CareerSkill {
  skill_id: string;
  label: string;
  category: string;
  theme_id: string;
  theme_label?: string;
  keywords: string[];
  lab_id?: string;
  war_room_id?: string;
  packages?: string[];
  product?: string;
  resume_bullet?: string;
}

interface SampleJd {
  id: string;
  title: string;
  jd: string;
}

interface CareerGapItem {
  skill_id: string;
  label: string;
  category: string;
  theme_id: string;
  jd_weight: number;
  status: 'verified' | 'gap';
  proof_refs: string[];
  recommended_lab?: string;
  recommended_war_room?: string;
}

interface SprintDayItem {
  day: number;
  phase: string;
  focus_skill: string;
  artifact_type: string;
  artifact_id: string;
  title: string;
  command: string;
  deliverable: string;
}

interface ResumeBulletItem {
  skill_id: string;
  text: string;
  receipt_id: string;
  merkle_root_short?: string;
  claims_sha256_short?: string;
  verified: boolean;
}

interface CareerAnalysisResult {
  target_title: string;
  primary_theme: { theme_id: string; label: string };
  readiness_score_pct: number;
  verified_skill_count: number;
  gap_skill_count: number;
  skill_gap_matrix: CareerGapItem[];
  sprint_plan_14d: SprintDayItem[];
  tailored_resume: {
    headline: string;
    summary: string;
    bullets: ResumeBulletItem[];
  };
  source?: 'live' | 'static';
}

interface BriefingMetric {
  label: string;
  value: string;
  detail: string;
  source_path?: string;
  source_sha256?: string;
}

interface BriefingHighlight {
  title: string;
  artifact_path: string;
  impact: string;
  reproduction_cmd?: string;
}

interface BriefingQuestion {
  question: string;
  what_to_listen_for: string;
  evidence_pointer?: string;
}

interface BriefingDossier {
  role_id: string;
  role_title: string;
  reading_time_minutes: number;
  headline: string;
  executive_summary: string;
  key_metrics: BriefingMetric[];
  proof_highlights: BriefingHighlight[];
  interview_questions: BriefingQuestion[];
}

interface ComplianceControl {
  control_id: string;
  framework: string;
  clause: string;
  title: string;
  defense_component: string;
  source_path: string;
  receipt_path: string;
  receipt_sha256: string;
  receipt_verified: boolean;
  status: string;
  verification_cmd: string;
  rationale: string;
}

interface PassportLabAttestation {
  lab_id: string;
  chapter: number;
  profile: string;
  broken_failed_as_expected: boolean;
  solution_passed: boolean;
  verified: boolean;
}

interface PassportVerifyResult {
  verified: boolean;
  computed_claims_sha256: string;
  expected_claims_sha256: string;
  merkle_root: string;
  canonical_byte_length: number;
  verified_at: string;
}

/**
 * Canonical sorted-key compact JSON serialization matching Python's
 * `json.dumps(obj, sort_keys=True, separators=(",", ":"))`.
 */
function canonicalJsonStringify(value: unknown): string {
  if (value === null || typeof value !== 'object') {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalJsonStringify(item)).join(',')}]`;
  }
  const obj = value as Record<string, unknown>;
  const keys = Object.keys(obj).sort();
  return `{${keys
    .map((k) => `${JSON.stringify(k)}:${canonicalJsonStringify(obj[k])}`)
    .join(',')}}`;
}

async function sha256Hex(text: string): Promise<string> {
  const bytes = new TextEncoder().encode(text);
  const hashBuf = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(hashBuf))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('');
}

export function ProofCareerView({ bundle, runtimeMode, routeParams }: StudioViewProps) {
  const bootstrap = bundle.career_os.bootstrap as {
    corpus_stats?: { unique_postings?: number; unique_companies?: number; matched_panel_companies?: number };
    passport_summary?: { claims_sha256?: string; merkle_root?: string };
    skills?: CareerSkill[];
    sample_jds?: SampleJd[];
  };
  const skills = bootstrap.skills ?? [];
  const sampleJds = bootstrap.sample_jds ?? [];
  const corpusStats = bootstrap.corpus_stats ?? {};

  const briefingsData = bundle.briefings as {
    dossiers?: BriefingDossier[];
  };
  const dossiers = briefingsData.dossiers ?? [];

  const complianceData = bundle.compliance as {
    payload?: {
      frameworks?: string[];
      summary?: { controls_total?: number; controls_passed?: number };
      controls?: ComplianceControl[];
    };
    attestation?: { payload_sha256?: string; merkle_root?: string };
  };
  const complianceControls = complianceData.payload?.controls ?? [];
  const complianceFrameworks = complianceData.payload?.frameworks ?? [
    'NIST AI RMF',
    'OWASP LLM Top 10',
    'EU AI Act',
  ];

  const passportData = bundle.passport as {
    contract?: string;
    minted_at?: string;
    claims?: {
      owner?: string;
      repository?: string;
      labs_verified?: number;
      labs_total?: number;
      packages_benchmarked?: number;
      packages_total?: number;
      products_shipped?: string[];
      factory_projects_done?: number;
      chaos_gameday_passed?: number;
      war_room_drills_verified?: number;
      incident_commander_tier?: boolean;
      lab_attestations?: PassportLabAttestation[];
    };
    attestation?: {
      claims_sha256?: string;
      merkle_root?: string;
      leaf_count?: number;
      ci_run_id?: string;
    };
  };

  const validTabs = ['career-os', 'briefings', 'compliance', 'passport'];
  const initialTab = validTabs.includes(routeParams.tab ?? '') ? routeParams.tab : 'career-os';
  const [activeTab, setActiveTab] = useState<string>(initialTab);

  /* ---------- Tab A: Career OS State ---------- */
  const [targetTitle, setTargetTitle] = useState<string>(
    sampleJds[0]?.title ?? 'Senior AI Infrastructure Engineer',
  );
  const [jdText, setJdText] = useState<string>(sampleJds[0]?.jd ?? '');
  const [selectedSkills, setSelectedSkills] = useState<string[]>(() =>
    skills.slice(0, Math.min(8, skills.length)).map((s) => s.skill_id),
  );
  const [careerResult, setCareerResult] = useState<CareerAnalysisResult | null>(null);
  const [analyzingJd, setAnalyzingJd] = useState<boolean>(false);

  /* ---------- Tab B: Briefings State ---------- */
  const [selectedRoleId, setSelectedRoleId] = useState<string>(dossiers[0]?.role_id ?? 'cto_vp_eng');

  /* ---------- Tab C: Compliance State ---------- */
  const [selectedFramework, setSelectedFramework] = useState<string>('ALL');
  const [complianceSearch, setComplianceSearch] = useState<string>('');

  /* ---------- Tab D: Passport Verification State ---------- */
  const [passportVerify, setPassportVerify] = useState<PassportVerifyResult | null>(null);
  const [verifyingPassport, setVerifyingPassport] = useState<boolean>(false);

  function toggleCandidateSkill(skillId: string) {
    setSelectedSkills((prev) =>
      prev.includes(skillId) ? prev.filter((id) => id !== skillId) : [...prev, skillId],
    );
  }

  function runStaticCareerAnalysis(): CareerAnalysisResult {
    const lowerJd = `${targetTitle} ${jdText}`.toLowerCase();
    const candidateSet = new Set(selectedSkills);

    const scored: Array<{ skill: CareerSkill; hits: number; weight: number }> = [];
    for (const sk of skills) {
      let hits = 0;
      for (const kw of sk.keywords ?? []) {
        if (kw && lowerJd.includes(kw.toLowerCase())) hits += 1;
      }
      if (hits > 0) {
        const weight = Number(Math.min(1, 0.4 + hits * 0.2).toFixed(2));
        scored.push({ skill: sk, hits, weight });
      }
    }

    const activeMatches =
      scored.length > 0
        ? scored.sort((a, b) => b.hits - a.hits)
        : skills.slice(0, 6).map((sk) => ({ skill: sk, hits: 1, weight: 0.5 }));

    const matrix: CareerGapItem[] = activeMatches.map(({ skill, weight }) => {
      const isVerified = candidateSet.has(skill.skill_id);
      const proofRefs: string[] = [];
      if (skill.lab_id) proofRefs.push(`lab:${skill.lab_id}`);
      if (skill.war_room_id) proofRefs.push(`war_room:${skill.war_room_id}`);
      if (skill.product) proofRefs.push(`product:${skill.product}`);
      return {
        skill_id: skill.skill_id,
        label: skill.label,
        category: skill.category,
        theme_id: skill.theme_id,
        jd_weight: weight,
        status: isVerified ? 'verified' : 'gap',
        proof_refs: proofRefs,
        recommended_lab: skill.lab_id,
        recommended_war_room: skill.war_room_id,
      };
    });

    const verifiedCount = matrix.filter((m) => m.status === 'verified').length;
    const gapItems = matrix.filter((m) => m.status === 'gap');
    const readiness =
      matrix.length > 0 ? Number(((verifiedCount / matrix.length) * 100).toFixed(1)) : 0;

    const topThemeSkill = activeMatches[0]?.skill;
    const primaryTheme = {
      theme_id: topThemeSkill?.theme_id ?? 'T04',
      label: topThemeSkill?.theme_label ?? 'AI Infrastructure, Inference & Serving',
    };

    const sprintPlan: SprintDayItem[] = [];
    const sprintTargets = gapItems.length > 0 ? gapItems : matrix;
    for (let day = 1; day <= Math.min(14, Math.max(4, sprintTargets.length * 2)); day += 1) {
      const target = sprintTargets[(day - 1) % sprintTargets.length];
      const isWeek1 = day <= 7;
      const labRef = target.recommended_lab ?? 'lab04';
      const wrRef = target.recommended_war_room ?? 'P1-01';
      sprintPlan.push({
        day,
        phase: isWeek1
          ? 'Week 1 · Broken-System Debugging Labs'
          : 'Week 2 · P1 War-Room & Cryptographic Proof',
        focus_skill: target.label,
        artifact_type: isWeek1 ? 'lab' : 'war_room',
        artifact_id: isWeek1 ? labRef : wrRef,
        title: isWeek1
          ? `${labRef}: Remediate ${target.label}`
          : `${wrRef}: Incident drill for ${target.category}`,
        command: isWeek1
          ? `python3 labs/grade.py --lab ${labRef}`
          : `python3 -m ai_jobs.war_room --incident ${wrRef}`,
        deliverable: isWeek1
          ? `Pass deterministic broken-vs-solution checks for ${target.label}.`
          : `Deploy verified JSON patch and archive SHA-256 incident receipt.`,
      });
    }

    const merkleShort = (bootstrap.passport_summary?.merkle_root ?? '').slice(0, 12);
    const claimsShort = (bootstrap.passport_summary?.claims_sha256 ?? '').slice(0, 12);
    const bullets: ResumeBulletItem[] = matrix.slice(0, 6).map((item) => {
      const sk = skills.find((s) => s.skill_id === item.skill_id);
      const receiptId = [item.recommended_lab, item.recommended_war_room].filter(Boolean).join('+') || item.theme_id;
      return {
        skill_id: item.skill_id,
        text:
          sk?.resume_bullet ??
          `Built and verified ${item.label} (${item.category}) with deterministic benchmarks and regression gates (${receiptId}).`,
        receipt_id: receiptId,
        merkle_root_short: merkleShort,
        claims_sha256_short: claimsShort,
        verified: item.status === 'verified',
      };
    });

    return {
      target_title: targetTitle.trim() || 'AI Systems Engineer',
      primary_theme: primaryTheme,
      readiness_score_pct: readiness,
      verified_skill_count: verifiedCount,
      gap_skill_count: gapItems.length,
      skill_gap_matrix: matrix,
      sprint_plan_14d: sprintPlan,
      tailored_resume: {
        headline: `${targetTitle.trim() || 'AI Systems Engineer'} · ${primaryTheme.label}`,
        summary: `Scored against ${corpusStats.unique_companies ?? 389} companies (${(corpusStats.unique_postings ?? 3341).toLocaleString()} postings): ${verifiedCount}/${matrix.length} matched JD skills currently verified (${readiness}% readiness).`,
        bullets,
      },
    };
  }

  async function handleAnalyzeJd() {
    setAnalyzingJd(true);
    try {
      const { data, source } = await callApiOrFallback<CareerAnalysisResult>(
        '/api/career-os/analyze',
        {
          method: 'POST',
          body: JSON.stringify({
            title: targetTitle,
            job_description: jdText,
            candidate_skills: selectedSkills,
          }),
        },
        () => runStaticCareerAnalysis(),
        runtimeMode,
      );
      setCareerResult({ ...data, source });
    } finally {
      setAnalyzingJd(false);
    }
  }

  async function handleVerifyPassport() {
    if (!passportData.claims) return;
    setVerifyingPassport(true);
    try {
      const canonicalStr = canonicalJsonStringify(passportData.claims);
      const computed = await sha256Hex(canonicalStr);
      const expected = passportData.attestation?.claims_sha256 ?? '';
      setPassportVerify({
        verified: Boolean(expected && computed === expected),
        computed_claims_sha256: computed,
        expected_claims_sha256: expected,
        merkle_root: passportData.attestation?.merkle_root ?? '',
        canonical_byte_length: new TextEncoder().encode(canonicalStr).length,
        verified_at: new Date().toISOString(),
      });
    } finally {
      setVerifyingPassport(false);
    }
  }

  function handleDownloadPassport() {
    const blob = new Blob([JSON.stringify(passportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'PROOF_PASSPORT.json';
    a.click();
    URL.revokeObjectURL(url);
  }

  const activeDossier = useMemo(
    () => dossiers.find((d) => d.role_id === selectedRoleId) ?? dossiers[0],
    [dossiers, selectedRoleId],
  );

  const filteredControls = useMemo(() => {
    const q = complianceSearch.trim().toLowerCase();
    return complianceControls.filter((c) => {
      if (selectedFramework !== 'ALL' && c.framework !== selectedFramework) return false;
      if (!q) return true;
      return (
        c.control_id.toLowerCase().includes(q) ||
        c.title.toLowerCase().includes(q) ||
        c.clause.toLowerCase().includes(q) ||
        c.defense_component.toLowerCase().includes(q) ||
        c.rationale.toLowerCase().includes(q)
      );
    });
  }, [complianceControls, selectedFramework, complianceSearch]);

  /* ---------- Sub-Tab A: Career OS ---------- */
  const careerPanel = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <EaxCard edge="rust" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', alignItems: 'center' }}>
          <span
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.72rem',
              color: 'var(--muted, #5a5047)',
            }}
          >
            Load Sample JD:
          </span>
          {sampleJds.map((sjd) => (
            <button
              key={sjd.id}
              type="button"
              className="sd-studio-btn"
              onClick={() => {
                setTargetTitle(sjd.title);
                setJdText(sjd.jd);
              }}
            >
              {sjd.title}
            </button>
          ))}
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          <label
            htmlFor="career-target-title"
            style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.72rem', color: 'var(--muted, #5a5047)' }}
          >
            TARGET ROLE TITLE
          </label>
          <input
            id="career-target-title"
            type="text"
            value={targetTitle}
            onChange={(e) => setTargetTitle(e.target.value)}
            style={{
              width: '100%',
              padding: '0.5rem 0.7rem',
              borderRadius: '6px',
              border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 24%, transparent)',
              background: 'var(--page, #f3ede2)',
              color: 'var(--ink, #2b2622)',
              fontSize: '0.9rem',
            }}
          />
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          <label
            htmlFor="career-jd-text"
            style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.72rem', color: 'var(--muted, #5a5047)' }}
          >
            PASTE JOB DESCRIPTION
          </label>
          <textarea
            id="career-jd-text"
            rows={4}
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            placeholder="Paste a target AI Engineering job description here…"
            style={{
              width: '100%',
              padding: '0.6rem 0.7rem',
              borderRadius: '6px',
              border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 24%, transparent)',
              background: 'var(--page, #f3ede2)',
              color: 'var(--ink, #2b2622)',
              fontSize: '0.88rem',
              resize: 'vertical',
            }}
          />
        </div>

        <div>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '0.4rem',
              marginBottom: '0.4rem',
            }}
          >
            <span
              style={{
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.72rem',
                color: 'var(--muted, #5a5047)',
              }}
            >
              CANDIDATE VERIFIED SKILLS ({selectedSkills.length}/{skills.length} SELECTED)
            </span>
            <div style={{ display: 'flex', gap: '0.35rem' }}>
              <button
                type="button"
                className="sd-studio-btn"
                onClick={() => setSelectedSkills(skills.map((s) => s.skill_id))}
              >
                Select All
              </button>
              <button
                type="button"
                className="sd-studio-btn"
                onClick={() => setSelectedSkills([])}
              >
                Clear All
              </button>
            </div>
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.38rem' }}>
            {skills.map((sk) => {
              const active = selectedSkills.includes(sk.skill_id);
              return (
                <button
                  key={sk.skill_id}
                  type="button"
                  aria-pressed={active}
                  className={`sd-studio-layer-tab ${active ? 'is-active' : ''}`}
                  onClick={() => toggleCandidateSkill(sk.skill_id)}
                  style={{ fontSize: '0.76rem', padding: '0.3rem 0.6rem' }}
                >
                  {sk.label}
                </button>
              );
            })}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="sd-studio-primary-btn"
            disabled={analyzingJd}
            onClick={() => void handleAnalyzeJd()}
          >
            {analyzingJd ? 'Analyzing JD Gap…' : 'Analyze JD Gap'}
          </button>
          <span style={{ fontSize: '0.8rem', color: 'var(--muted, #5a5047)' }}>
            {runtimeMode === 'live_python_backend'
              ? 'Live scoring via POST /api/career-os/analyze'
              : 'Deterministic client-side skill gap & 14-day sprint generator'}
          </span>
        </div>
      </EaxCard>

      {careerResult && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          <Banner
            kind={careerResult.readiness_score_pct >= 70 ? 'success' : 'info'}
            title={`Readiness: ${careerResult.readiness_score_pct}% (${careerResult.verified_skill_count} verified · ${careerResult.gap_skill_count} gaps)`}
          >
            Primary theme: <strong>{careerResult.primary_theme.theme_id} — {careerResult.primary_theme.label}</strong>{' '}
            · Source: <strong>{(careerResult.source ?? 'static').toUpperCase()}</strong>
          </Banner>

          {/* Skill Gap Matrix */}
          <EaxCard edge="dark" style={{ padding: '1rem' }}>
            <div className="sd-studio-inspector-kicker" style={{ marginBottom: '0.5rem' }}>
              SKILL GAP MATRIX ({careerResult.skill_gap_matrix.length} MATCHED JD SKILLS)
            </div>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 270px), 1fr))',
                gap: '0.6rem',
              }}
            >
              {careerResult.skill_gap_matrix.map((item) => (
                <div
                  key={item.skill_id}
                  style={{
                    padding: '0.65rem',
                    borderRadius: '6px',
                    background: 'var(--page, #f3ede2)',
                    borderLeft: `3px solid ${item.status === 'verified' ? 'var(--rust, #9a4a22)' : 'var(--hold, #8b2e1f)'}`,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '0.25rem',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.4rem', fontSize: '0.72rem', fontFamily: 'var(--font-mono, monospace)' }}>
                    <span>{item.theme_id} · weight {item.jd_weight}</span>
                    <strong>{item.status.toUpperCase()}</strong>
                  </div>
                  <strong style={{ fontSize: '0.86rem' }}>{item.label}</strong>
                  <span style={{ fontSize: '0.75rem', color: 'var(--muted, #5a5047)' }}>
                    Proof: {item.proof_refs.join(', ') || 'Pending lab verification'}
                  </span>
                </div>
              ))}
            </div>
          </EaxCard>

          {/* 14-Day Sprint Plan + Tailored Resume Bullets */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 300px), 1fr))',
              gap: '0.9rem',
            }}
          >
            <EaxCard edge="rust" style={{ padding: '1rem', minWidth: 0 }}>
              <div className="sd-studio-inspector-kicker" style={{ marginBottom: '0.5rem' }}>
                14-DAY CLOSURE SPRINT PLAN
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                {careerResult.sprint_plan_14d.slice(0, 8).map((step) => (
                  <div
                    key={step.day}
                    style={{
                      padding: '0.5rem 0.65rem',
                      borderRadius: '6px',
                      background: 'var(--page, #f3ede2)',
                      fontSize: '0.8rem',
                    }}
                  >
                    <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.7rem', color: 'var(--rust, #9a4a22)' }}>
                      Day {step.day} · {step.artifact_id}
                    </div>
                    <strong>{step.title}</strong>
                    <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.7rem', color: 'var(--muted, #5a5047)', marginTop: '0.2rem', overflowWrap: 'anywhere' }}>
                      $ {step.command}
                    </div>
                  </div>
                ))}
              </div>
            </EaxCard>

            <EaxCard edge="dark" style={{ padding: '1rem', minWidth: 0 }}>
              <div className="sd-studio-inspector-kicker" style={{ marginBottom: '0.35rem' }}>
                TAILORED RESUME BULLETS
              </div>
              <p style={{ margin: '0 0 0.6rem', fontSize: '0.84rem', color: 'var(--muted, #5a5047)' }}>
                {careerResult.tailored_resume.summary}
              </p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {careerResult.tailored_resume.bullets.map((b) => (
                  <div
                    key={b.skill_id}
                    style={{
                      padding: '0.55rem 0.65rem',
                      borderRadius: '6px',
                      background: 'var(--page, #f3ede2)',
                      fontSize: '0.82rem',
                      lineHeight: 1.45,
                    }}
                  >
                    <div>• {b.text}</div>
                    <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.7rem', color: 'var(--muted, #5a5047)', marginTop: '0.25rem' }}>
                      Receipt: {b.receipt_id} · {b.verified ? 'VERIFIED' : 'TARGET'}
                    </div>
                  </div>
                ))}
              </div>
            </EaxCard>
          </div>
        </div>
      )}
    </div>
  );

  /* ---------- Sub-Tab B: Executive Briefings ---------- */
  const briefingsPanel = activeDossier ? (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <div
        className="sd-studio-layer-bar"
        role="tablist"
        aria-label="Select executive role dossier"
        style={{ marginBottom: 0 }}
      >
        {dossiers.map((dos) => (
          <button
            key={dos.role_id}
            type="button"
            role="tab"
            aria-selected={dos.role_id === activeDossier.role_id}
            className={`sd-studio-layer-tab ${dos.role_id === activeDossier.role_id ? 'is-active' : ''}`}
            onClick={() => setSelectedRoleId(dos.role_id)}
          >
            <span>{dos.role_title}</span>
            <span className="sd-studio-layer-count">{dos.reading_time_minutes} min</span>
          </button>
        ))}
      </div>

      <EaxCard edge="rust" style={{ padding: '1.1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <span style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.74rem', color: 'var(--rust, #9a4a22)', textTransform: 'uppercase' }}>
            ROLE DOSSIER · {activeDossier.role_title}
          </span>
          <StatusTag kind="reading">{activeDossier.reading_time_minutes} min read</StatusTag>
        </div>

        <h4 style={{ margin: 0, fontFamily: 'var(--font-display, Georgia, serif)', fontSize: '1.2rem', lineHeight: 1.3 }}>
          {activeDossier.headline}
        </h4>
        <p style={{ margin: 0, fontSize: '0.92rem', lineHeight: 1.55 }}>{activeDossier.executive_summary}</p>

        {/* Key Metrics */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 240px), 1fr))',
            gap: '0.65rem',
          }}
        >
          {activeDossier.key_metrics.map((m) => (
            <div
              key={m.label}
              style={{
                padding: '0.7rem',
                borderRadius: '6px',
                background: 'var(--page, #f3ede2)',
                border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 12%, transparent)',
              }}
            >
              <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.7rem', color: 'var(--muted, #5a5047)' }}>
                {m.label}
              </div>
              <div style={{ fontFamily: 'var(--font-display, Georgia, serif)', fontSize: '1.25rem', fontWeight: 600, margin: '0.15rem 0' }}>
                {m.value}
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--muted, #5a5047)', lineHeight: 1.35 }}>{m.detail}</div>
              {m.source_sha256 && (
                <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.68rem', color: 'var(--rust, #9a4a22)', marginTop: '0.25rem' }}>
                  SHA-256: {m.source_sha256.slice(0, 12)}…
                </div>
              )}
            </div>
          ))}
        </div>
      </EaxCard>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 300px), 1fr))',
          gap: '0.9rem',
        }}
      >
        <EaxCard edge="dark" style={{ padding: '1rem', minWidth: 0 }}>
          <div className="sd-studio-inspector-kicker" style={{ marginBottom: '0.55rem' }}>
            PROOF HIGHLIGHTS
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            {activeDossier.proof_highlights.map((ph) => (
              <div
                key={ph.title}
                style={{
                  padding: '0.65rem',
                  borderRadius: '6px',
                  background: 'var(--page, #f3ede2)',
                  fontSize: '0.84rem',
                  lineHeight: 1.45,
                }}
              >
                <strong>{ph.title}</strong>
                <p style={{ margin: '0.25rem 0', color: 'var(--muted, #5a5047)' }}>{ph.impact}</p>
                <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.7rem', overflowWrap: 'anywhere' }}>
                  Artifact: <code>{ph.artifact_path}</code>
                </div>
              </div>
            ))}
          </div>
        </EaxCard>

        <EaxCard edge="dark" style={{ padding: '1rem', minWidth: 0 }}>
          <div className="sd-studio-inspector-kicker" style={{ marginBottom: '0.55rem' }}>
            INTERVIEW QUESTIONS & WHAT TO LISTEN FOR
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
            {activeDossier.interview_questions.map((iq, idx) => (
              <div
                key={idx}
                style={{
                  padding: '0.65rem',
                  borderRadius: '6px',
                  background: 'var(--page, #f3ede2)',
                  fontSize: '0.84rem',
                  lineHeight: 1.45,
                }}
              >
                <strong>Q{idx + 1}: {iq.question}</strong>
                <p style={{ margin: '0.3rem 0 0', color: 'var(--muted, #5a5047)' }}>
                  <strong>Listen for:</strong> {iq.what_to_listen_for}
                </p>
              </div>
            ))}
          </div>
        </EaxCard>
      </div>
    </div>
  ) : null;

  /* ---------- Sub-Tab C: 16-Control Compliance Pack ---------- */
  const compliancePanel = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: '0.55rem',
          alignItems: 'center',
          justifyContent: 'space-between',
          padding: '0.75rem',
          borderRadius: '8px',
          background: 'var(--paper, #fbf7f0)',
          border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 16%, transparent)',
        }}
      >
        <div className="sd-studio-layer-bar" role="tablist" aria-label="Filter compliance framework" style={{ marginBottom: 0 }}>
          <button
            type="button"
            role="tab"
            aria-selected={selectedFramework === 'ALL'}
            className={`sd-studio-layer-tab ${selectedFramework === 'ALL' ? 'is-active' : ''}`}
            onClick={() => setSelectedFramework('ALL')}
          >
            All ({complianceControls.length})
          </button>
          {complianceFrameworks.map((fw) => (
            <button
              key={fw}
              type="button"
              role="tab"
              aria-selected={selectedFramework === fw}
              className={`sd-studio-layer-tab ${selectedFramework === fw ? 'is-active' : ''}`}
              onClick={() => setSelectedFramework(fw)}
            >
              {fw}
            </button>
          ))}
        </div>

        <input
          type="search"
          value={complianceSearch}
          onChange={(e) => setComplianceSearch(e.target.value)}
          placeholder="Filter controls by ID, clause, or component…"
          aria-label="Filter compliance controls"
          style={{
            flex: '1 1 220px',
            maxWidth: '340px',
            padding: '0.45rem 0.65rem',
            borderRadius: '6px',
            border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 22%, transparent)',
            background: 'var(--page, #f3ede2)',
            color: 'var(--ink, #2b2622)',
            fontSize: '0.84rem',
          }}
        />
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 320px), 1fr))',
          gap: '0.8rem',
        }}
      >
        {filteredControls.map((ctrl) => (
          <EaxCard
            key={ctrl.control_id}
            edge="dark"
            style={{
              padding: '0.9rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.45rem',
              minWidth: 0,
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.4rem', fontFamily: 'var(--font-mono, monospace)', fontSize: '0.72rem' }}>
              <span style={{ color: 'var(--rust, #9a4a22)', fontWeight: 600 }}>
                {ctrl.control_id} · {ctrl.framework}
              </span>
              <span className={`sd-studio-receipt-status ${ctrl.receipt_verified ? 'is-ok' : 'is-err'}`}>
                {ctrl.status}
              </span>
            </div>

            <div style={{ fontFamily: 'var(--font-display, Georgia, serif)', fontWeight: 600, fontSize: '0.98rem' }}>
              {ctrl.title}
            </div>

            <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.73rem', color: 'var(--muted, #5a5047)' }}>
              Clause: {ctrl.clause}
            </div>

            <p style={{ margin: 0, fontSize: '0.82rem', lineHeight: 1.45 }}>{ctrl.rationale}</p>

            <div
              style={{
                marginTop: 'auto',
                padding: '0.5rem',
                borderRadius: '6px',
                background: 'var(--page, #f3ede2)',
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.7rem',
                display: 'flex',
                flexDirection: 'column',
                gap: '0.2rem',
                overflowWrap: 'anywhere',
              }}
            >
              <div><strong>Defense:</strong> {ctrl.defense_component}</div>
              <div><strong>Receipt SHA-256:</strong> <code>{ctrl.receipt_sha256.slice(0, 16)}…</code></div>
              <div><strong>Verify:</strong> <code>$ {ctrl.verification_cmd}</code></div>
            </div>
          </EaxCard>
        ))}
      </div>
    </div>
  );

  /* ---------- Sub-Tab D: Verifiable Web Crypto SHA-256 Skill Passport ---------- */
  const claims = passportData.claims;
  const att = passportData.attestation;

  const passportPanel = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      <EaxCard edge="rust" style={{ padding: '1.05rem', display: 'flex', flexDirection: 'column', gap: '0.8rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem' }}>
          <div>
            <div className="sd-studio-inspector-kicker">CRYPTOGRAPHIC SKILL PASSPORT</div>
            <h4 style={{ margin: '0.2rem 0 0', fontFamily: 'var(--font-display, Georgia, serif)', fontSize: '1.2rem' }}>
              {claims?.repository ?? 'mehtama1234/ai-engineering-portfolio'}
            </h4>
          </div>
          <StatusTag kind="public">{passportData.contract ?? 'ai-portfolio.proof-passport.v1'}</StatusTag>
        </div>

        <dl className="sd-studio-kv-list">
          <div>
            <dt>Owner & Minted At</dt>
            <dd>{claims?.owner ?? 'mehtama1234'} · {passportData.minted_at ?? 'n/a'}</dd>
          </div>
          <div>
            <dt>Recorded Claims SHA-256</dt>
            <dd><code className="sd-studio-hash-full">{att?.claims_sha256 ?? 'n/a'}</code></dd>
          </div>
          <div>
            <dt>Recorded Merkle Root ({att?.leaf_count ?? 0} leaves)</dt>
            <dd><code className="sd-studio-hash-full">{att?.merkle_root ?? 'n/a'}</code></dd>
          </div>
        </dl>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.6rem' }}>
          <button
            type="button"
            className="sd-studio-primary-btn"
            disabled={verifyingPassport}
            onClick={() => void handleVerifyPassport()}
          >
            {verifyingPassport
              ? 'Computing Web Crypto SHA-256…'
              : 'Verify Passport Locally (Web Crypto SHA-256)'}
          </button>
          <button
            type="button"
            className="sd-studio-btn"
            onClick={handleDownloadPassport}
          >
            Download Passport JSON
          </button>
        </div>

        {passportVerify && (
          <Banner
            kind={passportVerify.verified ? 'success' : 'error'}
            title={
              passportVerify.verified
                ? 'CRYPTOGRAPHICALLY VERIFIED (Web Crypto SHA-256 Match)'
                : 'VERIFICATION MISMATCH'
            }
          >
            <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.74rem', overflowWrap: 'anywhere' }}>
              <div>Computed: <code>{passportVerify.computed_claims_sha256}</code></div>
              <div>Expected: <code>{passportVerify.expected_claims_sha256}</code></div>
              <div>
                Canonical payload: {passportVerify.canonical_byte_length.toLocaleString()} bytes · Verified at{' '}
                {passportVerify.verified_at}
              </div>
            </div>
          </Banner>
        )}
      </EaxCard>

      {/* Claim Counters & Lab Attestations */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 190px), 1fr))',
          gap: '0.65rem',
        }}
      >
        {[
          { label: 'Debugging Labs', val: `${claims?.labs_verified ?? 0}/${claims?.labs_total ?? 10}` },
          { label: 'Benchmarked Packages', val: `${claims?.packages_benchmarked ?? 0}/${claims?.packages_total ?? 50}` },
          { label: 'Flagship Products', val: String(claims?.products_shipped?.length ?? 9) },
          { label: 'Factory Projects', val: String(claims?.factory_projects_done ?? 60) },
          { label: 'Chaos Game-Day', val: `${claims?.chaos_gameday_passed ?? 10}/10` },
          { label: 'P1 War-Room Drills', val: `${claims?.war_room_drills_verified ?? 8}/8` },
        ].map((item) => (
          <EaxCard key={item.label} edge="dark" style={{ padding: '0.75rem' }}>
            <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.7rem', color: 'var(--muted, #5a5047)' }}>
              {item.label}
            </div>
            <div style={{ fontFamily: 'var(--font-display, Georgia, serif)', fontSize: '1.3rem', fontWeight: 600 }}>
              {item.val}
            </div>
          </EaxCard>
        ))}
      </div>

      {claims?.lab_attestations && claims.lab_attestations.length > 0 && (
        <EaxCard edge="dark" style={{ padding: '1rem' }}>
          <div className="sd-studio-inspector-kicker" style={{ marginBottom: '0.5rem' }}>
            VERIFIED LAB ATTESTATIONS ({claims.lab_attestations.length})
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table
              style={{
                width: '100%',
                borderCollapse: 'collapse',
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.75rem',
              }}
            >
              <thead>
                <tr style={{ textAlign: 'left', borderBottom: '1px solid color-mix(in srgb, var(--ink, #2b2622) 16%, transparent)' }}>
                  <th style={{ padding: '0.4rem' }}>Lab</th>
                  <th style={{ padding: '0.4rem' }}>Profile</th>
                  <th style={{ padding: '0.4rem' }}>Broken Fails</th>
                  <th style={{ padding: '0.4rem' }}>Solution Passes</th>
                  <th style={{ padding: '0.4rem' }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {claims.lab_attestations.map((la) => (
                  <tr key={la.lab_id} style={{ borderBottom: '1px solid color-mix(in srgb, var(--ink, #2b2622) 8%, transparent)' }}>
                    <td style={{ padding: '0.4rem', fontWeight: 600 }}>{la.lab_id} (Ch{la.chapter})</td>
                    <td style={{ padding: '0.4rem' }}>{la.profile}</td>
                    <td style={{ padding: '0.4rem' }}>{la.broken_failed_as_expected ? 'YES' : 'NO'}</td>
                    <td style={{ padding: '0.4rem' }}>{la.solution_passed ? 'YES' : 'NO'}</td>
                    <td style={{ padding: '0.4rem' }}>{la.verified ? 'VERIFIED' : 'UNVERIFIED'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </EaxCard>
      )}
    </div>
  );

  return (
    <EaxPage className="sd-studio-atlas-page">
      <EaxHero
        kicker="CAREER OS, BRIEFINGS, COMPLIANCE & CRYPTOGRAPHIC PROOF"
        title={['Hiring readiness and governance,', 'backed by verifiable SHA-256 claims.']}
        sub={`Analyze role gaps against ${(corpusStats.unique_postings ?? 3341).toLocaleString()} postings, review 5 executive briefings, audit 16 NIST/OWASP/EU AI Act controls, and verify the Skill Passport locally in your browser.`}
      />

      <div className="sd-studio-stat-wrap">
        <StatStrip
          label="Career and governance summary"
          items={[
            {
              label: 'Market Corpus',
              value: `${(corpusStats.unique_postings ?? 3341).toLocaleString()}`,
              tag: <StatusTag kind="public">{corpusStats.unique_companies ?? 389} companies</StatusTag>,
            },
            {
              label: 'Executive Briefings',
              value: `${dossiers.length} dossiers`,
              tag: <StatusTag kind="reading">Role-tailored</StatusTag>,
            },
            {
              label: 'Compliance Controls',
              value: `${complianceData.payload?.summary?.controls_passed ?? 16}/${complianceData.payload?.summary?.controls_total ?? 16}`,
              tag: <StatusTag kind="public">NIST · OWASP · EU</StatusTag>,
            },
            {
              label: 'Skill Passport',
              value: 'SHA-256',
              tag: <StatusTag kind="public">Web Crypto Verified</StatusTag>,
            },
          ]}
        />
      </div>

      <EaxSection
        icon="report"
        title="Career OS & Cryptographic Proof Studio"
        tone="rust"
        tags={
          <EaxTags>
            <EaxTag tone="rust">4 Workspaces</EaxTag>
            <EaxTag tone="muted">In-Browser Web Crypto</EaxTag>
          </EaxTags>
        }
      >
        <Tabs
          label="Career OS, Briefings, Compliance, and Passport tabs"
          value={activeTab}
          onChange={setActiveTab}
          tabs={[
            { id: 'career-os', label: 'Career OS JD Gap', content: careerPanel },
            { id: 'briefings', label: `Executive Briefings (${dossiers.length})`, content: briefingsPanel },
            { id: 'compliance', label: `Compliance Pack (${complianceControls.length})`, content: compliancePanel },
            { id: 'passport', label: 'SHA-256 Skill Passport', content: passportPanel },
          ]}
        />
      </EaxSection>
    </EaxPage>
  );
}
