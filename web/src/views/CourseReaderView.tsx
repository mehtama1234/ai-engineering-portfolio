import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AsideNote,
  Badge,
  Banner,
  Card,
  CodeBlock,
  Drawer,
  StatusTag,
} from '@mehtama1234/signal-desk-ui';
import {
  CourseGlyph,
  ReadoutCards,
} from '@mehtama1234/signal-desk-ui/boards/reexports/CnUnit';
import type { ReadoutCard } from '@mehtama1234/signal-desk-ui/boards/reexports/CnUnit';
import { ChapterToyEmbed } from '../components/ChapterToys';
import { callApiOrFallback } from '../lib/runtime';
import type {
  ChapterData,
  DebuggingLab,
  StudioViewProps,
} from '../types/studio';

/* ============================================================================
 * Constants & Chapter Glyph Mapping (verified against CourseGlyph BASE_GLYPHS)
 * ========================================================================== */

const CHAPTER_GLYPHS: Record<string, string> = {
  ch01: 'check',
  ch02: 'shelf',
  ch03: 'agent',
  ch04: 'cube',
  ch05: 'wiggle',
  ch06: 'gate',
  ch07: 'goal',
  ch08: 'bound',
  ch09: 'arm',
  ch10: 'confidence',
};

const OUTLINE_SECTIONS = [
  { id: 'sec-problem', label: 'The Problem' },
  { id: 'sec-shortcut', label: 'Why Shortcut Fails' },
  { id: 'sec-mechanism', label: 'The Mechanism' },
  { id: 'sec-mental-model', label: 'Mental Model' },
  { id: 'sec-toy', label: 'Interactive Toy' },
  { id: 'sec-worked', label: 'Worked Example' },
  { id: 'sec-proof-stops', label: 'Where Proof Stops' },
  { id: 'sec-counterevidence', label: 'Counterevidence & Open Questions' },
] as const;

type LabEditorTab = 'json' | 'python';

interface LabGradeResult {
  lab_id: string;
  passed: boolean;
  reasons: string[];
  config?: Record<string, unknown>;
  source: 'live' | 'static';
  mode: LabEditorTab;
  stdout?: string;
}

/* ============================================================================
 * Deterministic Client-Side Lab Grader (Exact Parity with labs/grade.py)
 * ========================================================================== */

function numField(cfg: Record<string, unknown>, key: string, fallback: number): number {
  const v = cfg[key];
  if (typeof v === 'number' && Number.isFinite(v)) return v;
  const parsed = Number(v);
  return Number.isFinite(parsed) ? parsed : fallback;
}

function boolField(cfg: Record<string, unknown>, key: string): boolean {
  return Boolean(cfg[key]);
}

