import { useEffect, useMemo, useRef, useState } from 'react';
import type { StudioBundle, StudioRoute } from '../types/studio';

interface SearchEntry {
  id: string;
  group: string;
  title: string;
  subtitle: string;
  route: StudioRoute;
  params?: Record<string, string>;
  keywords: string;
}

interface CommandSearchProps {
  bundle: StudioBundle;
  onNavigate: (route: StudioRoute, params?: Record<string, string>) => void;
}

const SIMULATOR_LABELS: Array<{ key: string; title: string; subtitle: string }> = [
  { key: 'roofline', title: 'GPU Roofline & KV-Cache Simulator', subtitle: '6 accelerators, TTFT, TPOT, diurnal saturation' },
  { key: 'cluster', title: '3D Distributed Cluster Goodput Lab', subtitle: 'DP/TP/PP/EP, FSDP/ZeRO-3, MFU & MTBF recovery' },
  { key: 'posttrain', title: 'Post-Training & KL Alignment Lab', subtitle: 'SFT, LoRA, QLoRA, DPO, GRPO memory & KL curves' },
  { key: 'rag', title: 'Hybrid RAG & RRF Retrieval Lab', subtitle: 'BM25 vs dense vs hybrid RRF + rerank precision' },
  { key: 'voice', title: 'Voice Latency & Barge-In Waterfall', subtitle: '500ms conversational & 300ms barge-in SLA' },
  { key: 'memory', title: 'Long-Horizon Agent Memory Lab', subtitle: '50-turn recall curve, drift & prefix cache hits' },
  { key: 'finops', title: 'Enterprise AI FinOps & Carbon Ledger', subtitle: '12-month API vs GPU break-even & gCO2e' },
  { key: 'data_curation', title: 'Data Curation & Synthetic Collapse Lab', subtitle: 'MinHash dedup, distillation scaling & recursive collapse' },
  { key: 'edge_quant', title: 'On-Device Quantization & Edge NPU Lab', subtitle: 'FP16 to Q2_K RAM, perplexity delta, tok/s & thermal budget' },
  { key: 'ann_index', title: 'Vector DB & ANN Index Internals Lab', subtitle: 'Flat, HNSW, IVF-PQ, DiskANN Recall@10, QPS & selectivity' },
  { key: 'arena', title: 'AI Reliability Arena & Pareto Frontier', subtitle: '9 security/reliability probes across 5 profiles' },
];

