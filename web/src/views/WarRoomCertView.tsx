import { useEffect, useMemo, useState } from 'react';
import { Banner, StatStrip, StatusTag, Tabs } from '@mehtama1234/signal-desk-ui';
import { BarChart } from '@mehtama1234/signal-desk-ui/charts';
import {
  EaxHero,
  EaxPage,
  EaxSection,
  EaxTag,
  EaxTags,
} from '@mehtama1234/signal-desk-ui/boards/reexports/AtBrief';
import { EaxCard } from '../components/StyledCard';
import { callApiOrFallback } from '../lib/runtime';
import type {
  CertPublicChallenge,
  StudioViewProps,
  WarRoomIncident,
} from '../types/studio';

interface WarRoomCheckResult {
  check: string;
  passed: boolean;
  detail: string;
}

interface WarRoomGradeResult {
  incident_id: string;
  passed: boolean;
  score: number;
  checks_passed: number;
  checks_total: number;
  elapsed_sec: number;
  canary_trace_id?: string;
  checks: WarRoomCheckResult[];
  root_cause_note: string;
  source?: 'live' | 'static';
}

interface CertDomainScore {
  domain_id: string;
  domain_label: string;
  short_label?: string;
  passed: number;
  total: number;
  score_pct: number;
}

interface CertChallengeResult {
  challenge_id: string;
  domain_id: string;
  passed: boolean;
  detail: string;
  answer_sha256?: string;
}

interface CertGradeResult {
  schema_version: string;
  suite: string;
  candidate_name: string;
  elapsed_sec: number;
  time_limit_sec: number;
  total_passed: number;
  total_challenges: number;
  score_pct: number;
  passing_score_pct: number;
  passed: boolean;
  tier: string;
  per_domain: CertDomainScore[];
  challenge_results: CertChallengeResult[];
  source?: 'live' | 'static';
  transcript_sha256?: string;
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

function deepEqualJson(a: unknown, b: unknown): boolean {
  return canonicalJsonStringify(a) === canonicalJsonStringify(b);
}

function formatTimer(totalSec: number): string {
  const clamped = Math.max(0, Math.floor(totalSec));
  const mins = Math.floor(clamped / 60);
  const secs = clamped % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

function gradeWarRoomStatic(
  incident: WarRoomIncident,
  patch: Record<string, unknown>,
  elapsedSec: number,
): WarRoomGradeResult {
  const ref = incident.reference_patch;
  const checks: WarRoomCheckResult[] = [];
  const refKeys = Object.keys(ref).sort();

  for (const key of refKeys) {
    const expected = ref[key];
    const actual = patch[key];
    const matched = key in patch && deepEqualJson(actual, expected);
    checks.push({
      check: `config_${key}`,
      passed: matched,
      detail: matched
        ? `${key}=${JSON.stringify(actual)} matches remediated target`
        : `${key}=${JSON.stringify(actual)} (expected ${JSON.stringify(expected)})`,
    });
  }

  const extraKeys = Object.keys(patch).filter((k) => !(k in ref) && !(k in incident.current_config));
  checks.push({
    check: 'no_unknown_config_keys',
    passed: extraKeys.length === 0,
    detail:
      extraKeys.length === 0
        ? 'No unrecognized configuration keys introduced'
        : `Unexpected keys: ${extraKeys.join(', ')}`,
  });

  const checksPassed = checks.filter((c) => c.passed).length;
  const checksTotal = checks.length;
  const score = checksTotal > 0 ? Math.round((checksPassed / checksTotal) * 100) : 0;

  return {
    incident_id: incident.id,
    passed: checksPassed === checksTotal,
    score,
    checks_passed: checksPassed,
    checks_total: checksTotal,
    elapsed_sec: Number(elapsedSec.toFixed(1)),
    canary_trace_id: `static-canary-${incident.id.toLowerCase()}`,
    checks,
    root_cause_note: incident.root_cause_note,
  };
}

export function WarRoomCertView({ bundle, runtimeMode, routeParams }: StudioViewProps) {
  const incidents = bundle.war_room.incidents;
  const exam = bundle.certification.exam;
  const checkMeta = bundle.certification.check_metadata;

  const initialTab = routeParams.tab === 'certification' ? 'certification' : 'war-room';
  const [activeTab, setActiveTab] = useState<string>(initialTab);

  /* ---------- War-Room State ---------- */
  const [selectedIncidentId, setSelectedIncidentId] = useState<string>(
    routeParams.incident && incidents.some((i) => i.id === routeParams.incident)
      ? routeParams.incident
      : incidents[0]?.id ?? 'P1-01',
  );
  const [patchTextMap, setPatchTextMap] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {};
    for (const inc of incidents) {
      init[inc.id] = JSON.stringify(inc.current_config, null, 2);
    }
    return init;
  });
  const [warRoomGrades, setWarRoomGrades] = useState<Record<string, WarRoomGradeResult>>({});
  const [warRoomError, setWarRoomError] = useState<string | null>(null);
  const [gradingIncident, setGradingIncident] = useState<boolean>(false);

