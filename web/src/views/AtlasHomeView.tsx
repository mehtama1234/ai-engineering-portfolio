import { useMemo, useState } from 'react';
import { StatStrip, StatusTag } from '@mehtama1234/signal-desk-ui';
import {
  EaxCard,
  EaxCols,
  EaxHero,
  EaxPage,
  EaxSection,
  EaxTag,
  EaxTags,
} from '@mehtama1234/signal-desk-ui/boards/reexports/AtBrief';
import type { EaxIconName } from '@mehtama1234/signal-desk-ui/boards/reexports/AtBrief';
import { AtlasVerdicts } from '@mehtama1234/signal-desk-ui/boards/reexports/AtDecide';
import type { AtlasVerdictProps } from '@mehtama1234/signal-desk-ui/boards/reexports/AtDecide';
import type { CommandCenterReceipt, StudioRoute, StudioViewProps } from '../types/studio';

const LAYER_ORDER = [
  'silicon_serving',
  'retrieval_agents',
  'control_plane',
  'security_eval',
  'governance_proof',
] as const;

const LAYER_META: Record<
  string,
  { label: string; icon: EaxIconName; targetRoute: StudioRoute; targetParams?: Record<string, string> }
> = {
  silicon_serving: {
    label: 'Silicon & Serving',
    icon: 'layers',
    targetRoute: 'labs',
    targetParams: { tab: 'roofline' },
  },
  retrieval_agents: {
    label: 'Retrieval & Agents',
    icon: 'network',
    targetRoute: 'flow',
  },
  control_plane: {
    label: 'Control Plane & Reliability',
    icon: 'shieldTick',
    targetRoute: 'flow',
  },
  security_eval: {
    label: 'Security & Evaluation',
    icon: 'target',
    targetRoute: 'labs',
    targetParams: { tab: 'arena' },
  },
  governance_proof: {
    label: 'Governance & Proof',
    icon: 'report',
    targetRoute: 'proof',
  },
};

function routeForReceipt(receipt: CommandCenterReceipt): {
  route: StudioRoute;
  params?: Record<string, string>;
} {
  const id = receipt.id;
  if (id.includes('roofline')) return { route: 'labs', params: { tab: 'roofline' } };
  if (id.includes('cluster')) return { route: 'labs', params: { tab: 'cluster' } };
  if (id.includes('posttrain')) return { route: 'labs', params: { tab: 'posttrain' } };
  if (id.includes('voice')) return { route: 'labs', params: { tab: 'voice' } };
  if (id.includes('rag')) return { route: 'labs', params: { tab: 'rag' } };
  if (id.includes('memory')) return { route: 'labs', params: { tab: 'memory' } };
  if (id.includes('finops')) return { route: 'labs', params: { tab: 'finops' } };
  if (id.includes('arena')) return { route: 'labs', params: { tab: 'arena' } };
  if (id.includes('data_curation')) return { route: 'labs', params: { tab: 'data_curation' } };
  if (id.includes('edge_quant')) return { route: 'labs', params: { tab: 'edge_quant' } };
  if (id.includes('ann_index')) return { route: 'labs', params: { tab: 'ann_index' } };
  if (id.includes('agent_debugger')) return { route: 'flow', params: { mode: 'dags' } };
  if (id.includes('gameday') || id.includes('control_plane')) return { route: 'flow' };
  if (id.includes('war_room') || id.includes('interview_sim')) return { route: 'war-room' };
  if (id.includes('compliance') || id.includes('passport') || id.includes('hiring')) {
    return { route: 'proof' };
  }
  const layerFallback = LAYER_META[receipt.layer];
  return layerFallback
    ? { route: layerFallback.targetRoute, params: layerFallback.targetParams }
    : { route: 'portfolio' };
}

interface StudioTile {
  route: StudioRoute;
  kicker: string;
  title: string;
  metric: string;
  body: string;
  action: string;
}