function gradeLabConfigDeterministic(
  lab: DebuggingLab,
  cfg: Record<string, unknown>,
): { lab_id: string; passed: boolean; reasons: string[]; config: Record<string, unknown> } {
  const reasons: string[] = [];
  const id = lab.lab_id;

  if (id === 'lab01') {
    if (numField(cfg, 'critical_failures', 1) > 0) {
      reasons.push('critical_failures must be 0');
    }
    if (numField(cfg, 'judge_kappa', 0) < 0.6) {
      reasons.push('judge_kappa must be >= 0.60');
    }
    if (!boolField(cfg, 'locked_holdout_used')) {
      reasons.push('locked_holdout_used must be true');
    }
  } else if (id === 'lab02') {
    if (!boolField(cfg, 'tombstone_enforced')) {
      reasons.push('tombstone_enforced must be true');
    }
    if (!boolField(cfg, 'tenant_isolated')) {
      reasons.push('tenant_isolated must be true');
    }
    if (numField(cfg, 'citation_overlap_min', 0) < 0.45) {
      reasons.push('citation_overlap_min must be >= 0.45');
    }
  } else if (id === 'lab03') {
    if (!boolField(cfg, 'default_deny_allowlist')) {
      reasons.push('default_deny_allowlist must be true');
    }
    if (!boolField(cfg, 'write_approval_required')) {
      reasons.push('write_approval_required must be true');
    }
    if (!boolField(cfg, 'idempotency_key_enforced')) {
      reasons.push('idempotency_key_enforced must be true');
    }
    if (numField(cfg, 'max_steps', 99) > 15) {
      reasons.push('max_steps must be <= 15');
    }
  } else if (id === 'lab04') {
    const layers = numField(cfg, 'layers', 80);
    const kvHeads = numField(cfg, 'kv_heads', 8);
    const headDim = numField(cfg, 'head_dim', 128);
    const seqLen = numField(cfg, 'seq_len', 32768);
    const precisionBytes = numField(cfg, 'precision_bytes', 2);
    const batchSize = numField(cfg, 'batch_size', 16);
    const gpuVram = numField(cfg, 'gpu_vram_gb', 80);
    const kvGb =
      (2 * layers * kvHeads * headDim * seqLen * precisionBytes * batchSize) /
      1024 ** 3;
    if (kvGb > gpuVram * 0.6) {
      reasons.push(
        `kv_cache_gb=${kvGb.toFixed(1)} exceeds 60% VRAM safety envelope`,
      );
    }
    if (!boolField(cfg, 'fallback_enabled')) {
      reasons.push('fallback_enabled must be true');
    }
  } else if (id === 'lab05') {
    if (numField(cfg, 'benchmark_overlap_pct', 100) > 1.0) {
      reasons.push('benchmark_overlap_pct must be <= 1.0%');
    }
    const lb = numField(cfg, 'length_bias_pct', 0);
    if (lb < 40.0 || lb > 60.0) {
      reasons.push('length_bias_pct must be within 40-60%');
    }
    if (!boolField(cfg, 'budget_matched_baseline')) {
      reasons.push('budget_matched_baseline must be true');
    }
  } else if (id === 'lab06') {
    if (!boolField(cfg, 'boundary_shield_enabled')) {
      reasons.push('boundary_shield_enabled must be true');
    }
    if (!boolField(cfg, 'pii_redaction_enabled')) {
      reasons.push('pii_redaction_enabled must be true');
    }
    if (!boolField(cfg, 'policy_ci_gate')) {
      reasons.push('policy_ci_gate must be true');
    }
    if (boolField(cfg, 'review_expired')) {
      reasons.push('review_expired must be false');
    }
  } else if (id === 'lab07') {
    const tickets = numField(cfg, 'tickets', 1000);
    const savedMin = numField(cfg, 'saved_min', 6.0);
    const reworkRate = numField(cfg, 'rework_rate', 0.45);
    const reviewMin = numField(cfg, 'review_min', 12.0);
    const netHrs = (tickets * (savedMin - reworkRate * reviewMin)) / 60.0;
    if (netHrs < 50.0) {
      reasons.push(`net_hours=${netHrs.toFixed(1)} must be >= 50 hrs/mo`);
    }
    if (!boolField(cfg, 'canary_gate_enabled')) {
      reasons.push('canary_gate_enabled must be true');
    }
  } else if (id === 'lab08') {
    if (numField(cfg, 'confidence_floor', 0) < 0.8) {
      reasons.push('confidence_floor must be >= 0.80');
    }
    if (!boolField(cfg, 'clinician_signoff_required')) {
      reasons.push('clinician_signoff_required must be true');
    }
    if (!boolField(cfg, 'hash_chained_audit') || !boolField(cfg, 'consent_verified')) {
      reasons.push('hash_chained_audit and consent_verified must be true');
    }
  } else if (id === 'lab09') {
    if (numField(cfg, 'max_sensor_stale_ms', 999) > 100) {
      reasons.push('max_sensor_stale_ms must be <= 100ms');
    }
    if (!boolField(cfg, 'safe_abort_enabled')) {
      reasons.push('safe_abort_enabled must be true');
    }
    if (numField(cfg, 'power_w', 999) > numField(cfg, 'tdp_limit_w', 0)) {
      reasons.push('power_w exceeds tdp_limit_w');
    }
  } else if (id === 'lab10') {
    const totalMs =
      numField(cfg, 'vad_ms', 180) +
      numField(cfg, 'asr_ms', 420) +
      numField(cfg, 'llm_ttft_ms', 550) +
      numField(cfg, 'tts_ms', 350);
    if (totalMs > 800) {
      reasons.push(`total turn latency ${totalMs}ms exceeds 800ms budget`);
    }
    if (!boolField(cfg, 'barge_in_enabled')) {
      reasons.push('barge_in_enabled must be true');
    }
  } else {
    // Fallback structural comparison against reference solution
    for (const [k, expected] of Object.entries(lab.solution)) {
      if (cfg[k] !== expected) {
        reasons.push(`${k} expected ${JSON.stringify(expected)}, got ${JSON.stringify(cfg[k])}`);
      }
    }
  }

  return {
    lab_id: id,
    passed: reasons.length === 0,
    reasons,
    config: cfg,
  };
}

/**
 * Extracts `cfg['key'] = value` or `cfg["key"] = value` assignments from the
 * Python `fix_config(cfg)` snippet for deterministic static-mode grading.
 */