  /* ---------- Certification Exam State ---------- */
  const [candidateName, setCandidateName] = useState<string>('Staff AI Candidate');
  const [selectedChallengeId, setSelectedChallengeId] = useState<string>(
    exam.challenges[0]?.id ?? 'CERT-01',
  );
  const [answerTextMap, setAnswerTextMap] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {};
    for (const ch of exam.challenges) {
      init[ch.id] = JSON.stringify(ch.initial_answer, null, 2);
    }
    return init;
  });
  const [elapsedSec, setElapsedSec] = useState<number>(0);
  const [timerRunning, setTimerRunning] = useState<boolean>(false);
  const [certResult, setCertResult] = useState<CertGradeResult | null>(null);
  const [certError, setCertError] = useState<string | null>(null);
  const [gradingExam, setGradingExam] = useState<boolean>(false);

  useEffect(() => {
    if (activeTab === 'certification') {
      setTimerRunning(true);
    }
  }, [activeTab]);

  useEffect(() => {
    if (!timerRunning) return undefined;
    const handle = window.setInterval(() => {
      setElapsedSec((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(handle);
  }, [timerRunning]);

  const activeIncident = useMemo(
    () => incidents.find((i) => i.id === selectedIncidentId) ?? incidents[0],
    [incidents, selectedIncidentId],
  );

  const activeChallenge = useMemo(
    () => exam.challenges.find((c) => c.id === selectedChallengeId) ?? exam.challenges[0],
    [exam.challenges, selectedChallengeId],
  );

  const currentPatchText = activeIncident
    ? patchTextMap[activeIncident.id] ?? JSON.stringify(activeIncident.current_config, null, 2)
    : '{}';

  const parsedPatchState = useMemo(() => {
    try {
      const parsed = JSON.parse(currentPatchText) as unknown;
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        return { ok: true as const, value: parsed as Record<string, unknown> };
      }
      return { ok: false as const, error: 'Patch must be a JSON object.' };
    } catch (err) {
      return {
        ok: false as const,
        error: err instanceof Error ? err.message : 'Invalid JSON syntax.',
      };
    }
  }, [currentPatchText]);

  const diffRows = useMemo(() => {
    if (!activeIncident) return [];
    const before = activeIncident.current_config;
    const after = parsedPatchState.ok ? parsedPatchState.value : before;
    const allKeys = Array.from(new Set([...Object.keys(before), ...Object.keys(after)])).sort();
    return allKeys.map((key) => {
      const hasBefore = key in before;
      const hasAfter = key in after;
      const changed = !hasBefore || !hasAfter || !deepEqualJson(before[key], after[key]);
      return {
        key,
        before: hasBefore ? JSON.stringify(before[key]) : '—',
        after: hasAfter ? JSON.stringify(after[key]) : '—',
        changed,
      };
    });
  }, [activeIncident, parsedPatchState]);

  const incidentSpans = useMemo(() => {
    if (!activeIncident) return [];
    const ct = activeIncident.correlated_trace;
    if (Array.isArray(ct.spans)) {
      return ct.spans as Array<Record<string, unknown>>;
    }
    return [];
  }, [activeIncident]);

  const incidentsPassedCount = useMemo(
    () => Object.values(warRoomGrades).filter((g) => g.passed).length,
    [warRoomGrades],
  );

  async function handleGradeIncident() {
    if (!activeIncident) return;
    if (!parsedPatchState.ok) {
      setWarRoomError(`Invalid JSON patch: ${parsedPatchState.error}`);
      return;
    }
    setWarRoomError(null);
    setGradingIncident(true);
    try {
      const { data, source } = await callApiOrFallback<WarRoomGradeResult>(
        '/api/war-room/grade',
        {
          method: 'POST',
          body: JSON.stringify({
            incident_id: activeIncident.id,
            patch: parsedPatchState.value,
            elapsed_sec: 25.0,
          }),
        },
        () => gradeWarRoomStatic(activeIncident, parsedPatchState.value, 25.0),
        runtimeMode,
      );
      setWarRoomGrades((prev) => ({
        ...prev,
        [activeIncident.id]: { ...data, source },
      }));
    } finally {
      setGradingIncident(false);
    }
  }

  async function handleGradeExam() {
    setCertError(null);
    const parsedAnswers: Record<string, Record<string, unknown>> = {};
    for (const ch of exam.challenges) {
      const raw = answerTextMap[ch.id] ?? JSON.stringify(ch.initial_answer);
      try {
        const parsed = JSON.parse(raw) as unknown;
        if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
          setCertError(`${ch.id} answer must be a JSON object.`);
          return;
        }
        parsedAnswers[ch.id] = parsed as Record<string, unknown>;
      } catch (err) {
        setCertError(
          `${ch.id} has invalid JSON: ${err instanceof Error ? err.message : 'parse error'}`,
        );
        return;
      }
    }

    setGradingExam(true);
    try {
      const { data, source } = await callApiOrFallback<CertGradeResult>(
        '/api/cert/grade',
        {
          method: 'POST',
          body: JSON.stringify({
            answers: parsedAnswers,
            candidate_name: candidateName.trim() || 'Anonymous Engineer',
            elapsed_sec: elapsedSec,
          }),
        },
        async () => {
          const challengeResults: CertChallengeResult[] = [];
          for (const ch of exam.challenges) {
            const ans = parsedAnswers[ch.id];
            const meta = checkMeta[ch.id];
            const missingKeys = (meta?.required_keys ?? []).filter((k) => !(k in ans));
            const ansHash = await sha256Hex(canonicalJsonStringify(ans));
            const matchesRef = Boolean(meta?.reference_answer_sha256 && ansHash === meta.reference_answer_sha256);
            const passed = missingKeys.length === 0 && matchesRef;
            challengeResults.push({
              challenge_id: ch.id,
              domain_id: ch.domain_id,
              passed,
              answer_sha256: ansHash,
              detail:
                missingKeys.length > 0
                  ? `Missing required keys: ${missingKeys.join(', ')}`
                  : matchesRef
                    ? 'Canonical answer SHA-256 matches reference solution'
                    : `Answer digest ${ansHash.slice(0, 12)}… does not satisfy rubric (${ch.rubric_summary})`,
            });
          }

          const perDomain: CertDomainScore[] = exam.domains.map((dom) => {
            const domRes = challengeResults.filter((r) => r.domain_id === dom.id);
            const passedCount = domRes.filter((r) => r.passed).length;
            const totalCount = domRes.length || 1;
            return {
              domain_id: dom.id,
              domain_label: dom.label,
              passed: passedCount,
              total: domRes.length,
              score_pct: Number(((passedCount / totalCount) * 100).toFixed(1)),
            };
          });

          const totalPassed = challengeResults.filter((r) => r.passed).length;
          const totalChallenges = exam.challenges.length || 1;
          const scorePct = Number(((totalPassed / totalChallenges) * 100).toFixed(1));
          const passed = scorePct >= exam.passing_score_pct;

          return {
            schema_version: exam.schema_version,
            suite: exam.suite,
            candidate_name: candidateName.trim() || 'Anonymous Engineer',
            elapsed_sec: elapsedSec,
            time_limit_sec: exam.time_limit_sec,
            total_passed: totalPassed,
            total_challenges: exam.challenges.length,
            score_pct: scorePct,
            passing_score_pct: exam.passing_score_pct,
            passed,
            tier: passed ? 'Staff AI Systems Certified' : 'Not Yet Certified',
            per_domain: perDomain,
            challenge_results: challengeResults,
          };
        },
        runtimeMode,
      );

      const transcriptPayload = {
        schema_version: data.schema_version,
        suite: data.suite,
        candidate_name: data.candidate_name,
        elapsed_sec: data.elapsed_sec,
        total_passed: data.total_passed,
        total_challenges: data.total_challenges,
        score_pct: data.score_pct,
        passed: data.passed,
        tier: data.tier,
        per_domain: data.per_domain,
      };
      const transcriptSha = await sha256Hex(canonicalJsonStringify(transcriptPayload));
      setCertResult({ ...data, source, transcript_sha256: transcriptSha });
    } finally {
      setGradingExam(false);
    }
  }

  function handleDownloadTranscript() {
    if (!certResult) return;
    const exportObj = {
      ...certResult,
      attestation: {
        algorithm: 'SHA-256 (Web Crypto canonical JSON)',
        transcript_sha256: certResult.transcript_sha256,
        minted_at: new Date().toISOString(),
      },
    };
    const blob = new Blob([JSON.stringify(exportObj, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `staff-ai-cert-transcript-${(certResult.transcript_sha256 ?? 'local').slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  const domainBarData = useMemo(() => {
    if (!certResult) return [];
    return certResult.per_domain.map((d) => ({
      label: d.short_label ?? d.domain_label,
      value: Number.isFinite(d.score_pct) ? Math.max(0, Math.min(100, d.score_pct)) : 0,
      status: (d.score_pct >= 80 ? 'public' : 'proposal') as 'public' | 'proposal',
    }));
  }, [certResult]);

  const modifiedChallengeCount = useMemo(() => {
    let count = 0;
    for (const ch of exam.challenges) {
      const current = answerTextMap[ch.id] ?? '';
      const initial = JSON.stringify(ch.initial_answer, null, 2);
      if (current.trim() !== initial.trim()) count += 1;
    }
    return count;
  }, [exam.challenges, answerTextMap]);

  const warRoomPanel = activeIncident ? (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {/* Incident Selector */}
      <div
        className="sd-studio-layer-bar"
        role="tablist"
        aria-label="Select P1 War-Room incident"
        style={{ marginBottom: 0 }}
      >
        {incidents.map((inc) => {
          const isSelected = inc.id === activeIncident.id;
          const graded = warRoomGrades[inc.id];
          return (
            <button
              key={inc.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              className={`sd-studio-layer-tab ${isSelected ? 'is-active' : ''}`}
              onClick={() => {
                setSelectedIncidentId(inc.id);
                setWarRoomError(null);
              }}
            >
              <span>{inc.id}</span>
              <span className="sd-studio-layer-count">
                {inc.severity}
                {graded ? (graded.passed ? ' · PASS' : ' · FAIL') : ''}
              </span>
            </button>
          );
        })}
      </div>

      {/* Alert Banner */}
      <Banner
        kind={activeIncident.severity === 'SEV-1' ? 'error' : 'warning'}
        title={`${activeIncident.id} (${activeIncident.severity}): ${activeIncident.title}`}
      >
        <div>{activeIncident.alert_banner}</div>
        <div
          style={{
            marginTop: '0.35rem',
            fontFamily: 'var(--font-mono, monospace)',
            fontSize: '0.78rem',
          }}
        >
          Affected Hop: <strong>{activeIncident.affected_hop}</strong> · Component:{' '}
          <strong>{activeIncident.component}</strong>
        </div>
      </Banner>

      {/* Symptom Metrics + Correlated Trace */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 300px), 1fr))',
          gap: '0.9rem',
        }}
      >
        <EaxCard edge="rust" style={{ padding: '0.95rem', minWidth: 0 }}>
          <div className="sd-studio-inspector-kicker">SYMPTOM METRICS</div>
          <dl className="sd-studio-kv-list" style={{ marginTop: '0.5rem' }}>
            {Object.entries(activeIncident.symptom_metrics).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd style={{ fontFamily: 'var(--font-mono, monospace)' }}>{String(v)}</dd>
              </div>
            ))}
          </dl>
        </EaxCard>

        <EaxCard edge="dark" style={{ padding: '0.95rem', minWidth: 0 }}>
          <div className="sd-studio-inspector-kicker">CORRELATED TRACE PREVIEW</div>
          <div
            style={{
              marginTop: '0.45rem',
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.74rem',
              color: 'var(--muted, #5a5047)',
              overflowWrap: 'anywhere',
            }}
          >
            Trace ID: {String(activeIncident.correlated_trace.trace_id ?? 'n/a')}
          </div>
          {incidentSpans.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', marginTop: '0.55rem' }}>
              {incidentSpans.map((sp, idx) => {
                const isErr = String(sp.status ?? '').toLowerCase() === 'error';
                return (
                  <div
                    key={idx}
                    style={{
                      padding: '0.45rem 0.55rem',
                      borderRadius: '6px',
                      background: 'var(--page, #f3ede2)',
                      borderLeft: `3px solid ${isErr ? 'var(--hold, #8b2e1f)' : 'var(--rust, #9a4a22)'}`,
                      fontFamily: 'var(--font-mono, monospace)',
                      fontSize: '0.74rem',
                      overflowWrap: 'anywhere',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.4rem' }}>
                      <strong>{String(sp.hop ?? `span-${idx}`)}</strong>
                      <span>
                        {String(sp.status ?? 'ok')} · {String(sp.duration_ms ?? 0)} ms
                      </span>
                    </div>
                    {sp.note ? (
                      <div style={{ color: 'var(--muted, #5a5047)', marginTop: '0.15rem' }}>
                        {String(sp.note)}
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
          ) : (
            <pre
              style={{
                marginTop: '0.5rem',
                padding: '0.5rem',
                borderRadius: '6px',
                background: 'var(--page, #f3ede2)',
                fontSize: '0.74rem',
                overflowX: 'auto',
              }}
            >
              {JSON.stringify(activeIncident.correlated_trace, null, 2)}
            </pre>
          )}
        </EaxCard>
      </div>

      {/* Candidate Patch Quick-Select + Editable JSON Patch + Diff */}
      <EaxCard edge="dark" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.5rem',
          }}
        >
          <div>
            <div className="sd-studio-inspector-kicker">REMEDIATION PATCH WORKBENCH</div>
            <h4 style={{ margin: '0.2rem 0 0', fontFamily: 'var(--font-display, Georgia, serif)' }}>
              Current Config vs. Editable JSON Patch
            </h4>
          </div>
          <button
            type="button"
            className="sd-studio-btn"
            onClick={() => {
              setPatchTextMap((prev) => ({
                ...prev,
                [activeIncident.id]: JSON.stringify(activeIncident.current_config, null, 2),
              }));
              setWarRoomError(null);
            }}
          >
            Reset to Current Config
          </button>
        </div>

        {/* Candidate Patches Pills */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', alignItems: 'center' }}>
          <span
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.72rem',
              color: 'var(--muted, #5a5047)',
            }}
          >
            Candidate Patches:
          </span>
          {activeIncident.candidate_patches.map((cp) => (
            <button
              key={cp.label}
              type="button"
              className="sd-studio-btn"
              onClick={() => {
                setPatchTextMap((prev) => ({
                  ...prev,
                  [activeIncident.id]: JSON.stringify(cp.patch, null, 2),
                }));
                setWarRoomError(null);
              }}
            >
              {cp.label}
            </button>
          ))}
        </div>

        {/* Side-by-side Diff & Editor */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 280px), 1fr))',
            gap: '0.85rem',
          }}
        >
          <div style={{ minWidth: 0 }}>
            <div
              style={{
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.72rem',
                color: 'var(--muted, #5a5047)',
                marginBottom: '0.35rem',
              }}
            >
              CONFIG DIFF (CURRENT → CANDIDATE)
            </div>
            <div
              style={{
                borderRadius: '6px',
                border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 16%, transparent)',
                background: 'var(--page, #f3ede2)',
                overflowX: 'auto',
              }}
            >
              <table
                style={{
                  width: '100%',
                  borderCollapse: 'collapse',
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.74rem',
                }}
              >
                <thead>
                  <tr
                    style={{
                      textAlign: 'left',
                      borderBottom: '1px solid color-mix(in srgb, var(--ink, #2b2622) 14%, transparent)',
                    }}
                  >
                    <th style={{ padding: '0.4rem 0.5rem' }}>Key</th>
                    <th style={{ padding: '0.4rem 0.5rem' }}>Current</th>
                    <th style={{ padding: '0.4rem 0.5rem' }}>Patch</th>
                  </tr>
                </thead>
                <tbody>
                  {diffRows.map((row) => (
                    <tr
                      key={row.key}
                      style={{
                        background: row.changed
                          ? 'color-mix(in srgb, var(--rust, #9a4a22) 12%, transparent)'
                          : 'transparent',
                        borderBottom: '1px solid color-mix(in srgb, var(--ink, #2b2622) 8%, transparent)',
                      }}
                    >
                      <td style={{ padding: '0.38rem 0.5rem', fontWeight: row.changed ? 600 : 400 }}>
                        {row.key}
                      </td>
                      <td style={{ padding: '0.38rem 0.5rem', color: 'var(--muted, #5a5047)' }}>
                        {row.before}
                      </td>
                      <td style={{ padding: '0.38rem 0.5rem', color: 'var(--ink, #2b2622)' }}>
                        {row.after}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div style={{ minWidth: 0, display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
            <label
              htmlFor="war-room-patch-editor"
              style={{
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.72rem',
                color: 'var(--muted, #5a5047)',
              }}
            >
              EDITABLE JSON PATCH
            </label>
            <textarea
              id="war-room-patch-editor"
              rows={9}
              value={currentPatchText}
              onChange={(e) => {
                setPatchTextMap((prev) => ({ ...prev, [activeIncident.id]: e.target.value }));
                setWarRoomError(null);
              }}
              style={{
                width: '100%',
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.8rem',
                padding: '0.6rem',
                borderRadius: '6px',
                border: `1px solid ${
                  parsedPatchState.ok
                    ? 'color-mix(in srgb, var(--ink, #2b2622) 24%, transparent)'
                    : 'var(--hold, #8b2e1f)'
                }`,
                background: 'var(--page, #f3ede2)',
                color: 'var(--ink, #2b2622)',
                resize: 'vertical',
              }}
            />
            {!parsedPatchState.ok && (
              <div style={{ color: 'var(--hold, #8b2e1f)', fontSize: '0.78rem' }}>
                JSON Error: {parsedPatchState.error}
              </div>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="sd-studio-primary-btn"
            disabled={gradingIncident || !parsedPatchState.ok}
            onClick={() => void handleGradeIncident()}
          >
            {gradingIncident ? 'Deploying & Grading…' : 'Deploy & Grade Patch'}
          </button>
          <span style={{ fontSize: '0.8rem', color: 'var(--muted, #5a5047)' }}>
            {runtimeMode === 'live_python_backend'
              ? 'Graded live via POST /api/war-room/grade'
              : 'Graded deterministically against incident reference_patch'}
          </span>
        </div>

        {warRoomError && (
          <Banner kind="error" title="Patch Validation Error">
            {warRoomError}
          </Banner>
        )}

        {warRoomGrades[activeIncident.id] && (() => {
          const res = warRoomGrades[activeIncident.id];
          return (
            <div
              style={{
                padding: '0.85rem',
                borderRadius: '8px',
                background: 'var(--page, #f3ede2)',
                border: `1px solid ${res.passed ? 'var(--rust, #9a4a22)' : 'var(--hold, #8b2e1f)'}`,
                display: 'flex',
                flexDirection: 'column',
                gap: '0.6rem',
              }}
            >
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '0.5rem',
                }}
              >
                <strong>
                  {res.passed ? 'INCIDENT MITIGATED (PASS)' : 'PATCH FAILED CANARY CHECKS'} · Score:{' '}
                  {res.score}/100 ({res.checks_passed}/{res.checks_total})
                </strong>
                <StatusTag kind={res.passed ? 'public' : 'proposal'}>
                  {(res.source ?? 'static').toUpperCase()}
                </StatusTag>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
                {res.checks.map((chk) => (
                  <div
                    key={chk.check}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      gap: '0.5rem',
                      flexWrap: 'wrap',
                      padding: '0.38rem 0.55rem',
                      borderRadius: '4px',
                      background: 'var(--paper, #fbf7f0)',
                      fontFamily: 'var(--font-mono, monospace)',
                      fontSize: '0.74rem',
                    }}
                  >
                    <span>
                      <strong>{chk.passed ? 'PASS' : 'FAIL'}</strong> · {chk.check}
                    </span>
                    <span style={{ color: 'var(--muted, #5a5047)' }}>{chk.detail}</span>
                  </div>
                ))}
              </div>

              <div
                style={{
                  padding: '0.55rem 0.7rem',
                  borderRadius: '6px',
                  background: 'var(--sand, #ece4d5)',
                  fontSize: '0.84rem',
                  lineHeight: 1.45,
                }}
              >
                <strong>Root-Cause Postmortem:</strong> {res.root_cause_note}
              </div>
            </div>
          );
        })()}
      </EaxCard>
    </div>
  ) : null;

  const certPanel = activeChallenge ? (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {/* Candidate & Timer Strip */}
      <EaxCard
        edge="rust"
        style={{
          padding: '0.9rem',
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.75rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <label
            htmlFor="cert-candidate-name"
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.75rem',
              color: 'var(--muted, #5a5047)',
            }}
          >
            CANDIDATE:
          </label>
          <input
            id="cert-candidate-name"
            type="text"
            value={candidateName}
            onChange={(e) => setCandidateName(e.target.value)}
            style={{
              padding: '0.38rem 0.6rem',
              borderRadius: '6px',
              border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 24%, transparent)',
              background: 'var(--page, #f3ede2)',
              color: 'var(--ink, #2b2622)',
              fontSize: '0.86rem',
            }}
          />
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.84rem',
              fontWeight: 600,
              padding: '0.3rem 0.65rem',
              borderRadius: '6px',
              background: 'var(--sand, #ece4d5)',
            }}
          >
            Timer: {formatTimer(elapsedSec)} / {formatTimer(exam.time_limit_sec)}
          </span>
          <button
            type="button"
            className="sd-studio-btn"
            onClick={() => setTimerRunning((prev) => !prev)}
          >
            {timerRunning ? 'Pause' : 'Resume'}
          </button>
          <button
            type="button"
            className="sd-studio-btn"
            onClick={() => setElapsedSec(0)}
          >
            Reset Timer
          </button>
          <span
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.75rem',
              color: 'var(--muted, #5a5047)',
            }}
          >
            {modifiedChallengeCount}/{exam.total_challenges} edited
          </span>
        </div>
      </EaxCard>

      {/* 6-Domain Progress Tracker */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 175px), 1fr))',
          gap: '0.55rem',
        }}
      >
        {exam.domains.map((dom) => {
          const domChallenges = exam.challenges.filter((c) => c.domain_id === dom.id);
          const domScore = certResult?.per_domain.find((d) => d.domain_id === dom.id);
          return (
            <div
              key={dom.id}
              style={{
                padding: '0.6rem 0.7rem',
                borderRadius: '6px',
                background: 'var(--paper, #fbf7f0)',
                border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 14%, transparent)',
                display: 'flex',
                flexDirection: 'column',
                gap: '0.2rem',
              }}
            >
              <span
                style={{
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.68rem',
                  color: 'var(--rust, #9a4a22)',
                  textTransform: 'uppercase',
                }}
              >
                {domChallenges.map((c) => c.id).join(' · ')}
              </span>
              <strong style={{ fontSize: '0.84rem' }}>{dom.label}</strong>
              <span
                style={{
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.74rem',
                  color: 'var(--muted, #5a5047)',
                }}
              >
                {domScore ? `${domScore.passed}/${domScore.total} (${domScore.score_pct}%)` : `${domChallenges.length} challenges`}
              </span>
            </div>
          );
        })}
      </div>

      {/* Challenge Deck Selector */}
      <div
        className="sd-studio-layer-bar"
        role="tablist"
        aria-label="Select certification challenge"
        style={{ marginBottom: 0 }}
      >
        {exam.challenges.map((ch: CertPublicChallenge) => {
          const isSelected = ch.id === activeChallenge.id;
          const res = certResult?.challenge_results.find((r) => r.challenge_id === ch.id);
          return (
            <button
              key={ch.id}
              type="button"
              role="tab"
              aria-selected={isSelected}
              className={`sd-studio-layer-tab ${isSelected ? 'is-active' : ''}`}
              onClick={() => setSelectedChallengeId(ch.id)}
            >
              <span>{ch.id}</span>
              {res && (
                <span className="sd-studio-layer-count">{res.passed ? 'PASS' : 'FAIL'}</span>
              )}
            </button>
          );
        })}
      </div>

      {/* Active Challenge Card */}
      <EaxCard edge="dark" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            flexWrap: 'wrap',
            gap: '0.5rem',
          }}
        >
          <span
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.74rem',
              color: 'var(--rust, #9a4a22)',
              textTransform: 'uppercase',
            }}
          >
            {activeChallenge.id} · {activeChallenge.domain_label} · {activeChallenge.difficulty}
          </span>
          <StatusTag kind="reading">
            Required keys: {(checkMeta[activeChallenge.id]?.required_keys ?? []).join(', ')}
          </StatusTag>
        </div>

        <h4 style={{ margin: 0, fontFamily: 'var(--font-display, Georgia, serif)', fontSize: '1.15rem' }}>
          {activeChallenge.title}
        </h4>

        <p style={{ margin: 0, fontSize: '0.9rem', lineHeight: 1.5 }}>{activeChallenge.scenario}</p>

        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 260px), 1fr))',
            gap: '0.75rem',
          }}
        >
          <div
            style={{
              padding: '0.7rem',
              borderRadius: '6px',
              background: 'var(--page, #f3ede2)',
              border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 12%, transparent)',
            }}
          >
            <div className="sd-studio-inspector-kicker" style={{ marginBottom: '0.35rem' }}>
              FIXED CONTEXT
            </div>
            <pre
              style={{
                margin: 0,
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.74rem',
                overflowX: 'auto',
              }}
            >
              {JSON.stringify(activeChallenge.fixed_context, null, 2)}
            </pre>
          </div>

          <div
            style={{
              padding: '0.7rem',
              borderRadius: '6px',
              background: 'var(--page, #f3ede2)',
              border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 12%, transparent)',
              display: 'flex',
              flexDirection: 'column',
              gap: '0.45rem',
            }}
          >
            <div className="sd-studio-inspector-kicker">PASSING RUBRIC</div>
            <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.78rem' }}>
              {activeChallenge.rubric_summary}
            </div>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem', marginTop: 'auto' }}>
              {activeChallenge.presets.map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  className="sd-studio-btn"
                  onClick={() =>
                    setAnswerTextMap((prev) => ({
                      ...prev,
                      [activeChallenge.id]: JSON.stringify(preset.answer, null, 2),
                    }))
                  }
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.35rem' }}>
          <label
            htmlFor="cert-answer-editor"
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.72rem',
              color: 'var(--muted, #5a5047)',
            }}
          >
            EDITABLE JSON ANSWER ({activeChallenge.id})
          </label>
          <textarea
            id="cert-answer-editor"
            rows={7}
            value={answerTextMap[activeChallenge.id] ?? JSON.stringify(activeChallenge.initial_answer, null, 2)}
            onChange={(e) =>
              setAnswerTextMap((prev) => ({ ...prev, [activeChallenge.id]: e.target.value }))
            }
            style={{
              width: '100%',
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.82rem',
              padding: '0.6rem',
              borderRadius: '6px',
              border: '1px solid color-mix(in srgb, var(--ink, #2b2622) 24%, transparent)',
              background: 'var(--page, #f3ede2)',
              color: 'var(--ink, #2b2622)',
              resize: 'vertical',
            }}
          />
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="sd-studio-primary-btn"
            disabled={gradingExam}
            onClick={() => void handleGradeExam()}
          >
            {gradingExam ? 'Grading All 12 Challenges…' : 'Grade Exam (12 Challenges)'}
          </button>
          {certResult && (
            <button
              type="button"
              className="sd-studio-btn"
              onClick={handleDownloadTranscript}
            >
              Download SHA-256 Transcript JSON
            </button>
          )}
        </div>

        {certError && (
          <Banner kind="error" title="Exam Input Error">
            {certError}
          </Banner>
        )}
      </EaxCard>

      {/* 6-Domain Scorecard & Transcript Output */}
      {certResult && (
        <EaxCard edge="rust" style={{ padding: '1rem', display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '0.5rem',
            }}
          >
            <div>
              <div className="sd-studio-inspector-kicker">6-DOMAIN CERTIFICATION SCORECARD</div>
              <h4 style={{ margin: '0.2rem 0 0', fontFamily: 'var(--font-display, Georgia, serif)' }}>
                {certResult.tier} — {certResult.total_passed}/{certResult.total_challenges} ({certResult.score_pct}%)
              </h4>
            </div>
            <StatusTag kind={certResult.passed ? 'public' : 'proposal'}>
              Pass threshold: {certResult.passing_score_pct}% · {(certResult.source ?? 'static').toUpperCase()}
            </StatusTag>
          </div>

          <BarChart
            title="Score by Staff AI Engineering Domain"
            subtitle={`Candidate: ${certResult.candidate_name} · Elapsed: ${formatTimer(certResult.elapsed_sec)}`}
            bars={domainBarData}
            max={100}
            unit="%"
            axisTitle="Domain Score (%)"
          />

          <div
            style={{
              padding: '0.65rem 0.8rem',
              borderRadius: '6px',
              background: 'var(--page, #f3ede2)',
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.75rem',
              overflowWrap: 'anywhere',
            }}
          >
            <strong>Web Crypto SHA-256 Transcript Digest:</strong>{' '}
            <code>{certResult.transcript_sha256}</code>
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 260px), 1fr))',
              gap: '0.5rem',
            }}
          >
            {certResult.challenge_results.map((cr) => (
              <div
                key={cr.challenge_id}
                style={{
                  padding: '0.5rem 0.65rem',
                  borderRadius: '6px',
                  background: 'var(--page, #f3ede2)',
                  borderLeft: `3px solid ${cr.passed ? 'var(--rust, #9a4a22)' : 'var(--hold, #8b2e1f)'}`,
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.72rem',
                  overflowWrap: 'anywhere',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <strong>{cr.challenge_id}</strong>
                  <span>{cr.passed ? 'PASS' : 'FAIL'}</span>
                </div>
                <div style={{ color: 'var(--muted, #5a5047)', marginTop: '0.15rem' }}>
                  {cr.detail}
                </div>
              </div>
            ))}
          </div>
        </EaxCard>
      )}
    </div>
  ) : null;

  return (
    <EaxPage className="sd-studio-atlas-page">
      <EaxHero
        kicker="PRACTICAL ASSESSMENT · P1 WAR-ROOM & STAFF CERTIFICATION"
        title={['Patch live SEV-1 incidents and', 'prove Staff AI systems judgment.']}
        sub={`8 deterministic production incident drills and a timed 12-challenge practical exam across 6 domains. Runtime: ${runtimeMode === 'live_python_backend' ? 'Live Python backend (/api/war-room/grade & /api/cert/grade)' : 'Static browser Web Crypto SHA-256 parity evaluator'}.`}
      />

      <div className="sd-studio-stat-wrap">
        <StatStrip
          label="War-Room and Certification summary"
          items={[
            {
              label: 'P1 War-Room Drills',
              value: `${incidentsPassedCount}/${incidents.length} session`,
              tag: <StatusTag kind="public">SEV-1 & SEV-2</StatusTag>,
            },
            {
              label: 'Certification Deck',
              value: `${exam.total_challenges} challenges`,
              tag: <StatusTag kind="reading">{exam.domains.length} domains</StatusTag>,
            },
            {
              label: 'Passing Bar',
              value: `${exam.passing_score_pct}%`,
              tag: <StatusTag kind="public">{Math.round(exam.time_limit_sec / 60)} min limit</StatusTag>,
            },
            {
              label: 'Attestation',
              value: 'SHA-256',
              tag: <StatusTag kind="public">Web Crypto Transcript</StatusTag>,
            },
          ]}
        />
      </div>

      <EaxSection
        icon="shieldTick"
        title="Incident Command & Certification Deck"
        tone="rust"
        tags={
          <EaxTags>
            <EaxTag tone="rust">8 P1 Drills</EaxTag>
            <EaxTag tone="muted">12 Exam Challenges</EaxTag>
          </EaxTags>
        }
      >
        <Tabs
          label="War-Room and Certification views"
          value={activeTab}
          onChange={setActiveTab}
          tabs={[
            {
              id: 'war-room',
              label: `P1 Incident War-Room (${incidents.length})`,
              content: warRoomPanel,
            },
            {
              id: 'certification',
              label: `Staff Certification Exam (${exam.total_challenges})`,
              content: certPanel,
            },
          ]}
        />
      </EaxSection>
    </EaxPage>
  );
}