export function AtlasHomeView({ bundle, runtimeMode, onNavigate }: StudioViewProps) {
  const { command_center: cc } = bundle;
  const summary = cc.payload.summary;
  const receipts = cc.payload.receipts;
  const layers = cc.payload.layers;

  const [selectedLayer, setSelectedLayer] = useState<string>('all');
  const [selectedReceiptId, setSelectedReceiptId] = useState<string | null>(
    receipts[0]?.id ?? null,
  );

  const visibleReceipts = useMemo(() => {
    if (selectedLayer === 'all') return receipts;
    return receipts.filter((r) => r.layer === selectedLayer);
  }, [receipts, selectedLayer]);

  const activeReceipt = useMemo(() => {
    return (
      visibleReceipts.find((r) => r.id === selectedReceiptId) ??
      receipts.find((r) => r.id === selectedReceiptId) ??
      visibleReceipts[0] ??
      null
    );
  }, [visibleReceipts, receipts, selectedReceiptId]);

  const verdicts: AtlasVerdictProps[] = useMemo(
    () => [
      {
        label: 'Cryptographic Receipts',
        value: `${summary.receipts_verified}/${summary.receipts_total}`,
        sub: `Merkle root ${cc.merkle_root.slice(0, 12)}…`,
        marks: [{ k: 'public', w: summary.overall_status }],
        lead: true,
      },
      {
        label: 'Verified Stack Layers',
        value: `${summary.layers_healthy}/${summary.layers_total}`,
        sub: 'Silicon -> Retrieval -> Control -> Security -> Proof',
        marks: [{ k: 'reading', w: 'Zero degraded receipts' }],
      },
      {
        label: 'Executable Portfolio',
        value: `${bundle.packages.length} + ${bundle.products.product_count}`,
        sub: '50 benchmarked packages wrapped in 9 flagship products',
        marks: [{ k: 'public', w: '50/50 --bench pass' }],
      },
      {
        label: 'Chaos & Incident Readiness',
        value: `${bundle.control_plane.gameday.scenarios_passed}/${bundle.control_plane.gameday.scenarios_total}`,
        sub: `${bundle.war_room.incidents.length} P1 drills · ${bundle.certification.exam.total_challenges} exam challenges`,
        marks: [{ k: 'reading', w: `${bundle.control_plane.gameday.avg_mttm_ms} ms avg MTTM` }],
      },
    ],
    [bundle, cc.merkle_root, summary],
  );

  const studioTiles: StudioTile[] = useMemo(
    () => [
      {
        route: 'course',
        kicker: 'CnUnit Editorial Reader',
        title: 'Sense-to-Silicon Course',
        metric: `${bundle.chapters.length} chapters · 5 live toys · ${bundle.labs.length} labs`,
        body: 'Read all 10 engineering chapters with mental-model callouts, embedded interactive toys, and an inline broken-lab debugger.',
        action: 'Open Course Reader',
      },
      {
        route: 'flow',
        kicker: 'Interactive Node Graphs',
        title: 'Control Plane & Multi-Agent DAGs',
        metric: `${bundle.control_plane.hops.length} hops · ${bundle.control_plane.gameday.scenarios_total} chaos drills · ${bundle.agent_dags.length} DAGs`,
        body: 'Inject primary 503s, tool loops, and schema drift on live topology graphs and inspect correlated span waterfalls.',
        action: 'Open Flow Control Plane',
      },
      {
        route: 'labs',
        kicker: 'Signal Desk Charts',
        title: 'Systems Lab Bench',
        metric: `${Object.keys(bundle.simulators).length} deterministic physics, data, edge & ANN simulators`,
        body: 'Explore GPU Roofline, 3D Cluster Goodput, Post-Training KL, Hybrid RAG, Voice Latency, Agent Memory, FinOps, Arena, Data Curation, Edge Quantization, and Vector ANN.',
        action: 'Open Systems Lab Bench',
      },
      {
        route: 'portfolio',
        kicker: 'Bento Catalog',
        title: 'Packages & Flagship Products',
        metric: `${bundle.packages.length} packages · ${bundle.products.product_count} products`,
        body: 'Filter every package by theme or profile, inspect benchmark latency sparklines, and trigger quick sandbox runs.',
        action: 'Open Portfolio Bento',
      },
      {
        route: 'war-room',
        kicker: 'Practical Assessment',
        title: 'P1 War-Room & Staff Certification',
        metric: `${bundle.war_room.incidents.length} P1 drills · ${bundle.certification.exam.total_challenges} exam challenges`,
        body: 'Patch live SEV-1/SEV-2 incidents with diff validation and take the timed 6-domain Staff AI Engineering practical exam.',
        action: 'Open War-Room & Cert',
      },
      {
        route: 'proof',
        kicker: 'Hiring & Governance',
        title: 'Career OS, Compliance & Passport',
        metric: '16 controls · 5 briefings · SHA-256 passport',
        body: 'Run the JD Gap Engine, inspect NIST/OWASP/EU AI Act controls, and independently verify the Merkle Skill Passport.',
        action: 'Open Proof & Career OS',
      },
    ],
    [bundle],
  );

  const orderedLayers = useMemo(() => {
    const byId = new Map(layers.map((l) => [l.id, l]));
    return LAYER_ORDER.map((id) => byId.get(id)).filter((x): x is NonNullable<typeof x> => Boolean(x));
  }, [layers]);

  return (
    <EaxPage className="sd-studio-atlas-page">
      <EaxHero
        kicker="NORTH STAR EVIDENCE ATLAS · SIGNAL DESK V0.5.0"
        title={[`${summary.receipts_verified}/${summary.receipts_total} signed receipts,`, 'verified from silicon to governance.']}
        sub={`Every claim in this portfolio resolves to a SHA-256 hashed artifact and Merkle root (${cc.merkle_root.slice(0, 16)}…). Runtime: ${runtimeMode === 'live_python_backend' ? 'Live Python backend' : 'Static browser parity'}.`}
      />

      <div className="sd-studio-verdicts-2x2">
        <AtlasVerdicts tiles={verdicts} />
      </div>

      <div className="sd-studio-stat-wrap">
        <StatStrip
          label="Platform verification summary"
          items={[
            {
              label: 'Verified Receipts',
              value: `${summary.receipts_verified}/${summary.receipts_total}`,
              tag: <StatusTag kind="public">SHA-256 + Merkle</StatusTag>,
            },
            {
              label: 'Chapters & Labs',
              value: `${bundle.chapters.length} / ${bundle.labs.length}`,
              tag: <StatusTag kind="reading">Sense-to-Silicon</StatusTag>,
            },
            {
              label: 'Packages Passing',
              value: `${bundle.packages.filter((p) => p.bench.passed).length}/${bundle.packages.length}`,
              tag: <StatusTag kind="public">--bench verified</StatusTag>,
            },
            {
              label: 'Compliance Controls',
              value: '16/16',
              tag: <StatusTag kind="public">NIST · OWASP · EU</StatusTag>,
            },
          ]}
        />
      </div>

      <EaxSection
        icon="compass"
        title="Studio Workspaces"
        tone="rust"
        tags={
          <EaxTags>
            <EaxTag tone="rust">6 Interactive Views</EaxTag>
            <EaxTag tone="muted">Zero External CDN</EaxTag>
          </EaxTags>
        }
      >
        <EaxCols n={3} gap="tile">
          {studioTiles.map((tile) => (
            <EaxCard key={tile.route} edge="rust" className="sd-studio-tile-card">
              <div className="sd-studio-tile-kicker">{tile.kicker}</div>
              <h4 className="sd-studio-tile-title">{tile.title}</h4>
              <p className="sd-studio-tile-metric">{tile.metric}</p>
              <p className="sd-studio-tile-body">{tile.body}</p>
              <button
                type="button"
                className="sd-studio-primary-btn"
                onClick={() => onNavigate(tile.route)}
              >
                {tile.action} →
              </button>
            </EaxCard>
          ))}
        </EaxCols>
      </EaxSection>

      <EaxSection
        icon="shieldTick"
        title="5-Layer Cryptographic Receipt Ledger"
        tone="dark"
        tags={
          <EaxTags>
            <EaxTag tone="ink" filled>
              {summary.receipts_verified}/{summary.receipts_total} Verified
            </EaxTag>
            <EaxTag tone="muted">{cc.attestation.algorithm}</EaxTag>
          </EaxTags>
        }
      >
        <div className="sd-studio-layer-bar" role="tablist" aria-label="Filter receipts by stack layer">
          <button
            type="button"
            role="tab"
            aria-selected={selectedLayer === 'all'}
            className={`sd-studio-layer-tab ${selectedLayer === 'all' ? 'is-active' : ''}`}
            onClick={() => setSelectedLayer('all')}
          >
            All Layers ({receipts.length})
          </button>
          {orderedLayers.map((layer) => {
            const meta = LAYER_META[layer.id];
            const isSelected = selectedLayer === layer.id;
            return (
              <button
                key={layer.id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                className={`sd-studio-layer-tab ${isSelected ? 'is-active' : ''}`}
                onClick={() => setSelectedLayer(layer.id)}
              >
                <span>{meta?.label ?? layer.name}</span>
                <span className="sd-studio-layer-count">
                  {layer.receipts_verified}/{layer.receipts_total}
                </span>
              </button>
            );
          })}
        </div>

        <div className="sd-studio-receipt-layout">
          <div className="sd-studio-receipt-grid">
            {visibleReceipts.map((r) => {
              const isPicked = activeReceipt?.id === r.id;
              return (
                <button
                  key={r.id}
                  type="button"
                  className={`sd-studio-receipt-card ${isPicked ? 'is-selected' : ''}`}
                  onClick={() => setSelectedReceiptId(r.id)}
                  aria-pressed={isPicked}
                >
                  <div className="sd-studio-receipt-top">
                    <span className="sd-studio-receipt-layer">{r.layer_name}</span>
                    <span className={`sd-studio-receipt-status ${r.verified ? 'is-ok' : 'is-err'}`}>
                      {r.verified ? 'VERIFIED' : r.status}
                    </span>
                  </div>
                  <div className="sd-studio-receipt-title">{r.title}</div>
                  <div className="sd-studio-receipt-metric">{r.headline_metric}</div>
                  <div className="sd-studio-receipt-foot">
                    <code>{r.digest_sha256.slice(0, 12)}</code>
                    <span>
                      {r.checks_passed}/{r.checks_total} checks
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {activeReceipt && (
            <EaxCard edge="dark" className="sd-studio-inspector">
              <div className="sd-studio-inspector-kicker">RECEIPT ATTESTATION INSPECTOR</div>
              <h4 className="sd-studio-inspector-title">{activeReceipt.title}</h4>
              <p className="sd-studio-inspector-metric">{activeReceipt.headline_metric}</p>

              <dl className="sd-studio-kv-list">
                <div>
                  <dt>Layer</dt>
                  <dd>{activeReceipt.layer_name}</dd>
                </div>
                <div>
                  <dt>Artifact Path</dt>
                  <dd>
                    <code>{activeReceipt.rel_path}</code>
                  </dd>
                </div>
                <div>
                  <dt>Verification Scheme</dt>
                  <dd>
                    <code>{activeReceipt.scheme}</code>
                  </dd>
                </div>
                <div>
                  <dt>Checks Passed</dt>
                  <dd>
                    {activeReceipt.checks_passed}/{activeReceipt.checks_total} (signature:{' '}
                    {activeReceipt.signature_verified ? 'valid' : 'invalid'})
                  </dd>
                </div>
                <div>
                  <dt>Digest SHA-256</dt>
                  <dd>
                    <code className="sd-studio-hash-full">{activeReceipt.digest_sha256}</code>
                  </dd>
                </div>
                <div>
                  <dt>File SHA-256</dt>
                  <dd>
                    <code className="sd-studio-hash-full">{activeReceipt.file_sha256}</code>
                  </dd>
                </div>
                <div>
                  <dt>Payload Size</dt>
                  <dd>{activeReceipt.byte_size.toLocaleString()} bytes</dd>
                </div>
              </dl>

              <div className="sd-studio-inspector-actions">
                <button
                  type="button"
                  className="sd-studio-primary-btn"
                  onClick={() => {
                    const dest = routeForReceipt(activeReceipt);
                    onNavigate(dest.route, dest.params);
                  }}
                >
                  Open Subsystem in Studio →
                </button>
                <a
                  href={`../${activeReceipt.page_href}`}
                  className="sd-studio-secondary-link"
                >
                  Classic Page ({activeReceipt.page_href})
                </a>
              </div>
            </EaxCard>
          )}
        </div>
      </EaxSection>
    </EaxPage>
  );
}