export function CommandSearch({ bundle, onNavigate }: CommandSearchProps) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [activeIndex, setActiveIndex] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  const index = useMemo<SearchEntry[]>(() => {
    const ccSummary = bundle.command_center?.payload?.summary;
    const receiptsVerified = ccSummary?.receipts_verified ?? 22;
    const receiptsTotal = ccSummary?.receipts_total ?? 22;
    const layersTotal = ccSummary?.layers_total ?? 5;
    const simCount = Object.keys(bundle.simulators ?? {}).length || SIMULATOR_LABELS.length;
    const entries: SearchEntry[] = [
      { id: 'view-atlas', group: 'Views', title: 'North Star Evidence Atlas', subtitle: `${receiptsVerified}/${receiptsTotal} verified cryptographic receipts across ${layersTotal} layers`, route: 'atlas', keywords: 'home atlas receipts merkle command center' },
      { id: 'view-course', group: 'Views', title: 'Sense-to-Silicon Course Reader', subtitle: '10 interactive chapters + 5 live toys + lab drawer', route: 'course', keywords: 'chapters book course cnunit toys reading' },
      { id: 'view-flow', group: 'Views', title: 'Control Plane & Multi-Agent Flow', subtitle: '6-hop control plane, 10 chaos scenarios, 5 agent DAGs', route: 'flow', keywords: 'control plane chaos gameday dag flow graph' },
      { id: 'view-labs', group: 'Views', title: `Systems Lab Bench (${simCount} Simulators)`, subtitle: 'Roofline, Cluster 3D, Post-Train, RAG, Voice, Memory, FinOps, Data Curation, Edge Quant, Vector ANN, Arena', route: 'labs', keywords: 'simulators charts roofline cluster rag voice memory finops data curation edge quant ann index arena' },
      { id: 'view-portfolio', group: 'Views', title: 'Portfolio Bento Gallery', subtitle: '50 packages & 9 flagship products with benchmark sparklines', route: 'portfolio', keywords: 'packages products bento benchmarks sandbox' },
      { id: 'view-warroom', group: 'Views', title: 'P1 War-Room & Staff Certification', subtitle: '8 SEV-1/SEV-2 incident drills & 12-challenge practical exam', route: 'war-room', keywords: 'war room incidents p1 certification exam grading' },
      { id: 'view-proof', group: 'Views', title: 'Career OS, Compliance & Skill Passport', subtitle: 'JD Gap Engine, 5 briefings, 16 controls, SHA-256 passport', route: 'proof', keywords: 'career jd briefings compliance nist owasp eu ai act passport' },
    ];

    for (const ch of bundle.chapters) {
      entries.push({
        id: `ch-${ch.slug}`,
        group: 'Chapters',
        title: `Ch ${String(ch.chapter).padStart(2, '0')}: ${ch.title}`,
        subtitle: `${ch.theme_id} · ${ch.profile}`,
        route: 'course',
        params: { chapter: ch.slug },
        keywords: `${ch.slug} ${ch.theme_id} ${ch.profile} ${ch.question}`,
      });
    }

    for (const lab of bundle.labs) {
      entries.push({
        id: `lab-${lab.lab_id}`,
        group: 'Debugging Labs',
        title: `${lab.lab_id.toUpperCase()}: ${lab.title}`,
        subtitle: `Chapter ${lab.chapter} · ${lab.profile}`,
        route: 'course',
        params: { chapter: `ch${String(lab.chapter).padStart(2, '0')}`, lab: lab.lab_id },
        keywords: `${lab.lab_id} ${lab.incident} ${lab.packages.join(' ')}`,
      });
    }

    for (const sim of SIMULATOR_LABELS) {
      entries.push({
        id: `sim-${sim.key}`,
        group: 'Simulators',
        title: sim.title,
        subtitle: sim.subtitle,
        route: 'labs',
        params: { tab: sim.key },
        keywords: `${sim.key} simulator ${sim.subtitle}`,
      });
    }

    for (const prod of bundle.products.products) {
      entries.push({
        id: `prod-${prod.name}`,
        group: 'Flagship Products',
        title: `${prod.title} (${prod.name})`,
        subtitle: `${prod.domain} · ${prod.package_count} packages`,
        route: 'portfolio',
        params: { product: prod.name },
        keywords: `${prod.name} ${prod.subtitle} ${prod.wrapped_packages.join(' ')}`,
      });
    }

    for (const inc of bundle.war_room.incidents) {
      entries.push({
        id: `inc-${inc.id}`,
        group: 'P1 War-Room',
        title: `${inc.id} [${inc.severity}]: ${inc.title}`,
        subtitle: `${inc.affected_hop} · ${inc.component}`,
        route: 'war-room',
        params: { incident: inc.id },
        keywords: `${inc.id} ${inc.severity} ${inc.component} ${inc.alert_banner}`,
      });
    }

    for (const pkg of bundle.packages) {
      entries.push({
        id: `pkg-${pkg.slug}`,
        group: 'Packages',
        title: pkg.slug,
        subtitle: `${pkg.theme_id} · ${pkg.bench.headline || pkg.summary}`,
        route: 'portfolio',
        params: { pkg: pkg.slug },
        keywords: `${pkg.slug} ${pkg.module} ${pkg.profile} ${pkg.summary}`,
      });
    }

    return entries;
  }, [bundle]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return index.slice(0, 14);
    const terms = q.split(/\s+/).filter(Boolean);
    return index
      .filter((item) => {
        const hay = `${item.group} ${item.title} ${item.subtitle} ${item.keywords}`.toLowerCase();
        return terms.every((t) => hay.includes(t));
      })
      .slice(0, 24);
  }, [index, query]);

  useEffect(() => {
    setActiveIndex(0);
  }, [query, open]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setOpen((prev) => !prev);
      } else if (e.key === 'Escape' && open) {
        e.preventDefault();
        setOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open]);

  useEffect(() => {
    if (open) {
      const id = window.setTimeout(() => inputRef.current?.focus(), 20);
      return () => window.clearTimeout(id);
    }
    setQuery('');
    return undefined;
  }, [open]);

  const selectEntry = (entry: SearchEntry) => {
    onNavigate(entry.route, entry.params);
    setOpen(false);
  };

  return (
    <>
      <button
        type="button"
        className="sd-studio-search-trigger"
        onClick={() => setOpen(true)}
        aria-label="Open Studio command search (Cmd+K)"
      >
        <span className="sd-studio-search-icon" aria-hidden="true">⌕</span>
        <span className="sd-studio-search-placeholder">Search chapters, labs, packages, drills…</span>
        <kbd className="sd-studio-kbd">⌘K</kbd>
      </button>

      {open && (
        <div
          className="sd-studio-modal-backdrop"
          role="presentation"
          onClick={(e) => {
            if (e.target === e.currentTarget) setOpen(false);
          }}
        >
          <div
            className="sd-studio-modal"
            role="dialog"
            aria-modal="true"
            aria-label="Search Signal Desk Studio"
          >
            <div className="sd-studio-modal-head">
              <input
                ref={inputRef}
                type="search"
                className="sd-studio-modal-input"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Jump to view, chapter, lab, package, simulator, or P1 drill..."
                aria-label="Filter Studio items"
                onKeyDown={(e) => {
                  if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    setActiveIndex((i) => Math.min(i + 1, Math.max(0, filtered.length - 1)));
                  } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    setActiveIndex((i) => Math.max(i - 1, 0));
                  } else if (e.key === 'Enter' && filtered[activeIndex]) {
                    e.preventDefault();
                    selectEntry(filtered[activeIndex]);
                  }
                }}
              />
              <button
                type="button"
                className="sd-studio-btn sd-studio-modal-close"
                onClick={() => setOpen(false)}
                aria-label="Close search dialog"
              >
                Esc
              </button>
            </div>

            <div className="sd-studio-modal-results" role="listbox" aria-label="Search results">
              {filtered.length === 0 ? (
                <p className="sd-studio-modal-empty">No matching Studio views, chapters, packages, or drills.</p>
              ) : (
                filtered.map((item, idx) => (
                  <button
                    key={item.id}
                    type="button"
                    role="option"
                    aria-selected={idx === activeIndex}
                    className={`sd-studio-modal-item ${idx === activeIndex ? 'is-active' : ''}`}
                    onMouseEnter={() => setActiveIndex(idx)}
                    onClick={() => selectEntry(item)}
                  >
                    <span className="sd-studio-modal-group">{item.group}</span>
                    <span className="sd-studio-modal-title">{item.title}</span>
                    <span className="sd-studio-modal-sub">{item.subtitle}</span>
                  </button>
                ))
              )}
            </div>
            <div className="sd-studio-modal-foot">
              <span>{index.length} indexed Studio artifacts</span>
              <span>↑↓ navigate · Enter open · Esc close</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