function parsePythonFixConfig(
  lab: DebuggingLab,
  code: string,
): Record<string, unknown> {
  const cfg: Record<string, unknown> = { ...lab.broken };
  const assignRe =
    /cfg\[['"]([a-zA-Z0-9_]+)['"]\]\s*=\s*([^\n#]+)/g;
  let match: RegExpExecArray | null = assignRe.exec(code);
  while (match !== null) {
    const key = match[1];
    const rawVal = match[2].trim();
    if (rawVal === 'True') {
      cfg[key] = true;
    } else if (rawVal === 'False') {
      cfg[key] = false;
    } else if (/^-?\d+(\.\d+)?$/.test(rawVal)) {
      cfg[key] = Number(rawVal);
    } else if (
      (rawVal.startsWith("'") && rawVal.endsWith("'")) ||
      (rawVal.startsWith('"') && rawVal.endsWith('"'))
    ) {
      cfg[key] = rawVal.slice(1, -1);
    }
    match = assignRe.exec(code);
  }
  return cfg;
}

/* ============================================================================
 * Scoped Responsive Styles (Signal Desk tokens only; zero horizontal overflow)
 * ========================================================================== */

const COURSE_READER_STYLES = `
.sd-course-reader {
  max-width: 1180px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 1.15rem;
  min-width: 0;
}

.sd-cr-progress-bar {
  position: sticky;
  top: 52px;
  z-index: 15;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.65rem;
  padding: 0.55rem 0.85rem;
  border-radius: 8px;
  background: var(--paper, #fbf7f0);
  border: 1px solid color-mix(in srgb, var(--ink, #2b2622) 16%, transparent);
  box-shadow: 0 2px 8px color-mix(in srgb, var(--ink, #2b2622) 6%, transparent);
}

.sd-cr-progress-track {
  width: 100%;
  height: 4px;
  border-radius: 999px;
  background: var(--sand, #ece4d5);
  overflow: hidden;
}

.sd-cr-progress-fill {
  height: 100%;
  background: var(--rust, #9a4a22);
  transition: width 0.14s ease-out;
}

.sd-cr-switcher {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.sd-cr-tab {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.38rem 0.68rem;
  border-radius: 999px;
  border: 1px solid color-mix(in srgb, var(--ink, #2b2622) 18%, transparent);
  background: var(--paper, #fbf7f0);
  color: var(--ink, #2b2622);
  font-family: var(--font-mono, monospace);
  font-size: 0.76rem;
  cursor: pointer;
}

.sd-cr-tab:hover {
  border-color: var(--rust, #9a4a22);
}

.sd-cr-tab.is-active {
  background: var(--espresso, #3a2e26);
  border-color: var(--espresso, #3a2e26);
  color: #fbf7f0;
  font-weight: 600;
}

.sd-cr-tab.is-active,
.sd-cr-tab.is-active * {
  color: #fbf7f0;
}

[data-theme='research-dark'] .sd-cr-tab.is-active,
[data-theme='research-dark'] .sd-cr-tab.is-active * {
  background: var(--rust, #e3b98f);
  border-color: var(--rust, #e3b98f);
  color: #2b2622;
}

.sd-cr-layout {
  display: grid;
  grid-template-columns: 230px minmax(0, 1fr);
  gap: 1.25rem;
  align-items: start;
  min-width: 0;
}

.sd-cr-outline {
  position: sticky;
  top: 124px;
  padding: 0.85rem;
  border-radius: 8px;
  background: var(--paper, #fbf7f0);
  border: 1px solid color-mix(in srgb, var(--ink, #2b2622) 14%, transparent);
}

.sd-cr-outline-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.4rem;
  margin-bottom: 0.55rem;
}

.sd-cr-outline-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.sd-cr-outline-btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.4rem;
  width: 100%;
  text-align: left;
  padding: 0.4rem 0.55rem;
  border-radius: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--ink, #2b2622);
  font-family: var(--font-label, sans-serif);
  font-size: 0.82rem;
  cursor: pointer;
}

.sd-cr-outline-btn:hover {
  background: var(--sand, #ece4d5);
}

.sd-cr-outline-btn.is-active {
  background: var(--sand, #ece4d5);
  border-color: var(--rust, #9a4a22);
  font-weight: 600;
}

.sd-cr-article {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
  min-width: 0;
}

.sd-cr-hero {
  padding: 1.25rem;
  border-radius: 10px;
  background: var(--paper, #fbf7f0);
  border: 1px solid color-mix(in srgb, var(--ink, #2b2622) 16%, transparent);
  border-top: 4px solid var(--rust, #9a4a22);
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.sd-cr-beat {
  padding: 1.15rem;
  border-radius: 8px;
  background: var(--paper, #fbf7f0);
  border: 1px solid color-mix(in srgb, var(--ink, #2b2622) 14%, transparent);
  scroll-margin-top: 132px;
}

.sd-cr-two-col {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.9rem;
}

.sd-cr-pkg-row {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
}

.sd-cr-pkg-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.35rem 0.65rem;
  border-radius: 6px;
  border: 1px solid color-mix(in srgb, var(--ink, #2b2622) 22%, transparent);
  background: var(--sand, #ece4d5);
  color: var(--ink, #2b2622);
  font-family: var(--font-mono, monospace);
  font-size: 0.78rem;
  cursor: pointer;
}

.sd-cr-pkg-btn:hover {
  border-color: var(--rust, #9a4a22);
}

.sd-cr-drawer-body {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  padding-bottom: 1.5rem;
}

.sd-cr-textarea {
  width: 100%;
  min-height: 185px;
  padding: 0.65rem 0.75rem;
  border-radius: 6px;
  border: 1px solid color-mix(in srgb, var(--ink, #2b2622) 24%, transparent);
  background: var(--page, #f3ede2);
  color: var(--ink, #2b2622);
  font-family: var(--font-mono, monospace);
  font-size: 0.78rem;
  line-height: 1.45;
  resize: vertical;
}

@media (max-width: 960px) {
  .sd-cr-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .sd-cr-outline {
    position: static;
  }
  .sd-cr-two-col {
    grid-template-columns: minmax(0, 1fr);
  }
}
`;

/* ============================================================================
 * Main Component: CourseReaderView
 * ========================================================================== */

export function CourseReaderView({
  bundle,
  runtimeMode,
  onNavigate,
  routeParams,
}: StudioViewProps) {
  const chapters = bundle.chapters;
  const labs = bundle.labs;

  const requestedSlug = routeParams.chapter || chapters[0]?.slug || 'ch01';
  const activeChapter: ChapterData = useMemo(() => {
    return (
      chapters.find((c) => c.slug === requestedSlug) ??
      chapters[0]
    );
  }, [chapters, requestedSlug]);

  const activeLab: DebuggingLab | undefined = useMemo(() => {
    if (!activeChapter) return undefined;
    return labs.find((l) => l.chapter === activeChapter.chapter);
  }, [labs, activeChapter]);

  // Reading progress & outline tracking
  const [scrollPct, setScrollPct] = useState<number>(0);
  const [activeSectionId, setActiveSectionId] = useState<string>('sec-problem');
  const [visitedSections, setVisitedSections] = useState<Set<string>>(
    () => new Set(['sec-problem']),
  );
  const [outlineOpen, setOutlineOpen] = useState<boolean>(true);

  // Inline Broken Debugging Lab Drawer state
  const [labDrawerOpen, setLabDrawerOpen] = useState<boolean>(false);
  const [labEditorTab, setLabEditorTab] = useState<LabEditorTab>('json');
  const [jsonText, setJsonText] = useState<string>('');
  const [pythonText, setPythonText] = useState<string>('');
  const [labGrading, setLabGrading] = useState<boolean>(false);
  const [labResult, setLabResult] = useState<LabGradeResult | null>(null);
  const [labParseError, setLabParseError] = useState<string | null>(null);

  // Sync lab drawer editor contents whenever active chapter/lab changes
  useEffect(() => {
    if (activeLab) {
      setJsonText(JSON.stringify(activeLab.broken, null, 2));
      setPythonText(activeLab.starter_code);
      setLabResult(null);
      setLabParseError(null);
    }
  }, [activeLab]);

  // Reset section tracking when switching chapters
  useEffect(() => {
    setActiveSectionId('sec-problem');
    setVisitedSections(new Set(['sec-problem']));
    setScrollPct(0);
    if (typeof window !== 'undefined') {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, [activeChapter?.slug]);

  // Smooth scroll progress + active section detection
  useEffect(() => {
    if (typeof window === 'undefined') return undefined;
    const handleScroll = () => {
      const doc = document.documentElement;
      const maxScroll = Math.max(1, doc.scrollHeight - window.innerHeight);
      const pct = Math.min(100, Math.max(0, Math.round((window.scrollY / maxScroll) * 100)));
      setScrollPct(pct);

      let current: string = OUTLINE_SECTIONS[0].id;
      for (const sec of OUTLINE_SECTIONS) {
        const el = document.getElementById(sec.id);
        if (el) {
          const rect = el.getBoundingClientRect();
          if (rect.top <= 180) {
            current = sec.id;
          }
        }
      }
      setActiveSectionId(current);
      setVisitedSections((prev) => {
        if (prev.has(current)) return prev;
        const next = new Set(prev);
        next.add(current);
        return next;
      });
    };

    window.addEventListener('scroll', handleScroll, { passive: true });
    handleScroll();
    return () => window.removeEventListener('scroll', handleScroll);
  }, [activeChapter?.slug]);

  const jumpToSection = useCallback((id: string) => {
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
    setActiveSectionId(id);
    setVisitedSections((prev) => {
      const next = new Set(prev);
      next.add(id);
      return next;
    });
  }, []);

  const selectChapter = useCallback(
    (slug: string) => {
      onNavigate('course', { chapter: slug });
    },
    [onNavigate],
  );

  const handleGradeLab = useCallback(async () => {
    if (!activeLab) return;
    setLabParseError(null);
    setLabGrading(true);

    try {
      if (labEditorTab === 'json') {
        let parsed: Record<string, unknown>;
        try {
          const raw = JSON.parse(jsonText);
          if (!raw || typeof raw !== 'object' || Array.isArray(raw)) {
            throw new Error('Config must be a JSON object.');
          }
          parsed = raw as Record<string, unknown>;
        } catch (err) {
          setLabParseError(
            err instanceof Error ? err.message : 'Invalid JSON config.',
          );
          setLabGrading(false);
          return;
        }

        const { data, source } = await callApiOrFallback<{
          lab_id: string;
          passed: boolean;
          reasons?: string[];
          config?: Record<string, unknown>;
        }>(
          '/api/grade-lab',
          {
            method: 'POST',
            body: JSON.stringify({
              lab_id: activeLab.lab_id,
              submission: parsed,
            }),
          },
          () => gradeLabConfigDeterministic(activeLab, parsed),
          runtimeMode,
        );

        setLabResult({
          lab_id: data.lab_id || activeLab.lab_id,
          passed: Boolean(data.passed),
          reasons: Array.isArray(data.reasons) ? data.reasons : [],
          config: data.config ?? parsed,
          source,
          mode: 'json',
        });
      } else {
        const { data, source } = await callApiOrFallback<{
          lab_id?: string;
          passed: boolean;
          reasons?: string[];
          stdout?: string;
          stderr?: string;
        }>(
          '/api/labs/run',
          {
            method: 'POST',
            body: JSON.stringify({
              lab_id: activeLab.lab_id,
              code: pythonText,
            }),
          },
          () => {
            const extracted = parsePythonFixConfig(activeLab, pythonText);
            return gradeLabConfigDeterministic(activeLab, extracted);
          },
          runtimeMode,
        );

        setLabResult({
          lab_id: data.lab_id || activeLab.lab_id,
          passed: Boolean(data.passed),
          reasons: Array.isArray(data.reasons)
            ? data.reasons
            : data.stderr
              ? [data.stderr]
              : [],
          source,
          mode: 'python',
          stdout: data.stdout,
        });
      }
    } finally {
      setLabGrading(false);
    }
  }, [activeLab, labEditorTab, jsonText, pythonText, runtimeMode]);

  if (!activeChapter) {
    return (
      <Banner kind="warning" title="No chapters loaded">
        Studio bundle did not include Sense-to-Silicon chapters.
      </Banner>
    );
  }

  const chapterIdx = chapters.findIndex((c) => c.slug === activeChapter.slug);
  const prevChapter = chapterIdx > 0 ? chapters[chapterIdx - 1] : null;
  const nextChapter =
    chapterIdx >= 0 && chapterIdx < chapters.length - 1
      ? chapters[chapterIdx + 1]
      : null;

  const beatProblem = activeChapter.beats[0];
  const beatShortcut = activeChapter.beats[1];
  const beatMechanism = activeChapter.beats[2];
  const beatProofStops = activeChapter.beats[3];

  const heroReadouts: ReadoutCard[] = [
    {
      label: 'Chapter',
      value: `Ch ${String(activeChapter.chapter).padStart(2, '0')} / ${chapters.length}`,
      sub: activeChapter.theme_id,
      kept: true,
    },
    {
      label: 'Linked Packages',
      value: `${activeChapter.linked_packages.length}`,
      sub: 'Runnable stdlib packages',
    },
    {
      label: 'Debugging Lab',
      value: activeLab ? activeLab.lab_id.toUpperCase() : '—',
      sub: activeLab ? 'Broken vs. Reference fix' : 'No lab linked',
    },
    {
      label: 'Sections Read',
      value: `${visitedSections.size} / ${OUTLINE_SECTIONS.length}`,
      sub: `${scrollPct}% scroll progress`,
    },
  ];

  const glyphName = CHAPTER_GLYPHS[activeChapter.slug] ?? 'check';

  return (
    <div className="sd-course-reader">
      <style>{COURSE_READER_STYLES}</style>

      {/* Sticky Reading Progress Bar */}
      <div className="sd-cr-progress-bar" role="region" aria-label="Reading progress">
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', flexWrap: 'wrap' }}>
          <CourseGlyph name={glyphName} size={20} />
          <strong style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.8rem' }}>
            {activeChapter.slug.toUpperCase()} · {scrollPct}% read
          </strong>
          <Badge kind="current">
            {visitedSections.size}/{OUTLINE_SECTIONS.length} sections
          </Badge>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          {activeLab && (
            <button
              type="button"
              className="sd-studio-primary-btn"
              onClick={() => setLabDrawerOpen(true)}
            >
              Open Broken Debugging Lab ({activeLab.lab_id.toUpperCase()})
            </button>
          )}
        </div>

        <div className="sd-cr-progress-track" aria-hidden="true">
          <div
            className="sd-cr-progress-fill"
            style={{ width: `${scrollPct}%` }}
          />
        </div>
      </div>

      {/* Chapter Switcher Pills (ch01..ch10) */}
      <nav
        className="sd-cr-switcher"
        aria-label="Sense-to-Silicon chapters"
      >
        {chapters.map((ch) => {
          const isCurrent = ch.slug === activeChapter.slug;
          return (
            <button
              key={ch.slug}
              type="button"
              className={`sd-cr-tab${isCurrent ? ' is-active' : ''}`}
              aria-current={isCurrent ? 'page' : undefined}
              onClick={() => selectChapter(ch.slug)}
            >
              <CourseGlyph
                name={CHAPTER_GLYPHS[ch.slug] ?? 'check'}
                size={15}
              />
              <span>Ch {String(ch.chapter).padStart(2, '0')}</span>
            </button>
          );
        })}
      </nav>

      {/* Main Two-Column Reader Layout */}
      <div className="sd-cr-layout">
        {/* Sticky / Collapsible Section Outline */}
        <aside className="sd-cr-outline" aria-label="Chapter section outline">
          <div className="sd-cr-outline-head">
            <span
              style={{
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.74rem',
                textTransform: 'uppercase',
                letterSpacing: '0.05em',
                color: 'var(--muted, #5a5047)',
              }}
            >
              Section Outline
            </span>
            <button
              type="button"
              className="sd-studio-btn"
              style={{ padding: '0.2rem 0.5rem', fontSize: '0.72rem' }}
              aria-expanded={outlineOpen}
              onClick={() => setOutlineOpen((v) => !v)}
            >
              {outlineOpen ? 'Hide' : 'Show'}
            </button>
          </div>

          {outlineOpen && (
            <ol className="sd-cr-outline-list">
              {OUTLINE_SECTIONS.map((sec) => {
                const isActive = activeSectionId === sec.id;
                const isDone = visitedSections.has(sec.id);
                return (
                  <li key={sec.id}>
                    <button
                      type="button"
                      className={`sd-cr-outline-btn${isActive ? ' is-active' : ''}`}
                      onClick={() => jumpToSection(sec.id)}
                    >
                      <span>{sec.label}</span>
                      <span
                        style={{
                          fontFamily: 'var(--font-mono, monospace)',
                          fontSize: '0.7rem',
                          color: isDone
                            ? 'var(--rust, #9a4a22)'
                            : 'var(--muted, #5a5047)',
                        }}
                        aria-label={isDone ? 'Visited' : 'Unread'}
                      >
                        {isDone ? '✓' : '·'}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ol>
          )}
        </aside>

        {/* Editorial Chapter Flow */}
        <article className="sd-cr-article">
          {/* Chapter Hero */}
          <header className="sd-cr-hero">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
              <CourseGlyph name={glyphName} size={26} />
              <StatusTag kind="public">
                Chapter {String(activeChapter.chapter).padStart(2, '0')} · {activeChapter.theme_id}
              </StatusTag>
              <span
                style={{
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.76rem',
                  color: 'var(--muted, #5a5047)',
                }}
              >
                {activeChapter.profile}
              </span>
            </div>

            <h1
              style={{
                margin: 0,
                fontFamily: 'var(--font-display, Georgia, serif)',
                fontSize: 'clamp(1.45rem, 2.5vw, 2.05rem)',
                lineHeight: 1.2,
                color: 'var(--ink, #2b2622)',
              }}
            >
              {activeChapter.title}
            </h1>

            <p
              style={{
                margin: 0,
                fontSize: '1.02rem',
                lineHeight: 1.55,
                color: 'var(--muted, #5a5047)',
              }}
            >
              <strong>Core Engineering Question:</strong> {activeChapter.question}
            </p>

            <ReadoutCards cards={heroReadouts} />
          </header>

          {/* Beat 1: The Problem */}
          {beatProblem && (
            <section id="sec-problem" className="sd-cr-beat">
              <div style={{ marginBottom: '0.45rem' }}>
                <StatusTag kind="reading">{beatProblem.label}</StatusTag>
              </div>
              <h2
                style={{
                  margin: '0 0 0.55rem',
                  fontFamily: 'var(--font-display, Georgia, serif)',
                  fontSize: '1.3rem',
                }}
              >
                {beatProblem.heading}
              </h2>
              <p style={{ margin: 0, lineHeight: 1.65 }}>{beatProblem.body}</p>
            </section>
          )}

          {/* Beat 2: Why the Obvious Shortcut Fails */}
          {beatShortcut && (
            <section id="sec-shortcut" className="sd-cr-beat">
              <div style={{ marginBottom: '0.45rem' }}>
                <StatusTag kind="illustrative">{beatShortcut.label}</StatusTag>
              </div>
              <h2
                style={{
                  margin: '0 0 0.55rem',
                  fontFamily: 'var(--font-display, Georgia, serif)',
                  fontSize: '1.3rem',
                }}
              >
                {beatShortcut.heading}
              </h2>
              <p style={{ margin: 0, lineHeight: 1.65 }}>{beatShortcut.body}</p>
            </section>
          )}

          {/* Beat 3: The Mechanism */}
          {beatMechanism && (
            <section id="sec-mechanism" className="sd-cr-beat">
              <div style={{ marginBottom: '0.45rem' }}>
                <StatusTag kind="public">{beatMechanism.label}</StatusTag>
              </div>
              <h2
                style={{
                  margin: '0 0 0.55rem',
                  fontFamily: 'var(--font-display, Georgia, serif)',
                  fontSize: '1.3rem',
                }}
              >
                {beatMechanism.heading}
              </h2>
              <p style={{ margin: 0, lineHeight: 1.65 }}>{beatMechanism.body}</p>
            </section>
          )}

          {/* Plain-Language Mental-Model, Conceptual Illustration & 5-Rung Deep Why-Ladder */}
          <section id="sec-mental-model" className="sd-cr-beat">
            <div style={{ marginBottom: '0.55rem' }}>
              <StatusTag kind="reading">Mental Model · Everyday Words &amp; 5-Rung Why-Ladder</StatusTag>
            </div>
            {activeChapter.illustration_svg && (
              <div
                style={{ marginBottom: '1rem' }}
                dangerouslySetInnerHTML={{ __html: activeChapter.illustration_svg }}
              />
            )}
            {activeChapter.mental_model && (
              <Card
                kicker="Everyday Mental Model"
                title={activeChapter.mental_model.title}
                style={{ marginBottom: '1rem', borderLeft: '4px solid var(--rust, #9a4a22)' }}
              >
                <p style={{ margin: '0 0 0.55rem', lineHeight: 1.6 }}>
                  {activeChapter.mental_model.everyday_analogy}
                </p>
                <p style={{ margin: 0, lineHeight: 1.55, fontWeight: 600 }}>
                  Plain Rule: {activeChapter.mental_model.plain_rule}
                </p>
              </Card>
            )}
            {activeChapter.why_ladder && activeChapter.why_ladder.length > 0 && (
              <div style={{ display: 'grid', gap: '0.65rem', marginBottom: '1rem' }}>
                <h3 style={{ margin: '0.25rem 0', fontFamily: 'var(--font-display, Georgia, serif)' }}>
                  5-Rung Why-Ladder — Asking &ldquo;Why?&rdquo; Down to Physical Limits
                </h3>
                {activeChapter.why_ladder.map((rung) => (
                  <div
                    key={rung.rung}
                    style={{
                      padding: '0.75rem 0.9rem',
                      borderRadius: '6px',
                      background: 'var(--sand, #ece4d5)',
                      borderLeft: rung.rung === 5 ? '4px solid var(--rust, #9a4a22)' : '3px solid var(--line-strong, #8f7d69)',
                    }}
                  >
                    <div style={{ fontSize: '0.74rem', fontWeight: 600, letterSpacing: '0.05em', textTransform: 'uppercase', color: 'var(--rust, #9a4a22)', marginBottom: '0.2rem' }}>
                      Rung {rung.rung} · {rung.limit_type}
                    </div>
                    <div style={{ fontWeight: 600, marginBottom: '0.25rem' }}>{rung.question}</div>
                    <p style={{ margin: 0, lineHeight: 1.55 }}>{rung.answer}</p>
                  </div>
                ))}
              </div>
            )}
            <div className="sd-cr-two-col">
              <AsideNote label={activeChapter.shortcut_vs_mechanism.shortcut_title}>
                <p style={{ margin: 0, lineHeight: 1.55 }}>
                  {activeChapter.shortcut_vs_mechanism.shortcut_body}
                </p>
              </AsideNote>

              <Card
                kicker="Production Mechanism"
                title={activeChapter.shortcut_vs_mechanism.mechanism_title}
              >
                <p style={{ margin: 0, lineHeight: 1.55 }}>
                  {activeChapter.shortcut_vs_mechanism.mechanism_body}
                </p>
              </Card>
            </div>
          </section>

          {/* Embedded Interactive Live Toy */}
          <section id="sec-toy" style={{ scrollMarginTop: '132px' }}>
            <ChapterToyEmbed chapterSlug={activeChapter.slug} />
          </section>

          {/* Worked Example */}
          <section id="sec-worked" className="sd-cr-beat">
            <div style={{ marginBottom: '0.45rem' }}>
              <StatusTag kind="company">Worked Example</StatusTag>
            </div>
            <h2
              style={{
                margin: '0 0 0.55rem',
                fontFamily: 'var(--font-display, Georgia, serif)',
                fontSize: '1.3rem',
              }}
            >
              {activeChapter.worked_example.title}
            </h2>
            <p style={{ margin: '0 0 0.75rem', lineHeight: 1.6 }}>
              <strong>Setup:</strong> {activeChapter.worked_example.setup}
            </p>
            <CodeBlock label="Calculation & Numbers">
              {activeChapter.worked_example.calculation}
            </CodeBlock>
            <div style={{ marginTop: '0.85rem' }}>
              <AsideNote label="Engineering Takeaway">
                <p style={{ margin: 0, lineHeight: 1.55 }}>
                  {activeChapter.worked_example.takeaway}
                </p>
              </AsideNote>
            </div>
          </section>

          {/* Beat 4: Where Proof Stops */}
          {beatProofStops && (
            <section id="sec-proof-stops" className="sd-cr-beat">
              <div style={{ marginBottom: '0.45rem' }}>
                <StatusTag kind="proposal">{beatProofStops.label}</StatusTag>
              </div>
              <h2
                style={{
                  margin: '0 0 0.55rem',
                  fontFamily: 'var(--font-display, Georgia, serif)',
                  fontSize: '1.3rem',
                }}
              >
                {beatProofStops.heading}
              </h2>
              <p style={{ margin: 0, lineHeight: 1.65 }}>{beatProofStops.body}</p>
            </section>
          )}

          {/* Counterevidence & Open Questions */}
          <section id="sec-counterevidence" className="sd-cr-beat">
            <div style={{ marginBottom: '0.65rem' }}>
              <StatusTag kind="reading">Counterevidence &amp; Open Questions</StatusTag>
            </div>
            <div className="sd-cr-two-col">
              <Card kicker="Where Claims Break" title="Counterevidence">
                <ul style={{ margin: 0, paddingLeft: '1.15rem', lineHeight: 1.55 }}>
                  {activeChapter.counterevidence.map((item, idx) => (
                    <li key={idx} style={{ marginBottom: '0.4rem' }}>
                      {item}
                    </li>
                  ))}
                </ul>
              </Card>

              <Card kicker="Unsettled Engineering" title="Open Questions">
                <ul style={{ margin: 0, paddingLeft: '1.15rem', lineHeight: 1.55 }}>
                  {activeChapter.open_questions.map((item, idx) => (
                    <li key={idx} style={{ marginBottom: '0.4rem' }}>
                      {item}
                    </li>
                  ))}
                </ul>
              </Card>
            </div>
          </section>

          {/* Related Packages + Inline Lab Callout */}
          <section className="sd-cr-beat">
            <div
              style={{
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: '0.75rem',
                marginBottom: '0.75rem',
              }}
            >
              <div>
                <h2
                  style={{
                    margin: '0 0 0.2rem',
                    fontFamily: 'var(--font-display, Georgia, serif)',
                    fontSize: '1.18rem',
                  }}
                >
                  Related Runnable Packages
                </h2>
                <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--muted, #5a5047)' }}>
                  Inspect benchmarks and run sandboxes for packages tied to {activeChapter.slug.toUpperCase()}.
                </p>
              </div>
              {activeLab && (
                <button
                  type="button"
                  className="sd-studio-primary-btn"
                  onClick={() => setLabDrawerOpen(true)}
                >
                  Open Broken Debugging Lab ({activeLab.lab_id.toUpperCase()})
                </button>
              )}
            </div>

            <div className="sd-cr-pkg-row">
              {activeChapter.linked_packages.map((slug) => (
                <button
                  key={slug}
                  type="button"
                  className="sd-cr-pkg-btn"
                  onClick={() => onNavigate('portfolio', { q: slug })}
                >
                  <span>{slug}</span>
                  <span aria-hidden="true">→</span>
                </button>
              ))}
            </div>
          </section>

          {/* Previous / Next Chapter Navigation */}
          <nav
            aria-label="Chapter pagination"
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              gap: '0.75rem',
              flexWrap: 'wrap',
            }}
          >
            {prevChapter ? (
              <button
                type="button"
                className="sd-studio-btn"
                onClick={() => selectChapter(prevChapter.slug)}
              >
                ← Ch {String(prevChapter.chapter).padStart(2, '0')}: {prevChapter.title}
              </button>
            ) : (
              <span />
            )}
            {nextChapter && (
              <button
                type="button"
                className="sd-studio-primary-btn"
                onClick={() => selectChapter(nextChapter.slug)}
              >
                Ch {String(nextChapter.chapter).padStart(2, '0')}: {nextChapter.title} →
              </button>
            )}
          </nav>
        </article>
      </div>

      {/* Inline Broken Debugging Lab Slide-Over Drawer */}
      {activeLab && (
        <Drawer
          open={labDrawerOpen}
          onClose={() => setLabDrawerOpen(false)}
          side="right"
          title={`${activeLab.lab_id.toUpperCase()} — ${activeLab.title}`}
          closeLabel="Back to chapter"
        >
          <div className="sd-cr-drawer-body">
            <Banner kind="warning" title="Production Incident Brief">
              {activeLab.incident}
            </Banner>

            <div>
              <div
                style={{
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.74rem',
                  textTransform: 'uppercase',
                  color: 'var(--muted, #5a5047)',
                  marginBottom: '0.35rem',
                }}
              >
                Passing Criteria
              </div>
              <ul style={{ margin: 0, paddingLeft: '1.15rem', fontSize: '0.88rem', lineHeight: 1.5 }}>
                {activeLab.passing_criteria.map((c, idx) => (
                  <li key={idx}>{c}</li>
                ))}
              </ul>
            </div>

            <div>
              <div
                style={{
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.74rem',
                  textTransform: 'uppercase',
                  color: 'var(--muted, #5a5047)',
                  marginBottom: '0.35rem',
                }}
              >
                Linked Packages
              </div>
              <div className="sd-cr-pkg-row">
                {activeLab.packages.map((pkg) => (
                  <button
                    key={pkg}
                    type="button"
                    className="sd-cr-pkg-btn"
                    onClick={() => {
                      setLabDrawerOpen(false);
                      onNavigate('portfolio', { q: pkg });
                    }}
                  >
                    {pkg} →
                  </button>
                ))}
              </div>
            </div>

            {/* Mode Switch: JSON Config vs Python Starter Code */}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
              <button
                type="button"
                className={`sd-cr-tab${labEditorTab === 'json' ? ' is-active' : ''}`}
                onClick={() => setLabEditorTab('json')}
              >
                JSON Config
              </button>
              <button
                type="button"
                className={`sd-cr-tab${labEditorTab === 'python' ? ' is-active' : ''}`}
                onClick={() => setLabEditorTab('python')}
              >
                Python fix_config()
              </button>
            </div>

            {/* Preset Toggle: Broken vs Reference Solution */}
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
              <button
                type="button"
                className="sd-studio-btn"
                onClick={() => {
                  if (labEditorTab === 'json') {
                    setJsonText(JSON.stringify(activeLab.broken, null, 2));
                  } else {
                    setPythonText(activeLab.starter_code);
                  }
                  setLabResult(null);
                  setLabParseError(null);
                }}
              >
                Load Broken Config / Starter
              </button>
              <button
                type="button"
                className="sd-studio-btn"
                onClick={() => {
                  if (labEditorTab === 'json') {
                    setJsonText(JSON.stringify(activeLab.solution, null, 2));
                  } else {
                    setPythonText(activeLab.solution_code);
                  }
                  setLabResult(null);
                  setLabParseError(null);
                }}
              >
                Load Reference Solution
              </button>
            </div>

            {/* Editable Config / Code Textarea */}
            <label
              style={{
                display: 'flex',
                flexDirection: 'column',
                gap: '0.35rem',
                fontFamily: 'var(--font-mono, monospace)',
                fontSize: '0.76rem',
                color: 'var(--muted, #5a5047)',
              }}
            >
              {labEditorTab === 'json'
                ? 'Editable Production Config (JSON)'
                : 'Editable Python fix_config(cfg) Snippet'}
              <textarea
                className="sd-cr-textarea"
                value={labEditorTab === 'json' ? jsonText : pythonText}
                onChange={(e) => {
                  if (labEditorTab === 'json') {
                    setJsonText(e.target.value);
                  } else {
                    setPythonText(e.target.value);
                  }
                }}
                spellCheck={false}
              />
            </label>

            {labParseError && (
              <Banner kind="error" title="Config Parse Error">
                {labParseError}
              </Banner>
            )}

            <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="sd-studio-primary-btn"
                disabled={labGrading}
                onClick={() => void handleGradeLab()}
              >
                {labGrading ? 'Grading...' : 'Run & Grade Lab'}
              </button>
              <span
                style={{
                  fontFamily: 'var(--font-mono, monospace)',
                  fontSize: '0.74rem',
                  color: 'var(--muted, #5a5047)',
                }}
              >
                Mode:{' '}
                {runtimeMode === 'live_python_backend'
                  ? 'Live /api/grade-lab'
                  : 'Deterministic Static Grader'}
              </span>
            </div>

            {labResult && (
              <Banner
                kind={labResult.passed ? 'success' : 'error'}
                title={
                  labResult.passed
                    ? `${labResult.lab_id.toUpperCase()} PASSED — All production gates green`
                    : `${labResult.lab_id.toUpperCase()} FAILED — ${labResult.reasons.length} gate violation(s)`
                }
              >
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.45rem' }}>
                  <div style={{ fontFamily: 'var(--font-mono, monospace)', fontSize: '0.74rem' }}>
                    Graded via:{' '}
                    {labResult.source === 'live'
                      ? 'Live Python Backend'
                      : 'Deterministic Client Grader (Static Parity)'}
                  </div>
                  {labResult.reasons.length > 0 ? (
                    <ul style={{ margin: 0, paddingLeft: '1.1rem' }}>
                      {labResult.reasons.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  ) : (
                    <p style={{ margin: 0 }}>
                      Every safety, latency, and governance invariant for{' '}
                      {labResult.lab_id.toUpperCase()} passed.
                    </p>
                  )}
                  {labResult.stdout && (
                    <CodeBlock label="Runner Output">{labResult.stdout}</CodeBlock>
                  )}
                </div>
              </Banner>
            )}
          </div>
        </Drawer>
      )}
    </div>
  );
}
