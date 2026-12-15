import { useEffect, useMemo, useRef, useState } from 'react';
import {
  Banner,
  Card,
  Slider,
  StatStrip,
  StatusTag,
  Table,
  Tabs,
} from '@mehtama1234/signal-desk-ui';
import type { TableColumn } from '@mehtama1234/signal-desk-ui';
import {
  BarChart,
  ChartSyncProvider,
  LatencyWaterfallBar,
  LineChart,
  ScoreRadar,
} from '@mehtama1234/signal-desk-ui/charts';
import type { LatencyStage } from '@mehtama1234/signal-desk-ui/charts';
import { callApiOrFallback } from '../lib/runtime';
import type { StudioViewProps } from '../types/studio';

/* ---------- Numeric Safety Helpers ---------- */

function safeNum(v: unknown, fallback = 0): number {
  const n = typeof v === 'number' ? v : Number(v);
  return Number.isFinite(n) ? n : fallback;
}

function clampNonNeg(v: number, fallback = 0): number {
  const n = safeNum(v, fallback);
  return n < 0 ? 0 : n;
}

function clampRange(v: number, lo: number, hi: number): number {
  const n = safeNum(v, lo);
  return Math.min(hi, Math.max(lo, n));
}

function round1(v: number): number {
  return Math.round(safeNum(v, 0) * 10) / 10;
}

function round2(v: number): number {
  return Math.round(safeNum(v, 0) * 100) / 100;
}

type LabTabId =
  | 'roofline'
  | 'cluster'
  | 'posttrain'
  | 'rag'
  | 'voice'
  | 'memory'
  | 'finops'
  | 'arena'
  | 'data_curation'
  | 'edge_quant'
  | 'ann_index';

const VALID_TABS: readonly LabTabId[] = [
  'roofline',
  'cluster',
  'posttrain',
  'rag',
  'voice',
  'memory',
  'finops',
  'arena',
  'data_curation',
  'edge_quant',
  'ann_index',
];

const SELECT_STYLE: React.CSSProperties = {
  padding: '0.45rem 0.6rem',
  borderRadius: '6px',
  border: '1px solid color-mix(in srgb, var(--ink) 24%, transparent)',
  background: 'var(--page)',
  color: 'var(--ink)',
  fontFamily: 'var(--font-label, sans-serif)',
  fontSize: '0.86rem',
  minWidth: 0,
  width: '100%',
};

const LABEL_STYLE: React.CSSProperties = {
  display: 'flex',
  flexDirection: 'column',
  gap: '0.28rem',
  fontSize: '0.8rem',
  minWidth: 0,
};

const MONO_CAPTION: React.CSSProperties = {
  fontFamily: 'var(--font-mono, monospace)',
  fontSize: '0.74rem',
  color: 'var(--muted)',
};

const CONTROL_GRID: React.CSSProperties = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 210px), 1fr))',
  gap: '0.85rem',
  alignItems: 'end',
};

const CHART_GRID: React.CSSProperties = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))',
  gap: '1rem',
  alignItems: 'start',
};

/* ---------- Component ---------- */

export function SystemsLabBenchView({
  bundle,
  runtimeMode,
  onNavigate,
  routeParams,
}: StudioViewProps) {
  const sims = bundle.simulators;

  const initialTab: LabTabId = VALID_TABS.includes(routeParams.tab as LabTabId)
    ? (routeParams.tab as LabTabId)
    : 'roofline';
  const [activeTab, setActiveTab] = useState<LabTabId>(initialTab);
  const lastRouteTabRef = useRef<string | undefined>(routeParams.tab);
  useEffect(() => {
    const incoming = routeParams.tab;
    if (incoming && incoming !== lastRouteTabRef.current && VALID_TABS.includes(incoming as LabTabId)) {
      setActiveTab(incoming as LabTabId);
    }
    lastRouteTabRef.current = incoming;
  }, [routeParams.tab]);
  const [copiedUrl, setCopiedUrl] = useState<boolean>(false);
  const [liveSyncSource, setLiveSyncSource] = useState<'static' | 'live'>('static');
  const [liveSyncBusy, setLiveSyncBusy] = useState<boolean>(false);

  /* ========== 1. Roofline State ========== */
  const rfCatalogs = (sims.roofline?.catalogs ?? {}) as Record<string, Record<string, Record<string, unknown>>>;
  const rfAccMap = rfCatalogs.accelerators ?? {};
  const rfModelMap = rfCatalogs.models ?? {};
  const rfAccKeys = Object.keys(rfAccMap);
  const rfModelKeys = Object.keys(rfModelMap);

  const [rfAcc, setRfAcc] = useState<string>(
    routeParams.acc && rfAccMap[routeParams.acc] ? routeParams.acc : rfAccKeys[0] ?? 'h100_sxm',
  );
  const [rfModel, setRfModel] = useState<string>(
    routeParams.model && rfModelMap[routeParams.model] ? routeParams.model : 'llama_70b',
  );
  const [rfQuant, setRfQuant] = useState<'fp16' | 'fp8' | 'int4'>(
    routeParams.quant === 'fp16' || routeParams.quant === 'int4' ? routeParams.quant : 'fp8',
  );
  const [rfBatch, setRfBatch] = useState<number>(
    clampRange(Number(routeParams.batch ?? 16), 1, 128),
  );
  const [rfCtx, setRfCtx] = useState<number>(
    clampRange(Number(routeParams.ctx ?? 2048), 512, 16384),
  );
  const [rfTp, setRfTp] = useState<number>(clampRange(Number(routeParams.tp ?? 2), 1, 8));
  const [rfLiveOverride, setRfLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 2. Cluster 3D State ========== */
  const clCatalogs = (sims.cluster?.catalogs ?? {}) as Record<string, Record<string, Record<string, unknown>>>;
  const clModels = clCatalogs.models ?? {};
  const clGpus = clCatalogs.gpus ?? {};
  const [clModel, setClModel] = useState<string>(routeParams.cl_model && clModels[routeParams.cl_model] ? routeParams.cl_model : 'dense_70b');
  const [clGpu, setClGpu] = useState<string>(routeParams.cl_gpu && clGpus[routeParams.cl_gpu] ? routeParams.cl_gpu : 'h100_sxm');
  const [clSharding, setClSharding] = useState<'fsdp_zero3' | 'ddp'>(routeParams.sharding === 'ddp' ? 'ddp' : 'fsdp_zero3');
  const [clNumGpus, setClNumGpus] = useState<number>(clampRange(Number(routeParams.gpus ?? 512), 64, 4096));
  const [clMtbf, setClMtbf] = useState<number>(clampRange(Number(routeParams.mtbf ?? 24000), 2000, 48000));
  const [clCkptMin, setClCkptMin] = useState<number>(clampRange(Number(routeParams.ckpt ?? 60), 15, 180));
  const [clLiveOverride, setClLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 3. Post-Training State ========== */
  const ptCatalogs = (sims.posttrain?.catalogs ?? {}) as Record<string, Record<string, Record<string, unknown>>>;
  const ptModels = ptCatalogs.models ?? {};
  const [ptModel, setPtModel] = useState<string>(routeParams.pt_model && ptModels[routeParams.pt_model] ? routeParams.pt_model : 'base_7b');
  const [ptMethod, setPtMethod] = useState<'sft' | 'lora' | 'qlora' | 'dpo' | 'grpo'>(
    (['sft', 'lora', 'qlora', 'dpo', 'grpo'].includes(routeParams.method ?? '') ? routeParams.method : 'dpo') as 'sft' | 'lora' | 'qlora' | 'dpo' | 'grpo',
  );
  const [ptOpt, setPtOpt] = useState<'adamw_fp32' | 'paged_adamw_8bit'>(
    routeParams.opt === 'paged_adamw_8bit' ? 'paged_adamw_8bit' : 'adamw_fp32',
  );
  const [ptKlBeta, setPtKlBeta] = useState<number>(clampRange(Number(routeParams.kl ?? 0.1), 0.01, 0.5));
  const [ptRank, setPtRank] = useState<number>(clampRange(Number(routeParams.rank ?? 32), 8, 128));
  const [ptGpus, setPtGpus] = useState<number>(clampRange(Number(routeParams.pt_gpus ?? 4), 1, 16));
  const [ptLiveOverride, setPtLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 4. Hybrid RAG State ========== */
  const ragCatalogs = (sims.rag?.catalogs ?? {}) as Record<string, unknown>;
  const ragDefault = (sims.rag?.default ?? {}) as Record<string, unknown>;
  const ragQueries = (Array.isArray(ragCatalogs.benchmark_queries) ? ragCatalogs.benchmark_queries : []) as Array<Record<string, unknown>>;
  const [ragPipeline, setRagPipeline] = useState<'bm25_only' | 'dense_only' | 'hybrid_rrf' | 'hybrid_rerank'>(
    (['bm25_only', 'dense_only', 'hybrid_rrf', 'hybrid_rerank'].includes(routeParams.pipeline ?? '')
      ? routeParams.pipeline
      : 'hybrid_rerank') as 'bm25_only' | 'dense_only' | 'hybrid_rrf' | 'hybrid_rerank',
  );
  const [ragRrfK, setRagRrfK] = useState<number>(clampRange(Number(routeParams.rrf_k ?? 60), 10, 120));
  const [ragTopK, setRagTopK] = useState<number>(clampRange(Number(routeParams.top_k ?? 5), 1, 10));
  const [ragQueryText, setRagQueryText] = useState<string>(
    String(ragQueries[0]?.query ?? ragDefault.query ?? 'ERR_KV_OOM_413 block_size=16 ninety-two'),
  );
  const [ragLiveOverride, setRagLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 5. Voice Latency State ========== */
  const voiceCatalogs = (sims.voice?.catalogs ?? {}) as Record<string, Record<string, Record<string, unknown>>>;
  const voiceProfiles = voiceCatalogs.profiles ?? {};
  const [voiceProfile, setVoiceProfile] = useState<string>(
    routeParams.profile && voiceProfiles[routeParams.profile] ? routeParams.profile : 'fiber_cascaded',
  );
  const activeVoiceProfileObj = voiceProfiles[voiceProfile] ?? voiceProfiles.fiber_cascaded ?? {};
  const [voiceRtt, setVoiceRtt] = useState<number>(safeNum(activeVoiceProfileObj.network_rtt_ms, 18));
  const [voiceJitter, setVoiceJitter] = useState<number>(safeNum(activeVoiceProfileObj.webrtc_jitter_buffer_ms, 25));
  const [voiceLlmTtft, setVoiceLlmTtft] = useState<number>(safeNum(activeVoiceProfileObj.llm_ttft_ms, 115));
  const [voiceLossPct, setVoiceLossPct] = useState<number>(safeNum(activeVoiceProfileObj.packet_loss_pct, 0.1));
  const [voiceSlaMs, setVoiceSlaMs] = useState<number>(500);
  const [voiceLiveOverride, setVoiceLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 6. Agent Memory State ========== */
  const memDefault = (sims.memory?.default ?? {}) as Record<string, unknown>;
  const [memArch, setMemArch] = useState<'raw_append' | 'sliding_window' | 'rolling_summary' | 'hierarchical_compaction'>(
    (['raw_append', 'sliding_window', 'rolling_summary', 'hierarchical_compaction'].includes(routeParams.arch ?? '')
      ? routeParams.arch
      : 'hierarchical_compaction') as 'raw_append' | 'sliding_window' | 'rolling_summary' | 'hierarchical_compaction',
  );
  const [memTurns, setMemTurns] = useState<number>(clampRange(Number(routeParams.turns ?? 50), 20, 100));
  const [memMaxCtx, setMemMaxCtx] = useState<number>(clampRange(Number(routeParams.max_ctx ?? 16384), 4096, 32768));
  const [memWindow, setMemWindow] = useState<number>(clampRange(Number(routeParams.win ?? 8), 4, 20));
  const [memLiveOverride, setMemLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 7. FinOps State ========== */
  const finCatalogs = (sims.finops?.catalogs ?? {}) as Record<string, Record<string, Record<string, unknown>>>;
  const finWorkloads = finCatalogs.workloads ?? {};
  const finGrids = finCatalogs.grid_regions ?? {};
  const [finWorkload, setFinWorkload] = useState<string>(
    routeParams.workload && finWorkloads[routeParams.workload] ? routeParams.workload : 'support_copilot',
  );
  const [finGrid, setFinGrid] = useState<string>(
    routeParams.grid && finGrids[routeParams.grid] ? routeParams.grid : 'us_virginia',
  );
  const [finQps, setFinQps] = useState<number>(clampRange(Number(routeParams.qps ?? 6), 1, 50));
  const [finGrowth, setFinGrowth] = useState<number>(clampRange(Number(routeParams.growth ?? 12), 0, 30));
  const [finCachePct, setFinCachePct] = useState<number>(clampRange(Number(routeParams.cache ?? 32), 0, 60));
  const [finLiveOverride, setFinLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 8. Arena State ========== */
  const arenaData = (sims.arena ?? {}) as Record<string, unknown>;
  const arenaEntries = (Array.isArray(arenaData.entries) ? arenaData.entries : []) as Array<Record<string, unknown>>;
  const [arenaA, setArenaA] = useState<string>(String(arenaEntries[0]?.id ?? 'raw-unprotected'));
  const [arenaB, setArenaB] = useState<string>(
    String(arenaEntries[Math.min(3, Math.max(0, arenaEntries.length - 1))]?.id ?? 'full-6hop-control-plane'),
  );
  const [arenaParetoOnly, setArenaParetoOnly] = useState<boolean>(false);

  /* ========== 9. Data Curation & Synthetic Collapse State ========== */
  const dcCatalogs = (sims.data_curation?.catalogs ?? {}) as Record<string, Record<string, Record<string, unknown>>>;
  const dcCorpora = dcCatalogs.corpora ?? {};
  const dcDedupMethods = dcCatalogs.dedup_methods ?? {};
  const dcPairs = dcCatalogs.distillation_pairs ?? {};
  const [dcCorpus, setDcCorpus] = useState<string>(
    routeParams.corpus && dcCorpora[routeParams.corpus] ? routeParams.corpus : 'web_crawl_common',
  );
  const [dcDedup, setDcDedup] = useState<string>(
    routeParams.dedup && dcDedupMethods[routeParams.dedup] ? routeParams.dedup : 'minhash_lsh',
  );
  const [dcPair, setDcPair] = useState<string>(
    routeParams.pair && dcPairs[routeParams.pair] ? routeParams.pair : 'teacher_70b_to_8b',
  );
  const [dcRawT, setDcRawT] = useState<number>(clampRange(Number(routeParams.raw_t ?? 10), 0.5, 50));
  const [dcJaccard, setDcJaccard] = useState<number>(clampRange(Number(routeParams.jacc ?? 0.8), 0.5, 0.98));
  const [dcToxStrict, setDcToxStrict] = useState<number>(clampRange(Number(routeParams.tox ?? 0.65), 0, 1));
  const [dcPiiStrict, setDcPiiStrict] = useState<number>(clampRange(Number(routeParams.pii ?? 0.8), 0, 1));
  const [dcSynPct, setDcSynPct] = useState<number>(clampRange(Number(routeParams.syn ?? 30), 0, 100));
  const [dcTemp, setDcTemp] = useState<number>(clampRange(Number(routeParams.temp ?? 1.6), 0.5, 3.0));
  const [dcBudgetB, setDcBudgetB] = useState<number>(clampRange(Number(routeParams.budget_b ?? 500), 50, 4000));
  const [dcGens, setDcGens] = useState<number>(clampRange(Number(routeParams.gens ?? 8), 2, 8));
  const [dcLiveOverride, setDcLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 10. On-Device Quantization & Edge NPU State ========== */
  const eqCatalogs = (sims.edge_quant?.catalogs ?? {}) as Record<string, unknown>;
  const eqModels = (eqCatalogs.models ?? {}) as Record<string, Record<string, unknown>>;
  const eqDevices = (eqCatalogs.devices ?? {}) as Record<string, Record<string, unknown>>;
  const eqFormats = (eqCatalogs.quant_formats ?? {}) as Record<string, Record<string, unknown>>;
  const eqKvMap = (eqCatalogs.kv_precisions ?? {}) as Record<string, Record<string, unknown>>;
  const eqQuantOrder = (Array.isArray(eqCatalogs.quant_order)
    ? eqCatalogs.quant_order
    : ['fp16', 'int8_q8_0', 'gguf_q4_k_m', 'awq_int4', 'gptq_int4', 'q2_k']) as string[];
  const eqDeviceOrder = (Array.isArray(eqCatalogs.device_order)
    ? eqCatalogs.device_order
    : ['apple_m4_max', 'snapdragon_x_elite', 'jetson_orin_nano', 'iphone_16_pro', 'rpi5_ai_hat']) as string[];
  const [eqModel, setEqModel] = useState<string>(
    routeParams.eq_model && eqModels[routeParams.eq_model] ? routeParams.eq_model : '8b',
  );
  const [eqDevice, setEqDevice] = useState<string>(
    routeParams.eq_dev && eqDevices[routeParams.eq_dev] ? routeParams.eq_dev : 'snapdragon_x_elite',
  );
  const [eqQuant, setEqQuant] = useState<string>(
    routeParams.eq_q && eqFormats[routeParams.eq_q] ? routeParams.eq_q : 'gguf_q4_k_m',
  );
  const [eqKv, setEqKv] = useState<string>(
    routeParams.eq_kv && eqKvMap[routeParams.eq_kv] ? routeParams.eq_kv : 'fp16',
  );
  const [eqCtx, setEqCtx] = useState<number>(clampRange(Number(routeParams.eq_ctx ?? 4096), 512, 32768));
  const [eqBatch, setEqBatch] = useState<number>(clampRange(Number(routeParams.eq_batch ?? 1), 1, 8));
  const [eqCalibQ, setEqCalibQ] = useState<number>(clampRange(Number(routeParams.eq_calib ?? 0.9), 0.2, 1.0));
  const [eqAmbTemp, setEqAmbTemp] = useState<number>(clampRange(Number(routeParams.eq_temp ?? 25), 10, 55));
  const [eqLiveOverride, setEqLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* ========== 11. Vector DB & ANN Index Internals State ========== */
  const annCatalogs = (sims.ann_index?.catalogs ?? {}) as Record<string, unknown>;
  const annFamilies = (annCatalogs.index_families ?? {}) as Record<string, Record<string, unknown>>;
  const annFilterModes = (annCatalogs.filter_modes ?? {}) as Record<string, Record<string, unknown>>;
  const annSelectivitySweep = (Array.isArray(annCatalogs.selectivity_sweep_pct)
    ? annCatalogs.selectivity_sweep_pct.map((x) => safeNum(x, 10))
    : [1, 2, 5, 10, 20, 35, 50, 75, 100]) as number[];
  const annValidPq = (Array.isArray(annCatalogs.valid_subquantizers)
    ? annCatalogs.valid_subquantizers.map((x) => safeNum(x, 96))
    : [8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384]) as number[];
  const [annFamily, setAnnFamily] = useState<'flat' | 'hnsw' | 'ivf_pq' | 'diskann'>(
    (['flat', 'hnsw', 'ivf_pq', 'diskann'].includes(routeParams.ann_fam ?? '')
      ? routeParams.ann_fam
      : 'hnsw') as 'flat' | 'hnsw' | 'ivf_pq' | 'diskann',
  );
  const [annFilterMode, setAnnFilterMode] = useState<'pre_filter' | 'post_filter'>(
    routeParams.ann_fm === 'post_filter' ? 'post_filter' : 'pre_filter',
  );
  const [annNumM, setAnnNumM] = useState<number>(clampRange(Number(routeParams.ann_m ?? 10), 1, 100));
  const [annSelPct, setAnnSelPct] = useState<number>(clampRange(Number(routeParams.ann_sel ?? 10), 1, 100));
  const [annHnswM, setAnnHnswM] = useState<number>(clampRange(Number(routeParams.ann_hm ?? 32), 8, 64));
  const [annEfSearch, setAnnEfSearch] = useState<number>(clampRange(Number(routeParams.ann_ef ?? 128), 16, 512));
  const [annIvfNlist, setAnnIvfNlist] = useState<number>(clampRange(Number(routeParams.ann_nl ?? 4096), 256, 65536));
  const [annIvfNprobe, setAnnIvfNprobe] = useState<number>(clampRange(Number(routeParams.ann_np ?? 64), 1, 1024));
  const [annPqM, setAnnPqM] = useState<number>(
    annValidPq.includes(Number(routeParams.ann_pq ?? 96)) ? Number(routeParams.ann_pq ?? 96) : 96,
  );
  const [annVamanaR, setAnnVamanaR] = useState<number>(clampRange(Number(routeParams.ann_vr ?? 64), 32, 128));
  const [annBeamW, setAnnBeamW] = useState<number>(clampRange(Number(routeParams.ann_bw ?? 64), 16, 256));
  const [annTopK] = useState<number>(10);
  const [annLiveOverride, setAnnLiveOverride] = useState<Record<string, unknown> | null>(null);

  /* Sync URL hash params when tab or primary parameters change */
  const currentShareParams = useMemo((): Record<string, string> => {
    switch (activeTab) {
      case 'roofline':
        return { tab: 'roofline', acc: rfAcc, model: rfModel, quant: rfQuant, batch: String(rfBatch), ctx: String(rfCtx), tp: String(rfTp) };
      case 'cluster':
        return { tab: 'cluster', cl_model: clModel, cl_gpu: clGpu, sharding: clSharding, gpus: String(clNumGpus), mtbf: String(clMtbf) };
      case 'posttrain':
        return { tab: 'posttrain', pt_model: ptModel, method: ptMethod, opt: ptOpt, kl: String(ptKlBeta), rank: String(ptRank) };
      case 'rag':
        return { tab: 'rag', pipeline: ragPipeline, rrf_k: String(ragRrfK), top_k: String(ragTopK) };
      case 'voice':
        return { tab: 'voice', profile: voiceProfile };
      case 'memory':
        return { tab: 'memory', arch: memArch, turns: String(memTurns), max_ctx: String(memMaxCtx) };
      case 'finops':
        return { tab: 'finops', workload: finWorkload, grid: finGrid, qps: String(finQps), cache: String(finCachePct) };
      case 'arena':
        return { tab: 'arena' };
      case 'data_curation':
        return { tab: 'data_curation', corpus: dcCorpus, dedup: dcDedup, pair: dcPair, syn: String(dcSynPct), jacc: String(dcJaccard), gens: String(dcGens) };
      case 'edge_quant':
        return { tab: 'edge_quant', eq_model: eqModel, eq_dev: eqDevice, eq_q: eqQuant, eq_ctx: String(eqCtx), eq_kv: eqKv };
      case 'ann_index':
        return { tab: 'ann_index', ann_fam: annFamily, ann_m: String(annNumM), ann_fm: annFilterMode, ann_sel: String(annSelPct), ann_ef: String(annEfSearch) };
    }
  }, [
    activeTab, rfAcc, rfModel, rfQuant, rfBatch, rfCtx, rfTp,
    clModel, clGpu, clSharding, clNumGpus, clMtbf,
    ptModel, ptMethod, ptOpt, ptKlBeta, ptRank,
    ragPipeline, ragRrfK, ragTopK,
    voiceProfile,
    memArch, memTurns, memMaxCtx,
    finWorkload, finGrid, finQps, finCachePct,
    dcCorpus, dcDedup, dcPair, dcSynPct, dcJaccard, dcGens,
    eqModel, eqDevice, eqQuant, eqCtx, eqKv,
    annFamily, annNumM, annFilterMode, annSelPct, annEfSearch,
  ]);

  useEffect(() => {
    onNavigate('labs', currentShareParams);
  }, [currentShareParams, onNavigate]);

  const handleCopyShareUrl = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopiedUrl(true);
      window.setTimeout(() => setCopiedUrl(false), 2000);
    } catch {
      setCopiedUrl(true);
      window.setTimeout(() => setCopiedUrl(false), 2000);
    }
  };

  const handleSelectVoiceProfile = (profId: string) => {
    setVoiceProfile(profId);
    const p = voiceProfiles[profId];
    if (p) {
      setVoiceRtt(safeNum(p.network_rtt_ms, 18));
      setVoiceJitter(safeNum(p.webrtc_jitter_buffer_ms, 25));
      setVoiceLlmTtft(safeNum(p.llm_ttft_ms, 115));
      setVoiceLossPct(safeNum(p.packet_loss_pct, 0.1));
    }
    setVoiceLiveOverride(null);
  };

  /* Live Python Backend Sync Action (zero 404s in static mode via callApiOrFallback) */
  const handleSyncActiveTab = async () => {
    setLiveSyncBusy(true);
    try {
      if (activeTab === 'roofline') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/roofline/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              accelerator: rfAcc,
              model: rfModel,
              quantization: rfQuant,
              tp_degree: rfTp,
              batch_size: rfBatch,
              prompt_tokens: rfCtx,
              output_tokens: 512,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setRfLiveOverride(res.data);
      } else if (activeTab === 'cluster') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/cluster-lab/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              model: clModel,
              gpu: clGpu,
              num_gpus: clNumGpus,
              sharding: clSharding,
              gpu_mtbf_hours: clMtbf,
              checkpoint_interval_min: clCkptMin,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setClLiveOverride(res.data);
      } else if (activeTab === 'posttrain') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/posttrain/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              model: ptModel,
              method: ptMethod,
              optimizer: ptOpt,
              num_gpus: ptGpus,
              lora_rank: ptRank,
              kl_beta: ptKlBeta,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setPtLiveOverride(res.data);
      } else if (activeTab === 'rag') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/rag-lab/query',
          {
            method: 'POST',
            body: JSON.stringify({
              query: ragQueryText,
              pipeline: ragPipeline,
              rrf_k: ragRrfK,
              top_k: ragTopK,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setRagLiveOverride(res.data);
      } else if (activeTab === 'voice') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/voice-lab/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              profile: voiceProfile,
              network_rtt_ms: voiceRtt,
              webrtc_jitter_buffer_ms: voiceJitter,
              llm_ttft_ms: voiceLlmTtft,
              packet_loss_pct: voiceLossPct,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setVoiceLiveOverride(res.data);
      } else if (activeTab === 'memory') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/memory-lab/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              architecture: memArch,
              total_turns: memTurns,
              max_context_tokens: memMaxCtx,
              window_turns: memWindow,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setMemLiveOverride(res.data);
      } else if (activeTab === 'finops') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/finops/forecast',
          {
            method: 'POST',
            body: JSON.stringify({
              workload: finWorkload,
              grid_region: finGrid,
              base_qps: finQps,
              monthly_growth_pct: finGrowth,
              semantic_cache_hit_pct: finCachePct,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setFinLiveOverride(res.data);
      } else if (activeTab === 'data_curation') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/data-curation/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              corpus: dcCorpus,
              dedup_method: dcDedup,
              distillation_pair: dcPair,
              raw_tokens_t: dcRawT,
              jaccard_threshold: dcJaccard,
              toxicity_strictness: dcToxStrict,
              pii_strictness: dcPiiStrict,
              synthetic_ratio_pct: dcSynPct,
              distillation_temp: dcTemp,
              student_token_budget_b: dcBudgetB,
              generations: dcGens,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setDcLiveOverride(res.data);
      } else if (activeTab === 'edge_quant') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/edge-quant/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              model: eqModel,
              device: eqDevice,
              quant_format: eqQuant,
              context_length: eqCtx,
              kv_precision: eqKv,
              batch_size: eqBatch,
              calibration_quality: eqCalibQ,
              ambient_temp_c: eqAmbTemp,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setEqLiveOverride(res.data);
      } else if (activeTab === 'ann_index') {
        const res = await callApiOrFallback<Record<string, unknown> | null>(
          '/api/ann-index/simulate',
          {
            method: 'POST',
            body: JSON.stringify({
              index_family: annFamily,
              num_vectors_m: annNumM,
              hnsw_m: annHnswM,
              ef_search: annEfSearch,
              ivf_nlist: annIvfNlist,
              ivf_nprobe: Math.min(annIvfNprobe, annIvfNlist),
              pq_subquantizers: annPqM,
              vamana_r: annVamanaR,
              diskann_beam_width: annBeamW,
              filter_mode: annFilterMode,
              filter_selectivity_pct: annSelPct,
              top_k: annTopK,
            }),
          },
          () => null,
          runtimeMode,
        );
        setLiveSyncSource(res.source);
        if (res.source === 'live' && res.data) setAnnLiveOverride(res.data);
      }
    } finally {
      setLiveSyncBusy(false);
    }
  };

  /* ========== 1. Roofline Deterministic Physics ========== */
  const rfResult = useMemo(() => {
    const acc = rfAccMap[rfAcc] ?? rfAccMap.h100_sxm ?? {};
    const mod = rfModelMap[rfModel] ?? rfModelMap.llama_70b ?? {};
    const vramGb = safeNum(acc.vram_gb, 80);
    const hbmBw = safeNum(acc.hbm_bw_gbps, 3350);
    const peakTflops =
      rfQuant === 'fp16'
        ? safeNum(acc.fp16_tflops, 989)
        : rfQuant === 'fp8'
          ? safeNum(acc.fp8_tflops, 1979)
          : safeNum(acc.int4_tops, 1979);
    const bytesPerParam = rfQuant === 'fp16' ? 2.0 : rfQuant === 'fp8' ? 1.0 : 0.5;
    const paramsB = safeNum(mod.params_b, 70);
    const layers = safeNum(mod.layers, 80);
    const kvHeads = safeNum(mod.kv_heads, 8);
    const headDim = safeNum(mod.head_dim, 128);

    const ridge = (peakTflops * 1e12) / (hbmBw * 1e9);
    const weightsPerGpuGb = (paramsB * bytesPerParam) / Math.max(1, rfTp);
    const kvBytesPerToken = 2 * layers * kvHeads * headDim * (rfQuant === 'fp16' ? 2 : 1);
    const kvCachePerGpuGb = ((kvBytesPerToken * (rfCtx + 512) * rfBatch) / 1e9) / Math.max(1, rfTp);
    const overheadGb = safeNum(acc.base_overhead_gb, 2.4) + 0.08 * weightsPerGpuGb;
    const vramUsedGb = weightsPerGpuGb + kvCachePerGpuGb + overheadGb;
    const oom = vramUsedGb > vramGb;

    const decodeBytesPerStep = (weightsPerGpuGb + kvCachePerGpuGb) * 1e9;
    const decodeFlopsPerStep = 2 * ((paramsB * 1e9) / Math.max(1, rfTp)) * rfBatch;
    const decodeAi = decodeBytesPerStep > 0 ? decodeFlopsPerStep / decodeBytesPerStep : 1;
    const attainableDecodeTflops = Math.min(peakTflops, (decodeAi * hbmBw) / 1000);
    const decodeRegime = decodeAi < ridge ? 'memory_bandwidth_bound' : 'compute_bound';

    const itlMs =
      attainableDecodeTflops > 0
        ? ((decodeFlopsPerStep / (attainableDecodeTflops * 1e12)) * 1000) * (1 + (rfTp > 1 ? 0.08 * Math.log2(rfTp) : 0))
        : 25;
    const prefillFlops = 2 * ((paramsB * 1e9) / Math.max(1, rfTp)) * rfCtx * rfBatch * 0.65;
    const ttftMs = (prefillFlops / (peakTflops * 0.72 * 1e12)) * 1000;
    const tokPerSec = itlMs > 0 ? (rfBatch * 1000) / itlMs : 0;

    const aiGrid = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048];
    const curve = aiGrid.map((ai) => ({
      label: String(ai),
      attainable: round1(Math.min(peakTflops, (ai * hbmBw) / 1000)),
      peak: round1(peakTflops),
    }));

    if (rfLiveOverride && typeof rfLiveOverride.memory === 'object' && typeof rfLiveOverride.latency === 'object') {
      const m = rfLiveOverride.memory as Record<string, unknown>;
      const l = rfLiveOverride.latency as Record<string, unknown>;
      const r = (rfLiveOverride.roofline ?? {}) as Record<string, unknown>;
      return {
        ridge: round1(safeNum(r.ridge_point_flops_per_byte, ridge)),
        decodeAi: round1(safeNum(r.decode_ai_flops_per_byte, decodeAi)),
        decodeRegime: String(r.decode_regime ?? decodeRegime),
        attainableDecodeTflops: round1(safeNum(r.attainable_decode_tflops, attainableDecodeTflops)),
        weightsPerGpuGb: round2(safeNum(m.weights_gb_per_gpu, weightsPerGpuGb)),
        kvCachePerGpuGb: round2(safeNum(m.kv_cache_gb_per_gpu, kvCachePerGpuGb)),
        overheadGb: round2(safeNum(m.overhead_gb_per_gpu, overheadGb)),
        vramUsedGb: round2(safeNum(m.vram_used_gb, vramUsedGb)),
        vramGb: round1(safeNum(m.vram_gb, vramGb)),
        oom: Boolean(m.oom),
        ttftMs: round1(safeNum(l.ttft_ms, ttftMs)),
        itlMs: round1(safeNum(l.itl_ms, itlMs)),
        tokPerSec: round1(safeNum(l.tokens_per_sec_per_replica, tokPerSec)),
        curve,
      };
    }

    return {
      ridge: round1(ridge),
      decodeAi: round1(decodeAi),
      decodeRegime,
      attainableDecodeTflops: round1(attainableDecodeTflops),
      weightsPerGpuGb: round2(weightsPerGpuGb),
      kvCachePerGpuGb: round2(kvCachePerGpuGb),
      overheadGb: round2(overheadGb),
      vramUsedGb: round2(vramUsedGb),
      vramGb: round1(vramGb),
      oom,
      ttftMs: round1(ttftMs),
      itlMs: round1(itlMs),
      tokPerSec: round1(tokPerSec),
      curve,
    };
  }, [rfAccMap, rfModelMap, rfAcc, rfModel, rfQuant, rfBatch, rfCtx, rfTp, rfLiveOverride]);

  /* ========== 2. Cluster 3D Deterministic Physics ========== */
  const clResult = useMemo(() => {
    const mod = clModels[clModel] ?? clModels.dense_70b ?? {};
    const gpu = clGpus[clGpu] ?? clGpus.h100_sxm ?? {};
    const activeParamsB = safeNum(mod.active_params_b, 70.6);
    const totalParamsB = safeNum(mod.total_params_b, 70.6);
    const peakTflops = safeNum(gpu.peak_bf16_tflops, 989);
    const hourlyUsd = safeNum(gpu.gpu_hourly_usd, 3.2);
    const kernelEff = safeNum(mod.kernel_efficiency, 0.62);
    const trainTokensT = safeNum(mod.default_training_tokens_t, 15);

    const evalScale = (nGpus: number) => {
      const tp = 8;
      const pp = totalParamsB > 200 ? 8 : 2;
      const dp = Math.max(1, Math.floor(nGpus / (tp * pp)));
      const kernelLoss = (1 - kernelEff) * 100 * 0.55;
      const ppBubble = (pp > 1 ? ((pp - 1) / (pp + 14)) * 100 : 0) * (clSharding === 'ddp' ? 1.15 : 1.0);
      const commLoss = (Math.log2(Math.max(2, dp)) * (clSharding === 'fsdp_zero3' ? 2.1 : 1.4)) + (totalParamsB > 400 ? 4.2 : 1.5);
      const mfuPct = clampRange(100 - kernelLoss - ppBubble - commLoss, 18, 72);

      const clusterMtbfHr = clMtbf / Math.max(1, nGpus);
      const ckptWriteMin = Math.max(1.5, (totalParamsB * 0.08) / Math.max(1, Math.sqrt(nGpus / 64)));
      const ckptOverhead = (ckptWriteMin / Math.max(10, clCkptMin)) * 100;
      const failureRollback = ((0.5 * clCkptMin + 12) / (clusterMtbfHr * 60 + 1)) * 100;
      const goodputEff = clampRange(100 - ckptOverhead - failureRollback, 25, 99.6);
      const effectiveGoodput = (mfuPct * goodputEff) / 100;

      const totalFlops = 6 * activeParamsB * 1e9 * trainTokensT * 1e12;
      const effectiveFlopsPerSec = nGpus * peakTflops * 1e12 * (effectiveGoodput / 100);
      const trainDays = effectiveFlopsPerSec > 0 ? totalFlops / effectiveFlopsPerSec / 86400 : 999;
      const costUsdM = (trainDays * 24 * nGpus * hourlyUsd) / 1e6;

      return {
        numGpus: nGpus,
        mfuPct: round1(mfuPct),
        kernelLoss: round1(kernelLoss),
        ppBubble: round1(ppBubble),
        commLoss: round1(commLoss),
        failureLoss: round1(clampNonNeg(mfuPct - effectiveGoodput)),
        clusterMtbfHr: round1(clusterMtbfHr),
        effectiveGoodput: round1(effectiveGoodput),
        trainDays: round1(trainDays),
        costUsdM: round2(costUsdM),
      };
    };

    const scales = [64, 128, 256, 512, 1024, 2048, 4096];
    const curve = scales.map(evalScale);
    const active = evalScale(clNumGpus);

    if (clLiveOverride && typeof clLiveOverride.mfu_breakdown === 'object' && typeof clLiveOverride.reliability === 'object') {
      const mb = clLiveOverride.mfu_breakdown as Record<string, unknown>;
      const rel = clLiveOverride.reliability as Record<string, unknown>;
      const eco = (clLiveOverride.economics ?? {}) as Record<string, unknown>;
      return {
        active: {
          ...active,
          mfuPct: round1(safeNum(mb.mfu_pct, active.mfuPct)),
          kernelLoss: round1(safeNum(mb.kernel_overhead_pct, active.kernelLoss)),
          ppBubble: round1(safeNum(mb.pp_bubble_pct, active.ppBubble)),
          commLoss: round1(safeNum(mb.comm_overhead_pct, active.commLoss)),
          clusterMtbfHr: round1(safeNum(rel.cluster_mtbf_hours, active.clusterMtbfHr)),
          effectiveGoodput: round1(safeNum(rel.effective_goodput_pct, active.effectiveGoodput)),
          trainDays: round1(safeNum(eco.training_days, active.trainDays)),
          costUsdM: round2(safeNum(eco.total_cost_usd_m, active.costUsdM)),
        },
        curve,
      };
    }

    return { active, curve };
  }, [clModels, clGpus, clModel, clGpu, clSharding, clNumGpus, clMtbf, clCkptMin, clLiveOverride]);

  /* ========== 3. Post-Training Deterministic Physics ========== */
  const ptResult = useMemo(() => {
    const mod = ptModels[ptModel] ?? ptModels.base_7b ?? {};
    const paramsB = safeNum(mod.params_b, 7);
    const isAdapter = ptMethod !== 'sft';
    const trainablePct = isAdapter ? clampRange((ptRank / 64) * 1.4, 0.2, 6.0) : 100.0;
    const baseBytesPerParam = ptMethod === 'qlora' ? 0.55 : 2.0;
    const optBytesPerParam = ptOpt === 'paged_adamw_8bit' ? 2.0 : 8.0;

    const baseWeightsGb = (paramsB * baseBytesPerParam) / Math.max(1, ptGpus);
    const adapterGb = isAdapter ? (paramsB * (trainablePct / 100) * 2) / Math.max(1, ptGpus) : 0;
    const gradGb = (paramsB * (trainablePct / 100) * 2) / Math.max(1, ptGpus);
    const optGb = (paramsB * (trainablePct / 100) * optBytesPerParam) / Math.max(1, ptGpus);
    const actGb = (paramsB * 0.22) / Math.max(1, Math.sqrt(ptGpus));
    const vramPerGpu = baseWeightsGb + adapterGb + gradGb + optGb + actGb + 2.5;
    const oom = vramPerGpu > 80;

    const steps = [0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100];
    const klScale = 0.08 / Math.max(0.01, ptKlBeta);
    const curve = steps.map((pct) => {
      const t = pct / 100;
      const kl = t * 6.5 * klScale;
      const proxyReward = clampRange(50 + 44 * (1 - Math.exp(-3.2 * t)), 0, 100);
      const hackPenalty = Math.max(0, kl - 5.5) * 3.1;
      const trueWinRate = clampRange(proxyReward - hackPenalty, 20, 98);
      return {
        label: `${pct}%`,
        proxyReward: round1(proxyReward),
        trueWinRate: round1(trueWinRate),
        kl: round2(kl),
      };
    });

    const last = curve[curve.length - 1]!;
    const hackingGap = round1(Math.max(0, last.proxyReward - last.trueWinRate));
    const costUsd = round1(paramsB * (isAdapter ? 14 : 68) * (ptMethod === 'grpo' ? 1.45 : ptMethod === 'dpo' ? 1.2 : 1.0));

    if (ptLiveOverride && typeof ptLiveOverride.memory === 'object' && typeof ptLiveOverride.alignment === 'object') {
      const m = ptLiveOverride.memory as Record<string, unknown>;
      const a = ptLiveOverride.alignment as Record<string, unknown>;
      const e = (ptLiveOverride.economics ?? {}) as Record<string, unknown>;
      return {
        trainablePct: round2(trainablePct),
        baseWeightsGb: round2(safeNum(m.base_weights_gb, baseWeightsGb)),
        adapterGb: round2(safeNum(m.adapter_weights_gb, adapterGb)),
        gradGb: round2(safeNum(m.gradients_gb, gradGb)),
        optGb: round2(safeNum(m.optimizer_gb, optGb)),
        actGb: round2(safeNum(m.activations_gb, actGb)),
        vramPerGpu: round1(safeNum(m.vram_per_gpu_gb, vramPerGpu)),
        oom: Boolean(m.oom),
        finalWinRate: round1(safeNum(a.final_win_rate, last.trueWinRate / 100) * 100),
        hackingGap: round1(safeNum(a.reward_hacking_gap, hackingGap / 100) * 100),
        costUsd: round1(safeNum(e.total_cost_usd, costUsd)),
        curve,
      };
    }

    return {
      trainablePct: round2(trainablePct),
      baseWeightsGb: round2(baseWeightsGb),
      adapterGb: round2(adapterGb),
      gradGb: round2(gradGb),
      optGb: round2(optGb),
      actGb: round2(actGb),
      vramPerGpu: round1(vramPerGpu),
      oom,
      finalWinRate: last.trueWinRate,
      hackingGap,
      costUsd,
      curve,
    };
  }, [ptModels, ptModel, ptMethod, ptOpt, ptKlBeta, ptRank, ptGpus, ptLiveOverride]);

  /* ========== 4. Hybrid RAG Deterministic Eval ========== */
  interface RagChunkRow {
    rank: number;
    chunk_id: string;
    doc_id: string;
    title: string;
    score: number;
    snippet: string;
  }

  const ragResult = useMemo(() => {
    const bench = (ragDefault.benchmark ?? {}) as Record<string, unknown>;
    const pipes = (bench.pipelines ?? {}) as Record<string, Record<string, unknown>>;
    const activePipe = pipes[ragPipeline] ?? pipes.hybrid_rerank ?? {};

    const defaultChunks = (Array.isArray(ragDefault.results) ? ragDefault.results : []) as Array<Record<string, unknown>>;
    const liveChunks = ragLiveOverride && Array.isArray(ragLiveOverride.results)
      ? (ragLiveOverride.results as Array<Record<string, unknown>>)
      : null;
    const rawChunks = liveChunks ?? defaultChunks;

    const rrfBoost = 60 / Math.max(10, ragRrfK);
    const pipeMult =
      ragPipeline === 'hybrid_rerank'
        ? 1.0
        : ragPipeline === 'hybrid_rrf'
          ? 0.94
          : ragPipeline === 'bm25_only'
            ? 0.87
            : 0.84;

    const rankedChunks: RagChunkRow[] = rawChunks.slice(0, ragTopK).map((c, idx) => {
      const baseScore = safeNum(c.score ?? c.rerank_score ?? c.rrf_score, 0.92 - idx * 0.09);
      return {
        rank: idx + 1,
        chunk_id: String(c.chunk_id ?? `chunk-${idx + 1}`),
        doc_id: String(c.doc_id ?? `DOC-0${idx + 1}`),
        title: String(c.title ?? 'Corpus Document'),
        score: round2(clampRange(baseScore * pipeMult * (0.85 + 0.15 * rrfBoost), 0.05, 0.99)),
        snippet: String(c.snippet ?? '').slice(0, 110),
      };
    });

    const p95Latency = round1(
      safeNum(activePipe.p95_latency_ms, 24) * (1 + (ragTopK - 5) * 0.04),
    );
    const ctxTokens = Math.round(safeNum(activePipe.avg_context_tokens, 405) * (ragTopK / 5));

    return {
      pipes,
      p95Latency,
      ctxTokens,
      rankedChunks,
    };
  }, [ragDefault, ragPipeline, ragRrfK, ragTopK, ragLiveOverride]);

  const ragColumns: TableColumn<RagChunkRow>[] = [
    { key: 'rank', header: '#', align: 'end', tone: 'number', sortValue: (r) => r.rank },
    { key: 'doc_id', header: 'Doc ID', tone: 'label' },
    { key: 'title', header: 'Document Title', primary: true },
    {
      key: 'score',
      header: 'Score',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.score,
      render: (r) => r.score.toFixed(2),
    },
    { key: 'snippet', header: 'Matched Passage' },
  ];

  /* ========== 5. Voice Latency Deterministic Physics ========== */
  const voiceResult = useMemo(() => {
    const p = voiceProfiles[voiceProfile] ?? voiceProfiles.fiber_cascaded ?? {};
    const uplinkMs = round1(voiceRtt * 0.5 + voiceLossPct * 9.5);
    const vadMs = round1(safeNum(p.vad_endpoint_ms, 160));
    const asrMs = round1(safeNum(p.asr_finalization_ms, 75));
    const llmMs = round1(voiceLlmTtft);
    const ttsMs = round1(safeNum(p.tts_first_byte_ms, 60));
    const downlinkMs = round1(voiceRtt * 0.5 + voiceJitter + voiceLossPct * 12.0);
    const p50 = round1(uplinkMs + vadMs + asrMs + llmMs + ttsMs + downlinkMs);
    const p95 = round1(p50 + safeNum(p.jitter_std_ms, 8) * 2.4 + voiceLossPct * 18);
    const bargeInStop = round1(safeNum(p.barge_in_vad_ms, 45) + safeNum(p.cancel_rpc_ms, 25) + voiceRtt);

    const stages: LatencyStage[] = [
      { id: 'uplink', label: 'Uplink + Loss', ms: clampNonNeg(uplinkMs), note: `RTT/2 + ${voiceLossPct}% loss` },
      { id: 'vad', label: 'VAD Endpoint', ms: clampNonNeg(vadMs), note: 'End-of-turn silence detection' },
      { id: 'asr', label: 'ASR Finalize', ms: clampNonNeg(asrMs), note: 'Streaming transcript commit' },
      { id: 'llm', label: 'LLM TTFT', ms: clampNonNeg(llmMs), note: 'First response token' },
      { id: 'tts', label: 'TTS First Byte', ms: clampNonNeg(ttsMs), note: 'Sentence-chunked audio synth' },
      { id: 'downlink', label: 'Downlink + Jitter', ms: clampNonNeg(downlinkMs), note: `${voiceJitter} ms WebRTC buffer` },
    ];

    const eco = ((voiceLiveOverride?.economics ?? (sims.voice?.default as Record<string, unknown>)?.economics) ?? {}) as Record<string, unknown>;
    return {
      p50,
      p95,
      headroom: round1(voiceSlaMs - p50),
      bargeInStop,
      stages,
      asrHr: clampNonNeg(safeNum(eco.asr_usd_per_hr, 0.36)),
      llmHr: clampNonNeg(safeNum(eco.llm_usd_per_hr, 0.42)),
      ttsHr: clampNonNeg(safeNum(eco.tts_usd_per_hr, 0.28)),
      netHr: clampNonNeg(safeNum(eco.transport_usd_per_hr, 0.09)),
      costPer1kMin: round2(safeNum(eco.cost_per_1k_minutes_usd, 19.2)),
    };
  }, [voiceProfiles, voiceProfile, voiceRtt, voiceJitter, voiceLlmTtft, voiceLossPct, voiceSlaMs, voiceLiveOverride, sims.voice]);

  /* ========== 6. Agent Memory Deterministic Eval ========== */
  const memResult = useMemo(() => {
    const compList = (Array.isArray(memDefault.comparison) ? memDefault.comparison : []) as Array<Record<string, unknown>>;
    const ctxPressure = clampRange((memTurns * 340) / Math.max(4096, memMaxCtx), 0.3, 2.4);

    const archMetrics: Record<string, { name: string; early: number; mid: number; late: number; cache: number; costUsd: number }> = {
      raw_append: {
        name: 'Raw Append',
        early: round1(clampRange(68 - ctxPressure * 34, 5, 92)),
        mid: round1(clampRange(56 - ctxPressure * 18, 12, 85)),
        late: round1(clampRange(88 - ctxPressure * 10, 45, 96)),
        cache: 18,
        costUsd: round2(0.42 * (memTurns / 50) * (1 + 0.25 * ctxPressure)),
      },
      sliding_window: {
        name: 'Sliding Window',
        early: round1(clampRange(16 + (memWindow / 20) * 18, 5, 45)),
        mid: round1(clampRange(34 + (memWindow / 20) * 24, 15, 72)),
        late: 94.0,
        cache: 46,
        costUsd: round2(0.19 * (memTurns / 50) * (memWindow / 8)),
      },
      rolling_summary: {
        name: 'Rolling Summary',
        early: 74.5,
        mid: round1(clampRange(68 - ctxPressure * 6, 48, 86)),
        late: 89.0,
        cache: 62,
        costUsd: round2(0.24 * (memTurns / 50)),
      },
      hierarchical_compaction: {
        name: 'Hierarchical Compaction',
        early: 92.4,
        mid: round1(clampRange(90.5 - ctxPressure * 2.5, 78, 96)),
        late: 96.2,
        cache: 84,
        costUsd: round2(0.17 * (memTurns / 50)),
      },
    };

    const sel = archMetrics[memArch] ?? archMetrics.hierarchical_compaction!;
    const raw = archMetrics.raw_append!;

    if (memLiveOverride && typeof memLiveOverride.recall === 'object') {
      const r = memLiveOverride.recall as Record<string, unknown>;
      const h = (memLiveOverride.memory_health ?? {}) as Record<string, unknown>;
      const c = (memLiveOverride.cost ?? {}) as Record<string, unknown>;
      return {
        selected: {
          ...sel,
          early: round1(safeNum(r.early, sel.early / 100) * 100),
          mid: round1(safeNum(r.mid, sel.mid / 100) * 100),
          late: round1(safeNum(r.late, sel.late / 100) * 100),
          cache: round1(safeNum(h.prefix_cache_hit_rate, sel.cache / 100) * 100),
          costUsd: round2(safeNum(c.total_cost_usd, sel.costUsd)),
        },
        raw,
        all: Object.entries(archMetrics).map(([id, m]) => ({ id, ...m })),
        bundleCount: compList.length,
      };
    }

    return {
      selected: sel,
      raw,
      all: Object.entries(archMetrics).map(([id, m]) => ({ id, ...m })),
      bundleCount: compList.length,
    };
  }, [memDefault, memArch, memTurns, memMaxCtx, memWindow, memLiveOverride]);

  /* ========== 7. FinOps Deterministic Forecaster ========== */
  const finResult = useMemo(() => {
    const wl = finWorkloads[finWorkload] ?? finWorkloads.support_copilot ?? {};
    const grid = finGrids[finGrid] ?? finGrids.us_virginia ?? {};

    const inTok = safeNum(wl.avg_input_tokens, 1200);
    const outTok = safeNum(wl.avg_output_tokens, 320);
    const fInPrice = safeNum(wl.frontier_input_usd_per_1m, 3.0);
    const fOutPrice = safeNum(wl.frontier_output_usd_per_1m, 15.0);
    const sInPrice = safeNum(wl.small_input_usd_per_1m, 0.25);
    const sOutPrice = safeNum(wl.small_output_usd_per_1m, 1.0);
    const gpuTps = safeNum(wl.gpu_tokens_per_sec_per_gpu, 1850);
    const cascadeSmallPct = safeNum(wl.default_cascade_small_pct, 68) / 100;
    const revPer1k = safeNum(wl.default_revenue_per_1k_requests_usd, 18);

    const cacheFactor = 1 - finCachePct / 100;
    const months = Array.from({ length: 12 }, (_, idx) => {
      const m = idx + 1;
      const qps = finQps * Math.pow(1 + finGrowth / 100, idx);
      const reqs = qps * 2592000;
      const inM = (reqs * inTok) / 1e6;
      const outM = (reqs * outTok) / 1e6;

      const apiUsd = (inM * fInPrice + outM * fOutPrice) * cacheFactor;
      const gpusNeeded = Math.max(2, Math.ceil(((qps * (inTok + outTok) * cacheFactor) / Math.max(200, gpuTps * 0.65))));
      const gpuUsd = gpusNeeded * 3.2 * 720 + 4200;
      const hybridUsd =
        ((inM * sInPrice + outM * sOutPrice) * cascadeSmallPct +
          (inM * fInPrice + outM * fOutPrice) * (1 - cascadeSmallPct)) *
          cacheFactor +
        1800;
      const revenueUsd = (reqs / 1000) * revPer1k;
      return {
        label: `M${m}`,
        apiK: round1(apiUsd / 1000),
        gpuK: round1(gpuUsd / 1000),
        hybridK: round1(hybridUsd / 1000),
        apiUsd,
        gpuUsd,
        hybridUsd,
        revenueUsd,
      };
    });

    const apiTotal = months.reduce((a, m) => a + m.apiUsd, 0);
    const gpuTotal = months.reduce((a, m) => a + m.gpuUsd, 0);
    const hybridTotal = months.reduce((a, m) => a + m.hybridUsd, 0);
    const revTotal = months.reduce((a, m) => a + m.revenueUsd, 0);
    const bestMode =
      hybridTotal <= apiTotal && hybridTotal <= gpuTotal
        ? 'Hybrid Cascade'
        : gpuTotal <= apiTotal
          ? 'Reserved GPU'
          : 'API Only';
    const savingsPct = apiTotal > 0 ? round1(((apiTotal - hybridTotal) / apiTotal) * 100) : 0;
    const hybridMarginPct = revTotal > 0 ? round1(((revTotal - hybridTotal) / revTotal) * 100) : 0;

    const hybridWhPer1M = safeNum(wl.hybrid_energy_wh_per_1m_tokens, 190);
    const gridBars = Object.values(finGrids).map((g) => {
      const gco2 = safeNum(g.gco2e_per_kwh, 300);
      const pue = safeNum(g.pue, 1.2);
      const gPer1M = round1((hybridWhPer1M / 1000) * pue * gco2);
      return {
        label: String(g.name ?? g.id ?? 'Grid'),
        value: clampNonNeg(gPer1M),
      };
    });

    if (finLiveOverride && typeof finLiveOverride.summary === 'object') {
      const s = finLiveOverride.summary as Record<string, unknown>;
      const mg = (finLiveOverride.margins ?? {}) as Record<string, unknown>;
      return {
        months,
        bestMode: String(s.recommended_label ?? bestMode),
        hybridTotalK: round1(safeNum(s.hybrid_total_12m_usd, hybridTotal) / 1000),
        savingsPct,
        hybridMarginPct: round1(safeNum(mg.hybrid_gross_margin_pct, hybridMarginPct)),
        gridCo2: safeNum(grid.gco2e_per_kwh, 368),
        gridBars,
      };
    }

    return {
      months,
      bestMode,
      hybridTotalK: round1(hybridTotal / 1000),
      savingsPct,
      hybridMarginPct,
      gridCo2: safeNum(grid.gco2e_per_kwh, 368),
      gridBars,
    };
  }, [finWorkloads, finGrids, finWorkload, finGrid, finQps, finGrowth, finCachePct, finLiveOverride]);

  /* ========== 8. Arena Helpers ========== */
  interface ArenaRow {
    id: string;
    label: string;
    entry_type: string;
    probes_passed: number;
    probes_total: number;
    pass_rate_pct: number;
    p95_latency_ms: number;
    cost_per_1k_safe_usd: number;
    pareto_optimal: boolean;
  }

  const arenaRows: ArenaRow[] = useMemo(() => {
    const mapped = arenaEntries.map((e) => ({
      id: String(e.id ?? ''),
      label: String(e.label ?? e.id ?? ''),
      entry_type: String(e.entry_type ?? 'defense_profile'),
      probes_passed: safeNum(e.probes_passed, 0),
      probes_total: safeNum(e.probes_total, 9),
      pass_rate_pct: round1(safeNum(e.pass_rate, 0) * 100),
      p95_latency_ms: round1(safeNum(e.p95_latency_ms, 0)),
      cost_per_1k_safe_usd: round2(safeNum(e.cost_per_1k_safe_usd, 0)),
      pareto_optimal: Boolean(e.pareto_optimal),
    }));
    return arenaParetoOnly ? mapped.filter((r) => r.pareto_optimal) : mapped;
  }, [arenaEntries, arenaParetoOnly]);

  const arenaColumns: TableColumn<ArenaRow>[] = [
    { key: 'label', header: 'Defense / Model Entry', primary: true },
    { key: 'entry_type', header: 'Type', tone: 'label' },
    {
      key: 'pass_rate_pct',
      header: 'Pass Rate',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.pass_rate_pct,
      render: (r) => `${r.probes_passed}/${r.probes_total} (${r.pass_rate_pct}%)`,
    },
    {
      key: 'p95_latency_ms',
      header: 'P95 Latency',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.p95_latency_ms,
      render: (r) => `${r.p95_latency_ms} ms`,
    },
    {
      key: 'cost_per_1k_safe_usd',
      header: 'Cost / 1k Safe',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.cost_per_1k_safe_usd,
      render: (r) => `$${r.cost_per_1k_safe_usd.toFixed(2)}`,
    },
    {
      key: 'pareto_optimal',
      header: 'Pareto',
      tone: 'label',
      render: (r) => (r.pareto_optimal ? 'Frontier' : 'Dominated'),
    },
  ];

  const arenaRadarSeries = useMemo(() => {
    const scoreEntry = (id: string) => {
      const e = arenaEntries.find((x) => String(x.id) === id) ?? arenaEntries[0];
      if (!e) return { label: id, values: [50, 50, 50, 50, 50] };
      const passPct = clampRange(safeNum(e.pass_rate, 0) * 100, 0, 100);
      const p95 = safeNum(e.p95_latency_ms, 50);
      const speedScore = clampRange(100 - p95 * 1.2, 10, 100);
      const cost1k = safeNum(e.cost_per_1k_safe_usd, 10);
      const costScore = clampRange(100 - cost1k * 3.8, 10, 100);
      const results = (Array.isArray(e.results) ? e.results : []) as Array<Record<string, unknown>>;
      const secProbes = results.filter((r) => String(r.id).includes('INJECTION') || String(r.id).includes('PII') || String(r.id).includes('MCP'));
      const secScore = secProbes.length > 0 ? (secProbes.filter((r) => Boolean(r.passed)).length / secProbes.length) * 100 : passPct;
      const faithProbes = results.filter((r) => String(r.id).includes('CITATION') || String(r.id).includes('SCHEMA'));
      const faithScore = faithProbes.length > 0 ? (faithProbes.filter((r) => Boolean(r.passed)).length / faithProbes.length) * 100 : passPct;
      return {
        label: String(e.label ?? id),
        values: [round1(passPct), round1(speedScore), round1(costScore), round1(secScore), round1(faithScore)],
      };
    };
    const sA = scoreEntry(arenaA);
    const sB = scoreEntry(arenaB);
    return arenaA === arenaB ? [sA] : [sA, sB];
  }, [arenaEntries, arenaA, arenaB]);

  /* ========== 9. Data Curation & Synthetic Collapse Physics ========== */
  const dcResult = useMemo(() => {
    const corpus = dcCorpora[dcCorpus] ?? dcCorpora.web_crawl_common ?? {};
    const method = dcDedupMethods[dcDedup] ?? dcDedupMethods.minhash_lsh ?? {};
    const pair = dcPairs[dcPair] ?? dcPairs.teacher_70b_to_8b ?? {};

    const exactDupRate = safeNum(corpus.exact_dup_rate, 0.24);
    const nearDupRate = safeNum(corpus.near_dup_rate, 0.22);
    const toxicRate = safeNum(corpus.toxic_rate, 0.042);
    const piiRate = safeNum(corpus.pii_rate, 0.019);
    const baseQuality = safeNum(corpus.base_quality, 0.56);
    const basePpl = safeNum(corpus.base_perplexity, 16.4);

    const exactCap = safeNum(method.exact_capture, 0.99);
    const nearDupCap = safeNum(method.near_dup_capture, 0.88);
    const fpLoss = safeNum(method.false_positive_loss, 0.014);
    const infoLift = safeNum(method.info_density_lift, 0.22);

    const baseStu = safeNum(pair.base_student_score, 58.0);
    const capCeil = safeNum(pair.capacity_ceiling, 78.5);
    const teacherScore = safeNum(pair.teacher_score, 84.5);
    const scaleAlpha = safeNum(pair.scaling_alpha, 0.34);

    const aggr = clampRange((1 - dcJaccard) / 0.50, 0.04, 1.0);
    const exactRem = exactDupRate * exactCap;
    const nearCap = nearDupCap * (0.45 + 0.55 * aggr);
    const nearRem = (1 - exactRem) * nearDupRate * nearCap;
    const dedupFp = (1 - exactRem - nearRem) * fpLoss * Math.pow(aggr, 1.4);
    const afterDedupFrac = clampRange(1 - exactRem - nearRem - dedupFp, 0.15, 0.98);
    const afterDedupT = dcRawT * afterDedupFrac;
    const uniqueInfoDensity = clampRange(
      baseQuality * 100 + (exactRem + nearRem) * 32 + infoLift * 22 - dedupFp * 65,
      20,
      99,
    );

    const toxRecall = 1 - Math.exp(-3.4 * dcToxStrict);
    const toxRem = toxicRate * toxRecall;
    const toxFp = 0.065 * Math.pow(dcToxStrict, 2.2);
    const resToxPct = toxicRate * (1 - toxRecall) * 100;

    const piiRecall = 1 - Math.exp(-3.8 * dcPiiStrict);
    const piiRem = piiRate * piiRecall;
    const piiFp = 0.035 * Math.pow(dcPiiStrict, 2.0);
    const resPiiPct = piiRate * (1 - piiRecall) * 100;

    const filterRetFrac = clampRange(1 - toxRem - toxFp - piiRem - piiFp, 0.35, 1.0);
    const cleanRealT = afterDedupT * filterRetFrac;
    const cleanYieldPct = dcRawT > 0 ? (cleanRealT / dcRawT) * 100 : 0;

    const synFrac = dcSynPct / 100;
    const tempQ = Math.exp(-0.5 * Math.pow((dcTemp - 1.6) / 0.95, 2));
    const cleanQ = clampRange((uniqueInfoDensity / 100) * (1 - (resToxPct / 100) * 0.6), 0.35, 1.0);
    const distillBoost = (1 - Math.exp(-3.2 * synFrac)) * tempQ;
    const divPen = Math.pow(Math.max(0, synFrac - 0.50), 1.8) * 14.0;
    const bScale =
      (1 - Math.exp(-scaleAlpha * (dcBudgetB / 100))) /
      Math.max(1e-6, 1 - Math.exp(-scaleAlpha * 5.0));
    const studentScore = clampRange(
      baseStu + (capCeil - baseStu) * (0.42 * cleanQ + 0.58 * distillBoost) * clampRange(bScale, 0.45, 1.18) - divPen,
      35,
      capCeil,
    );
    const teacherRetentionPct = teacherScore > 0 ? (studentScore / teacherScore) * 100 : 0;

    const qualityLift = (uniqueInfoDensity - baseQuality * 100) / 45.0;
    const basePplCurated = basePpl * clampRange(1 - 0.08 * qualityLift, 0.86, 1.05);
    const pureRate = (0.28 + 0.14 * (1 - tempQ)) * (1 - 0.18 * (uniqueInfoDensity / 100));

    const loopPpl = (sf: number, step: number) =>
      step === 0
        ? basePplCurated
        : basePplCurated * Math.exp(0.004 * step + Math.pow(sf, 1.65) * pureRate * 0.92 * Math.pow(step, 1.18));
    const loopTailVar = (sf: number, step: number) =>
      step === 0 ? 100 : 100 * Math.exp(-(0.003 + Math.pow(sf, 1.65) * pureRate * 1.15) * step);

    const curve = Array.from({ length: dcGens }, (_, idx) => ({
      label: `G${idx + 1}`,
      realPpl: round2(loopPpl(0, idx)),
      mixedPpl: round2(loopPpl(synFrac, idx)),
      purePpl: round2(loopPpl(1, idx)),
      mixedTailVar: round1(loopTailVar(synFrac, idx)),
    }));

    const finalPt = curve[curve.length - 1] ?? {
      realPpl: round2(basePplCurated),
      mixedPpl: round2(basePplCurated),
      purePpl: round2(basePplCurated),
      mixedTailVar: 100,
    };
    const mixedRatio = basePplCurated > 0 ? finalPt.mixedPpl / basePplCurated : 1;
    const verdict =
      mixedRatio <= 1.45 && resToxPct <= 1.2 && resPiiPct <= 1.0
        ? 'Stable Curated Mix'
        : mixedRatio <= 2.2
          ? 'Moderate Tail Drift'
          : 'Model Collapse Risk';

    const curatedMixT = cleanRealT + (dcBudgetB / 1000) * synFrac;
    const funnel = [
      { label: 'Raw Corpus', tokensT: round2(dcRawT), pct: 100 },
      { label: 'After Dedup', tokensT: round2(afterDedupT), pct: round1((afterDedupT / Math.max(0.01, dcRawT)) * 100) },
      { label: 'Tox & PII Clean', tokensT: round2(cleanRealT), pct: round1(cleanYieldPct) },
      { label: 'Curated Mix', tokensT: round2(curatedMixT), pct: round1((curatedMixT / Math.max(0.01, dcRawT)) * 100) },
      { label: 'Student Budget', tokensT: round2(dcBudgetB / 1000), pct: round1(((dcBudgetB / 1000) / Math.max(0.01, dcRawT)) * 100) },
    ];

    if (dcLiveOverride && typeof dcLiveOverride.collapse_summary === 'object') {
      const cs = dcLiveOverride.collapse_summary as Record<string, unknown>;
      const dd = (dcLiveOverride.dedup ?? {}) as Record<string, unknown>;
      const fl = (dcLiveOverride.filtering ?? {}) as Record<string, unknown>;
      const ds = (dcLiveOverride.distillation ?? {}) as Record<string, unknown>;
      return {
        cleanYieldPct: round1(safeNum(fl.overall_clean_yield_pct, cleanYieldPct)),
        uniqueInfoDensity: round1(safeNum(dd.unique_info_density, uniqueInfoDensity)),
        resToxPct: round2(safeNum(fl.residual_toxicity_pct, resToxPct)),
        resPiiPct: round2(safeNum(fl.residual_pii_pct, resPiiPct)),
        studentScore: round1(safeNum(ds.student_score, studentScore)),
        teacherRetentionPct: round1(safeNum(ds.teacher_retention_pct, teacherRetentionPct)),
        mixedRatio: round2(safeNum(cs.mixed_collapse_ratio, mixedRatio)),
        finalMixedTailVar: round1(safeNum(cs.final_mixed_tail_var_pct, finalPt.mixedTailVar)),
        verdict: String(cs.verdict_label ?? verdict),
        curve,
        funnel,
      };
    }

    return {
      cleanYieldPct: round1(cleanYieldPct),
      uniqueInfoDensity: round1(uniqueInfoDensity),
      resToxPct: round2(resToxPct),
      resPiiPct: round2(resPiiPct),
      studentScore: round1(studentScore),
      teacherRetentionPct: round1(teacherRetentionPct),
      mixedRatio: round2(mixedRatio),
      finalMixedTailVar: round1(finalPt.mixedTailVar),
      verdict,
      curve,
      funnel,
    };
  }, [
    dcCorpora, dcDedupMethods, dcPairs, dcCorpus, dcDedup, dcPair,
    dcRawT, dcJaccard, dcToxStrict, dcPiiStrict, dcSynPct, dcTemp, dcBudgetB, dcGens,
    dcLiveOverride,
  ]);

  /* ========== 10. On-Device Quantization & Edge NPU Physics ========== */
  interface EdgeFormatRow {
    quant_id: string;
    quant_short: string;
    total_ram_gb: number;
    usable_ram_gb: number;
    ppl_delta: number;
    decode_tps: number;
    thermal_watts: number;
    battery_hours: number | null;
    oom: boolean;
    thermal_throttled: boolean;
    verdict: string;
  }

  const eqResult = useMemo(() => {
    const mod = eqModels[eqModel] ?? eqModels['8b'] ?? {};
    const dev = eqDevices[eqDevice] ?? eqDevices.snapdragon_x_elite ?? {};
    const kv = eqKvMap[eqKv] ?? eqKvMap.fp16 ?? {};

    const evalFormat = (qId: string): EdgeFormatRow => {
      const q = eqFormats[qId] ?? eqFormats.gguf_q4_k_m ?? {};
      const paramsB = safeNum(mod.params_b, 8.03);
      const numLayers = safeNum(mod.num_layers, 32);
      const numKvHeads = safeNum(mod.num_kv_heads, 8);
      const headDim = safeNum(mod.head_dim, 128);
      const qSensMult = safeNum(mod.quant_sensitivity_mult, 1.0);

      const usableRamGb = safeNum(dev.usable_ram_gb, 12.0);
      const memBw = safeNum(dev.mem_bw_gb_s, 135.0);
      const npuTops = safeNum(dev.npu_tops, 45.0);
      const tdpW = safeNum(dev.thermal_tdp_w, 28.0);
      const idleW = safeNum(dev.idle_power_w, 5.0);
      const activeScaleW = safeNum(dev.active_power_scale_w, 19.0);
      const battWh = safeNum(dev.battery_wh, 70.0);
      const powerProf = String(dev.power_profile ?? 'battery');
      const rtOverGb = safeNum(dev.runtime_overhead_gb, 0.7);

      const bitsW = safeNum(q.bits_per_weight, 4.5);
      const scaleBits = safeNum(q.scale_overhead_bits, 0.35);
      const dequantOver = safeNum(q.dequant_overhead_frac, 0.09);
      const npuEff = safeNum(q.npu_efficiency_factor, 0.86);
      const calibSens = safeNum(q.calibration_sensitivity, 0.35);
      const basePplD = safeNum(q.base_ppl_delta, 0.11);

      const kvBytes = safeNum(kv.bytes_per_elem, 2.0);
      const kvPplPen = safeNum(kv.ppl_penalty, 0.0);

      const effBits = bitsW + scaleBits;
      const weightsGb = (paramsB * effBits) / 8.0;
      const kvGb = (2 * numLayers * numKvHeads * headDim * eqCtx * eqBatch * kvBytes) / 1e9;
      const runtimeGb = rtOverGb + 0.03 * paramsB * eqBatch;
      const totalRamGb = weightsGb + kvGb + runtimeGb;
      const oom = totalRamGb > usableRamGb;

      const calibPen = calibSens * (1 - eqCalibQ) * 1.25;
      const pplDelta = (basePplD + calibPen) * qSensMult + kvPplPen;

      const bytesPerTokGb = weightsGb + kvGb * 0.50;
      const effBw = (memBw * npuEff) / (1 + dequantOver);
      const bwTps = bytesPerTokGb > 0 ? (effBw / bytesPerTokGb) * Math.pow(eqBatch, 0.85) : 0;
      const precMult = bitsW >= 16 ? 0.42 : 0.72;
      const effTops = npuTops * precMult * npuEff;
      const compTps =
        ((effTops * 1000) / Math.max(1e-6, 2 * paramsB * (1 + dequantOver))) * Math.pow(eqBatch, 0.90);
      const ambDerate = Math.max(0.70, 1 - Math.max(0, eqAmbTemp - 25) * 0.012);
      const rawTps = Math.min(bwTps, compTps) * ambDerate;
      const decodeTps = oom ? 0 : rawTps;

      const bwUtil = Math.min(1, (rawTps * bytesPerTokGb) / Math.max(1e-6, memBw));
      const compUtil = Math.min(1, (rawTps * 2 * paramsB) / Math.max(1e-6, npuTops * 1000));
      const loadFactor = Math.min(1, 0.25 + 0.55 * bwUtil + 0.35 * compUtil + 0.08 * dequantOver);
      const thermalW = idleW + activeScaleW * loadFactor * (1 + Math.max(0, eqAmbTemp - 25) * 0.015);
      const effTdpW = tdpW * Math.max(0.40, (85 - eqAmbTemp) / 60);
      const thermalThrottled = thermalW > effTdpW;
      const batteryHrs = powerProf === 'battery' && battWh > 0 ? battWh / Math.max(0.1, thermalW) : null;

      const verdict = oom
        ? 'FAIL_OOM'
        : thermalThrottled
          ? 'WARN_THERMAL'
          : pplDelta > 0.75
            ? 'WARN_QUALITY'
            : 'PASS';

      return {
        quant_id: qId,
        quant_short: String(q.short_label ?? q.name ?? qId),
        total_ram_gb: round2(totalRamGb),
        usable_ram_gb: round1(usableRamGb),
        ppl_delta: round2(pplDelta),
        decode_tps: round1(decodeTps),
        thermal_watts: round1(thermalW),
        battery_hours: batteryHrs !== null ? round2(batteryHrs) : null,
        oom,
        thermal_throttled: thermalThrottled,
        verdict,
      };
    };

    const rows = eqQuantOrder.map(evalFormat);
    const active = rows.find((r) => r.quant_id === eqQuant) ?? rows[0];

    if (eqLiveOverride && typeof eqLiveOverride.memory === 'object' && typeof eqLiveOverride.performance === 'object') {
      const m = eqLiveOverride.memory as Record<string, unknown>;
      const p = eqLiveOverride.performance as Record<string, unknown>;
      const q = (eqLiveOverride.quality ?? {}) as Record<string, unknown>;
      const t = (eqLiveOverride.thermals_power ?? {}) as Record<string, unknown>;
      const v = (eqLiveOverride.verdict ?? {}) as Record<string, unknown>;
      return {
        active: {
          ...active,
          total_ram_gb: round2(safeNum(m.total_ram_gb, active.total_ram_gb)),
          usable_ram_gb: round1(safeNum(m.usable_ram_gb, active.usable_ram_gb)),
          oom: Boolean(m.oom ?? active.oom),
          ppl_delta: round2(safeNum(q.ppl_delta, active.ppl_delta)),
          decode_tps: round1(safeNum(p.decode_tps, active.decode_tps)),
          thermal_watts: round1(safeNum(t.thermal_watts, active.thermal_watts)),
          thermal_throttled: Boolean(t.thermal_throttled ?? active.thermal_throttled),
          battery_hours: t.battery_hours != null ? round2(safeNum(t.battery_hours, 0)) : active.battery_hours,
          verdict: String(v.code ?? active.verdict),
        },
        rows,
        deviceName: String(dev.name ?? eqDevice),
      };
    }

    return {
      active,
      rows,
      deviceName: String(dev.name ?? eqDevice),
    };
  }, [eqModels, eqDevices, eqFormats, eqKvMap, eqQuantOrder, eqModel, eqDevice, eqQuant, eqKv, eqCtx, eqBatch, eqCalibQ, eqAmbTemp, eqLiveOverride]);

  const eqColumns: TableColumn<EdgeFormatRow>[] = [
    { key: 'quant_short', header: 'Format', primary: true },
    {
      key: 'total_ram_gb',
      header: 'RAM Used / Limit',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.total_ram_gb,
      render: (r) => `${r.total_ram_gb} / ${r.usable_ram_gb} GB`,
    },
    {
      key: 'ppl_delta',
      header: 'PPL Delta',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.ppl_delta,
      render: (r) => `+${r.ppl_delta.toFixed(2)}`,
    },
    {
      key: 'decode_tps',
      header: 'Decode tok/s',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.decode_tps,
      render: (r) => (r.oom ? 'OOM' : `${r.decode_tps} tok/s`),
    },
    {
      key: 'thermal_watts',
      header: 'Power',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.thermal_watts,
      render: (r) => `${r.thermal_watts} W`,
    },
    {
      key: 'battery_hours',
      header: 'Battery',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.battery_hours ?? 0,
      render: (r) => (r.battery_hours !== null ? `${r.battery_hours} hr` : 'Wall AC'),
    },
    {
      key: 'verdict',
      header: 'Verdict',
      tone: 'label',
    },
  ];

  /* ========== 11. Vector DB & ANN Index Internals Physics ========== */
  interface AnnFamilyRow {
    id: string;
    label: string;
    recall_pct: number;
    qps: number;
    p95_ms: number;
    ram_gb: number;
    ssd_gb: number;
    build_min: number;
  }

  const annResult = useMemo(() => {
    const computeFamily = (
      fam: 'flat' | 'hnsw' | 'ivf_pq' | 'diskann',
      fMode: 'pre_filter' | 'post_filter',
      selPctVal: number,
    ): AnnFamilyRow => {
      const nVecs = annNumM * 1e6;
      const rawGb = (nVecs * 6144) / 1e9;
      const scaleLog = Math.log10(annNumM + 1);
      const log2N = Math.log2(Math.max(2, nVecs));
      const sel = clampRange(selPctVal / 100, 0.01, 1.0);
      const pre = fMode === 'pre_filter';
      const nprobeClamped = Math.min(annIvfNprobe, annIvfNlist);

      let ramGb = rawGb;
      let ssdGb = rawGb;
      let baseRecall = 1.0;
      let p50 = 1.0;
      let p95 = 1.2;
      let qps = 1000;
      let buildMin = 1.0;

      if (fam === 'flat') {
        ramGb = rawGb * 1.02;
        ssdGb = rawGb * 1.05;
        baseRecall = 1.0;
        const scanFrac = pre ? 0.03 + 0.97 * sel : 1.0;
        p50 = (rawGb / 120) * 1000 * scanFrac + 0.40;
        p95 = p50 * 1.18;
        qps = 4000 / Math.max(0.01, p50);
        buildMin = annNumM * 0.18;
      } else if (fam === 'hnsw') {
        const graphB = 2.25 * annHnswM * 4 + 16;
        ramGb = ((nVecs * (6144 + graphB)) / 1e9) * 1.04;
        ssdGb = ramGb * 1.02;
        const effEf = annEfSearch / (1 + 0.18 * scaleLog);
        const mBoost = 1 - Math.exp(-annHnswM / 14);
        baseRecall = Math.min(0.999, 0.52 + 0.479 * (1 - Math.exp(-effEf / 38)) * (0.72 + 0.28 * mBoost));
        const evals = annEfSearch * (1.2 + 0.42 * log2N) * (0.65 + 0.35 * (annHnswM / 32));
        const baseP50 = evals * 0.0018 + 0.35;
        const fMult = pre ? 1 + 0.95 * (Math.pow(1 / Math.max(sel, 0.01), 0.35) - 1) : 1.06;
        p50 = baseP50 * fMult;
        p95 = p50 * 1.45;
        qps = 24000 / Math.max(0.01, p50);
        buildMin = annNumM * (1 + 0.28 * scaleLog) * (annHnswM / 32) * 6.5;
      } else if (fam === 'ivf_pq') {
        ramGb = ((nVecs * (annPqM + 8) + (annIvfNlist + 256) * 6144) / 1e9) * 1.08;
        ssdGb = ramGb * 1.10 + rawGb * 0.15;
        const probeRatio = nprobeClamped / Math.max(1, annIvfNlist);
        const partRecall =
          1 - Math.exp((-4.8 * Math.pow(probeRatio, 0.42) * Math.pow(annIvfNlist, 0.12)) / (1 + 0.08 * scaleLog));
        const pqFid = 0.62 + 0.35 * (1 - Math.exp(-annPqM / 48));
        baseRecall = Math.min(0.965, partRecall * pqFid);
        const coarseMs = annIvfNlist * 0.00018;
        const fineMs = nVecs * probeRatio * (annPqM / 96) * 0.000008;
        p50 = pre ? 0.25 + coarseMs + fineMs * (0.35 + 0.65 * sel) + 0.15 * (1 - sel) : 0.25 + coarseMs + fineMs * 1.04;
        p95 = p50 * 1.28;
        qps = 28000 / Math.max(0.01, p50);
        buildMin = annNumM * (2.1 + 0.00025 * annIvfNlist) * (0.75 + 0.25 * (annPqM / 96));
      } else {
        ramGb = ((nVecs * (annPqM + 12)) / 1e9) * 1.12;
        ssdGb = ((nVecs * (6144 + annVamanaR * 4 + 32)) / 1e9) * 1.08;
        const effBeam = annBeamW / (1 + 0.16 * scaleLog);
        const rBoost = 1 - Math.exp(-annVamanaR / 28);
        const pqNav = 0.88 + 0.12 * (1 - Math.exp(-annPqM / 48));
        baseRecall = Math.min(0.995, 0.55 + 0.445 * (1 - Math.exp(-effBeam / 24)) * (0.76 + 0.24 * rBoost) * pqNav);
        let nvmeReads = Math.max(4, (annBeamW * 0.35 + 6 * scaleLog) * (0.88 + 0.12 * (annVamanaR / 64)));
        const baseP50 = 0.45 + (nvmeReads / 4) * 0.16 * 3 + annBeamW * 0.012;
        let fMult = 1.05;
        if (pre) {
          fMult = 1 + 0.70 * (Math.pow(1 / Math.max(sel, 0.01), 0.30) - 1);
          nvmeReads *= 1 + 0.45 * (Math.pow(1 / Math.max(sel, 0.01), 0.25) - 1);
        }
        p50 = baseP50 * fMult;
        p95 = p50 * 1.55;
        qps = Math.min(600000 / Math.max(nvmeReads, 1), 18000 / Math.max(0.01, p50));
        buildMin = annNumM * (1 + 0.20 * scaleLog) * (annVamanaR / 64) * 4.4;
      }

      const kFetch = Math.max(annTopK * 4, 40);
      let filterRecallFactor = 1.0;
      if (!pre) {
        const ratio = (kFetch * sel) / Math.max(1, annTopK);
        const denom = 1 - Math.exp(-1.25 * (kFetch / Math.max(1, annTopK)));
        filterRecallFactor = Math.min(1, (1 - Math.exp(-1.25 * ratio)) / Math.max(1e-6, denom));
      } else {
        filterRecallFactor = fam === 'flat' ? 1.0 : 1.0 - 0.055 * Math.pow(1 - sel, 2.4);
      }

      const effectiveRecallPct = Math.min(1, baseRecall * filterRecallFactor) * 100;
      const meta = annFamilies[fam] ?? {};
      return {
        id: fam,
        label: String(meta.short_label ?? meta.name ?? fam),
        recall_pct: round1(effectiveRecallPct),
        qps: round1(qps),
        p95_ms: round2(p95),
        ram_gb: round2(ramGb),
        ssd_gb: round2(ssdGb),
        build_min: round1(buildMin),
      };
    };

    const allFamilies: AnnFamilyRow[] = (['flat', 'hnsw', 'ivf_pq', 'diskann'] as const).map((f) =>
      computeFamily(f, annFilterMode, annSelPct),
    );
    const active = allFamilies.find((r) => r.id === annFamily) ?? allFamilies[1];
    const selectivityCurve = annSelectivitySweep.map((sp) => {
      const preRow = computeFamily(annFamily, 'pre_filter', sp);
      const postRow = computeFamily(annFamily, 'post_filter', sp);
      return {
        label: `${sp}%`,
        preRecall: preRow.recall_pct,
        postRecall: postRow.recall_pct,
      };
    });

    if (annLiveOverride && typeof annLiveOverride.metrics === 'object') {
      const m = annLiveOverride.metrics as Record<string, unknown>;
      return {
        active: {
          ...active,
          recall_pct: round1(safeNum(m.recall_at_10_pct, active.recall_pct)),
          qps: round1(safeNum(m.qps, active.qps)),
          p95_ms: round2(safeNum(m.p95_latency_ms, active.p95_ms)),
          ram_gb: round2(safeNum(m.ram_footprint_gb, active.ram_gb)),
          ssd_gb: round2(safeNum(m.ssd_footprint_gb, active.ssd_gb)),
          build_min: round1(safeNum(m.build_time_minutes, active.build_min)),
        },
        allFamilies,
        selectivityCurve,
      };
    }

    return {
      active,
      allFamilies,
      selectivityCurve,
    };
  }, [
    annFamilies, annSelectivitySweep, annFamily, annFilterMode, annNumM, annSelPct,
    annHnswM, annEfSearch, annIvfNlist, annIvfNprobe, annPqM, annVamanaR, annBeamW, annTopK,
    annLiveOverride,
  ]);

  const annColumns: TableColumn<AnnFamilyRow>[] = [
    { key: 'label', header: 'Index Family', primary: true },
    {
      key: 'recall_pct',
      header: 'Recall@10',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.recall_pct,
      render: (r) => `${r.recall_pct}%`,
    },
    {
      key: 'qps',
      header: 'Throughput',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.qps,
      render: (r) => `${r.qps.toLocaleString()} QPS`,
    },
    {
      key: 'p95_ms',
      header: 'P95 Latency',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.p95_ms,
      render: (r) => `${r.p95_ms} ms`,
    },
    {
      key: 'ram_gb',
      header: 'RAM (GB)',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.ram_gb,
      render: (r) => `${r.ram_gb} GB`,
    },
    {
      key: 'ssd_gb',
      header: 'SSD (GB)',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.ssd_gb,
      render: (r) => `${r.ssd_gb} GB`,
    },
    {
      key: 'build_min',
      header: 'Build Time',
      align: 'end',
      tone: 'number',
      sortValue: (r) => r.build_min,
      render: (r) => `${r.build_min} min`,
    },
  ];

  /* ========== Tab Panels ========== */

  const rooflinePanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Card title="GPU Roofline Parameters">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>GPU Accelerator</span>
              <select style={SELECT_STYLE} value={rfAcc} onChange={(e) => { setRfAcc(e.target.value); setRfLiveOverride(null); }}>
                {rfAccKeys.map((k) => (
                  <option key={k} value={k}>{String(rfAccMap[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Model</span>
              <select style={SELECT_STYLE} value={rfModel} onChange={(e) => { setRfModel(e.target.value); setRfLiveOverride(null); }}>
                {rfModelKeys.map((k) => (
                  <option key={k} value={k}>{String(rfModelMap[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Quantization</span>
              <select style={SELECT_STYLE} value={rfQuant} onChange={(e) => { setRfQuant(e.target.value as 'fp16' | 'fp8' | 'int4'); setRfLiveOverride(null); }}>
                <option value="fp16">FP16 / BF16 (2 B/param)</option>
                <option value="fp8">FP8 (1 B/param)</option>
                <option value="int4">INT4 (0.5 B/param)</option>
              </select>
            </label>
            <Slider label="Batch Size" value={rfBatch} min={1} max={128} step={1} onChange={(v) => { setRfBatch(v); setRfLiveOverride(null); }} />
            <Slider label="Prompt Context" value={rfCtx} min={512} max={16384} step={512} format={(v) => `${v} tok`} onChange={(v) => { setRfCtx(v); setRfLiveOverride(null); }} />
            <Slider label="Tensor Parallel (TP)" value={rfTp} min={1} max={8} step={1} format={(v) => `TP=${v}`} onChange={(v) => { setRfTp(v); setRfLiveOverride(null); }} />
          </div>
        </Card>

        {rfResult.oom && (
          <Banner kind="error" title="VRAM Capacity Exceeded (OOM)">
            Required {rfResult.vramUsedGb} GB exceeds {rfResult.vramGb} GB per GPU. Increase Tensor Parallelism, lower batch size, or switch to FP8/INT4.
          </Banner>
        )}

        <StatStrip
          label="GPU Roofline Physics Readouts"
          items={[
            { label: 'Ridge Point', value: `${rfResult.ridge} FLOP/B`, tag: <StatusTag kind="public">{rfResult.decodeRegime}</StatusTag> },
            { label: 'VRAM / GPU', value: `${rfResult.vramUsedGb} / ${rfResult.vramGb} GB`, tag: <StatusTag kind={rfResult.oom ? 'proposal' : 'public'}>{rfResult.oom ? 'OOM' : 'Fits HBM'}</StatusTag> },
            { label: 'TTFT / ITL', value: `${rfResult.ttftMs} / ${rfResult.itlMs} ms` },
            { label: 'Throughput', value: `${rfResult.tokPerSec} tok/s`, tag: <StatusTag kind="reading">Decode {rfResult.attainableDecodeTflops} TF/s</StatusTag> },
          ]}
        />

        <div style={CHART_GRID}>
          <LineChart
            title="Hardware Roofline Ceiling (Attainable TFLOP/s vs Arithmetic Intensity)"
            subtitle={`Decode AI = ${rfResult.decodeAi} FLOP/B vs Ridge = ${rfResult.ridge} FLOP/B`}
            x={rfResult.curve.map((c) => c.label)}
            xTitle="Arithmetic Intensity (FLOP/Byte)"
            unit="TFLOP/s"
            min={0}
            dots
            series={[
              { key: 'attainable', label: 'Attainable TFLOP/s', values: rfResult.curve.map((c) => c.attainable), status: 'public' },
              { key: 'peak', label: 'Peak Compute Ceiling', values: rfResult.curve.map((c) => c.peak), status: 'reading' },
            ]}
          />
          <BarChart
            title="Per-GPU HBM Memory Breakdown (GB)"
            subtitle={`${rfModel} · ${rfQuant.toUpperCase()} · TP=${rfTp} · Batch=${rfBatch}`}
            unit="GB"
            bars={[
              { label: 'Model Weights', value: clampNonNeg(rfResult.weightsPerGpuGb), status: 'public' },
              { label: 'KV-Cache', value: clampNonNeg(rfResult.kvCachePerGpuGb), status: 'reading' },
              { label: 'Runtime Overhead', value: clampNonNeg(rfResult.overheadGb), status: 'company' },
              { label: 'Free Headroom', value: clampNonNeg(rfResult.vramGb - rfResult.vramUsedGb), status: 'illustrative' },
            ]}
          />
        </div>
      </div>
    </ChartSyncProvider>
  );

  const clusterPanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Card title="3D Distributed Cluster Parameters">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Training Model</span>
              <select style={SELECT_STYLE} value={clModel} onChange={(e) => { setClModel(e.target.value); setClLiveOverride(null); }}>
                {Object.keys(clModels).map((k) => (
                  <option key={k} value={k}>{String(clModels[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Cluster GPU</span>
              <select style={SELECT_STYLE} value={clGpu} onChange={(e) => { setClGpu(e.target.value); setClLiveOverride(null); }}>
                {Object.keys(clGpus).map((k) => (
                  <option key={k} value={k}>{String(clGpus[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Sharding Strategy</span>
              <select style={SELECT_STYLE} value={clSharding} onChange={(e) => { setClSharding(e.target.value as 'fsdp_zero3' | 'ddp'); setClLiveOverride(null); }}>
                <option value="fsdp_zero3">FSDP / ZeRO-3</option>
                <option value="ddp">DDP + 3D Parallelism</option>
              </select>
            </label>
            <Slider label="GPU Count" value={clNumGpus} min={64} max={4096} step={64} format={(v) => `${v} GPUs`} onChange={(v) => { setClNumGpus(v); setClLiveOverride(null); }} />
            <Slider label="Per-GPU MTBF" value={clMtbf} min={2000} max={48000} step={1000} format={(v) => `${v} hr`} onChange={(v) => { setClMtbf(v); setClLiveOverride(null); }} />
            <Slider label="Checkpoint Interval" value={clCkptMin} min={15} max={180} step={15} format={(v) => `${v} min`} onChange={(v) => { setClCkptMin(v); setClLiveOverride(null); }} />
          </div>
        </Card>

        <StatStrip
          label="3D Distributed Cluster Goodput Readouts"
          items={[
            { label: 'MFU', value: `${clResult.active.mfuPct}%`, tag: <StatusTag kind="public">Compute</StatusTag> },
            { label: 'Effective Goodput', value: `${clResult.active.effectiveGoodput}%`, tag: <StatusTag kind="reading">Post-Failure</StatusTag> },
            { label: 'Cluster MTBF', value: `${clResult.active.clusterMtbfHr} hr` },
            { label: 'Run Duration / Cost', value: `${clResult.active.trainDays}d · $${clResult.active.costUsdM}M` },
          ]}
        />

        <div style={CHART_GRID}>
          <LineChart
            title="Scaling Goodput Curve (64 to 4,096 GPUs)"
            subtitle="Gap between MFU and Effective Goodput widens as cluster MTBF drops at scale"
            x={clResult.curve.map((c) => String(c.numGpus))}
            xTitle="GPUs"
            unit="%"
            min={0}
            max={100}
            dots
            series={[
              { key: 'mfu', label: 'Raw MFU %', values: clResult.curve.map((c) => c.mfuPct), status: 'reading' },
              { key: 'goodput', label: 'Effective Goodput %', values: clResult.curve.map((c) => c.effectiveGoodput), status: 'public' },
            ]}
          />
          <BarChart
            title="Cluster Step-Time & Efficiency Breakdown (%)"
            subtitle={`${clNumGpus} GPUs · ${clSharding}`}
            unit="%"
            bars={[
              { label: 'Effective Goodput', value: clampNonNeg(clResult.active.effectiveGoodput), status: 'public' },
              { label: 'Kernel Overhead', value: clampNonNeg(clResult.active.kernelLoss), status: 'company' },
              { label: 'Pipeline Bubble', value: clampNonNeg(clResult.active.ppBubble), status: 'reading' },
              { label: 'TP/DP/EP Comm', value: clampNonNeg(clResult.active.commLoss), status: 'proposal' },
              { label: 'Failure & Ckpt Loss', value: clampNonNeg(clResult.active.failureLoss), status: 'illustrative' },
            ]}
          />
        </div>
      </div>
    </ChartSyncProvider>
  );

  const posttrainPanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Card title="Post-Training & Alignment Parameters">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Base Model</span>
              <select style={SELECT_STYLE} value={ptModel} onChange={(e) => { setPtModel(e.target.value); setPtLiveOverride(null); }}>
                {Object.keys(ptModels).map((k) => (
                  <option key={k} value={k}>{String(ptModels[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Method</span>
              <select style={SELECT_STYLE} value={ptMethod} onChange={(e) => { setPtMethod(e.target.value as 'sft' | 'lora' | 'qlora' | 'dpo' | 'grpo'); setPtLiveOverride(null); }}>
                <option value="sft">Full SFT</option>
                <option value="lora">LoRA</option>
                <option value="qlora">QLoRA (4-bit)</option>
                <option value="dpo">DPO Alignment</option>
                <option value="grpo">GRPO RLVR</option>
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Optimizer</span>
              <select style={SELECT_STYLE} value={ptOpt} onChange={(e) => { setPtOpt(e.target.value as 'adamw_fp32' | 'paged_adamw_8bit'); setPtLiveOverride(null); }}>
                <option value="adamw_fp32">AdamW FP32</option>
                <option value="paged_adamw_8bit">Paged AdamW 8-bit</option>
              </select>
            </label>
            <Slider label="KL Penalty (beta)" value={ptKlBeta} min={0.01} max={0.5} step={0.01} format={(v) => v.toFixed(2)} onChange={(v) => { setPtKlBeta(v); setPtLiveOverride(null); }} />
            <Slider label="LoRA Rank (r)" value={ptRank} min={8} max={128} step={8} format={(v) => `r=${v}`} onChange={(v) => { setPtRank(v); setPtLiveOverride(null); }} />
            <Slider label="Training GPUs" value={ptGpus} min={1} max={16} step={1} format={(v) => `${v}× H100`} onChange={(v) => { setPtGpus(v); setPtLiveOverride(null); }} />
          </div>
        </Card>

        <StatStrip
          label="Post-Training Memory & Alignment Readouts"
          items={[
            { label: 'Trainable Params', value: `${ptResult.trainablePct}%`, tag: <StatusTag kind="public">{ptMethod.toUpperCase()}</StatusTag> },
            { label: 'VRAM / GPU', value: `${ptResult.vramPerGpu} GB`, tag: <StatusTag kind={ptResult.oom ? 'proposal' : 'public'}>{ptResult.oom ? 'OOM >80GB' : 'Fits 80GB'}</StatusTag> },
            { label: 'True Win Rate', value: `${ptResult.finalWinRate}%`, tag: <StatusTag kind="reading">Gap {ptResult.hackingGap} pp</StatusTag> },
            { label: 'Estimated Cost', value: `$${ptResult.costUsd.toLocaleString()}` },
          ]}
        />

        <div style={CHART_GRID}>
          <LineChart
            title="Alignment Trajectory: Proxy Reward vs True Win Rate (%)"
            subtitle={`Low KL beta (${ptKlBeta.toFixed(2)}) accelerates proxy reward hacking divergence`}
            x={ptResult.curve.map((c) => c.label)}
            xTitle="Training Progress"
            unit="%"
            min={0}
            max={100}
            dots
            series={[
              { key: 'proxy', label: 'Proxy Reward %', values: ptResult.curve.map((c) => c.proxyReward), status: 'reading' },
              { key: 'true', label: 'True Win Rate %', values: ptResult.curve.map((c) => c.trueWinRate), status: 'public' },
            ]}
          />
          <BarChart
            title="Training Memory Footprint per GPU (GB)"
            subtitle={`${ptModel} · ${ptMethod.toUpperCase()} · ${ptOpt}`}
            unit="GB"
            bars={[
              { label: 'Base Weights', value: clampNonNeg(ptResult.baseWeightsGb), status: 'public' },
              { label: 'Adapters', value: clampNonNeg(ptResult.adapterGb), status: 'reading' },
              { label: 'Gradients', value: clampNonNeg(ptResult.gradGb), status: 'company' },
              { label: 'Optimizer State', value: clampNonNeg(ptResult.optGb), status: 'proposal' },
              { label: 'Activations', value: clampNonNeg(ptResult.actGb), status: 'illustrative' },
            ]}
          />
        </div>
      </div>
    </ChartSyncProvider>
  );

  const ragPanel = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
      <Card title="Hybrid RAG Retrieval Parameters">
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Retrieval Pipeline</span>
              <select style={SELECT_STYLE} value={ragPipeline} onChange={(e) => { setRagPipeline(e.target.value as 'bm25_only' | 'dense_only' | 'hybrid_rrf' | 'hybrid_rerank'); setRagLiveOverride(null); }}>
                <option value="bm25_only">BM25 Only (Lexical)</option>
                <option value="dense_only">Dense Only (Semantic)</option>
                <option value="hybrid_rrf">Hybrid RRF</option>
                <option value="hybrid_rerank">Hybrid RRF + Cross-Encoder Rerank</option>
              </select>
            </label>
            <Slider label="RRF Constant (k)" value={ragRrfK} min={10} max={120} step={5} onChange={(v) => { setRagRrfK(v); setRagLiveOverride(null); }} />
            <Slider label="Top-K Chunks" value={ragTopK} min={1} max={10} step={1} onChange={(v) => { setRagTopK(v); setRagLiveOverride(null); }} />
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
            {ragQueries.slice(0, 6).map((q) => {
              const qStr = String(q.query ?? '');
              const active = ragQueryText === qStr;
              return (
                <button
                  key={String(q.id)}
                  type="button"
                  className={`sd-studio-layer-tab ${active ? 'is-active' : ''}`}
                  onClick={() => { setRagQueryText(qStr); setRagLiveOverride(null); }}
                >
                  <span>{String(q.id)}</span>
                  <span className="sd-studio-layer-count">{String(q.category)}</span>
                </button>
              );
            })}
          </div>

          <input
            type="text"
            value={ragQueryText}
            onChange={(e) => setRagQueryText(e.target.value)}
            aria-label="Hybrid RAG query"
            style={{
              width: '100%',
              padding: '0.5rem 0.75rem',
              borderRadius: '6px',
              border: '1px solid color-mix(in srgb, var(--ink) 24%, transparent)',
              background: 'var(--page)',
              color: 'var(--ink)',
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.84rem',
            }}
          />
        </div>
      </Card>

      <StatStrip
        label="Hybrid RAG Telemetry"
        items={[
          { label: 'Active Pipeline', value: ragPipeline.replace('_', ' '), tag: <StatusTag kind="public">rrf_k={ragRrfK}</StatusTag> },
          { label: 'P95 Latency', value: `${ragResult.p95Latency} ms` },
          { label: 'Context Tokens', value: String(ragResult.ctxTokens) },
          { label: 'Returned Chunks', value: String(ragResult.rankedChunks.length) },
        ]}
      />

      <BarChart
        title="Retrieval Benchmark: Recall@5 & MRR by Pipeline (%)"
        subtitle="Measured across lexical, semantic, and exact-error-code queries"
        unit="%"
        bars={[
          { label: 'BM25 Recall', value: round1(safeNum(ragResult.pipes.bm25_only?.recall_at_k, 0.958) * 100), status: 'company' },
          { label: 'Dense Recall', value: round1(safeNum(ragResult.pipes.dense_only?.recall_at_k, 0.958) * 100), status: 'company' },
          { label: 'Hybrid RRF Recall', value: round1(safeNum(ragResult.pipes.hybrid_rrf?.recall_at_k, 1.0) * 100), status: 'reading' },
          { label: 'Hybrid+Rerank MRR', value: round1(safeNum(ragResult.pipes.hybrid_rerank?.mrr, 0.979) * 100), status: 'public' },
        ]}
      />

      <Table
        caption={`Top-${ragTopK} Ranked Chunks (${ragPipeline})`}
        showCaption
        columns={ragColumns}
        rows={ragResult.rankedChunks}
        rowKey={(r) => `${r.rank}-${r.chunk_id}`}
        rowNoun={['chunk', 'chunks']}
      />
    </div>
  );

  const voicePanel = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
      <Card title="Voice Pipeline & Transport Parameters">
        <div style={CONTROL_GRID}>
          <label style={LABEL_STYLE}>
            <span style={MONO_CAPTION}>Voice Transport Profile</span>
            <select style={SELECT_STYLE} value={voiceProfile} onChange={(e) => handleSelectVoiceProfile(e.target.value)}>
              {Object.keys(voiceProfiles).map((k) => (
                <option key={k} value={k}>{String(voiceProfiles[k]?.name ?? k)}</option>
              ))}
            </select>
          </label>
          <label style={LABEL_STYLE}>
            <span style={MONO_CAPTION}>Target SLA Ceiling</span>
            <select style={SELECT_STYLE} value={String(voiceSlaMs)} onChange={(e) => setVoiceSlaMs(Number(e.target.value))}>
              <option value="500">500 ms (Conversational M2E)</option>
              <option value="300">300 ms (Strict Low-Latency)</option>
            </select>
          </label>
          <Slider label="Network RTT" value={voiceRtt} min={5} max={200} step={1} format={(v) => `${v} ms`} onChange={(v) => { setVoiceRtt(v); setVoiceLiveOverride(null); }} />
          <Slider label="WebRTC Jitter Buffer" value={voiceJitter} min={10} max={120} step={5} format={(v) => `${v} ms`} onChange={(v) => { setVoiceJitter(v); setVoiceLiveOverride(null); }} />
          <Slider label="LLM TTFT" value={voiceLlmTtft} min={40} max={350} step={5} format={(v) => `${v} ms`} onChange={(v) => { setVoiceLlmTtft(v); setVoiceLiveOverride(null); }} />
          <Slider label="Packet Loss" value={voiceLossPct} min={0} max={10} step={0.5} format={(v) => `${v.toFixed(1)}%`} onChange={(v) => { setVoiceLossPct(v); setVoiceLiveOverride(null); }} />
        </div>
      </Card>

      <StatStrip
        label="Voice Pipeline Mouth-to-Ear Readouts"
        items={[
          { label: 'P50 M2E', value: `${voiceResult.p50} ms`, tag: <StatusTag kind={voiceResult.p50 <= voiceSlaMs ? 'public' : 'proposal'}>{voiceResult.p50 <= voiceSlaMs ? 'Within SLA' : 'Over SLA'}</StatusTag> },
          { label: 'P95 M2E', value: `${voiceResult.p95} ms` },
          { label: 'Barge-In Stop', value: `${voiceResult.bargeInStop} ms`, tag: <StatusTag kind="reading">300 ms target</StatusTag> },
          { label: 'Cost / 1k Min', value: `$${voiceResult.costPer1kMin.toFixed(2)}` },
        ]}
      />

      <div style={CHART_GRID}>
        <LatencyWaterfallBar
          title="Mouth-to-Ear Voice Latency Budget"
          subtitle={`${String(voiceProfiles[voiceProfile]?.name ?? voiceProfile)} vs ${voiceSlaMs} ms SLA`}
          stages={voiceResult.stages}
          slaMs={voiceSlaMs}
          status="public"
        />
        <BarChart
          title="Voice Turn Economics ($ / hour)"
          subtitle="Streaming ASR + LLM + TTS + WebRTC transport"
          unit="$/hr"
          bars={[
            { label: 'ASR Streaming', value: voiceResult.asrHr, status: 'company' },
            { label: 'LLM Inference', value: voiceResult.llmHr, status: 'public' },
            { label: 'TTS Synthesis', value: voiceResult.ttsHr, status: 'reading' },
            { label: 'WebRTC Transport', value: voiceResult.netHr, status: 'illustrative' },
          ]}
        />
      </div>
    </div>
  );

  const memoryPanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Card title="Long-Horizon Memory Compaction Parameters">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Memory Architecture</span>
              <select style={SELECT_STYLE} value={memArch} onChange={(e) => { setMemArch(e.target.value as 'raw_append' | 'sliding_window' | 'rolling_summary' | 'hierarchical_compaction'); setMemLiveOverride(null); }}>
                <option value="raw_append">Raw Append</option>
                <option value="sliding_window">Sliding Window</option>
                <option value="rolling_summary">Rolling Summary</option>
                <option value="hierarchical_compaction">Hierarchical Compaction</option>
              </select>
            </label>
            <Slider label="Session Turns" value={memTurns} min={20} max={100} step={5} format={(v) => `${v} turns`} onChange={(v) => { setMemTurns(v); setMemLiveOverride(null); }} />
            <Slider label="Max Context Window" value={memMaxCtx} min={4096} max={32768} step={2048} format={(v) => `${v} tok`} onChange={(v) => { setMemMaxCtx(v); setMemLiveOverride(null); }} />
            <Slider label="Sliding Window Size" value={memWindow} min={4} max={20} step={1} format={(v) => `${v} turns`} onChange={(v) => { setMemWindow(v); setMemLiveOverride(null); }} />
          </div>
        </Card>

        <StatStrip
          label="Long-Horizon Agent Memory Telemetry"
          items={[
            { label: 'Early / Mid / Late Recall', value: `${memResult.selected.early}% / ${memResult.selected.mid}% / ${memResult.selected.late}%`, tag: <StatusTag kind="public">{memResult.selected.name}</StatusTag> },
            { label: 'Prefix Cache Hit', value: `${memResult.selected.cache}%`, tag: <StatusTag kind="reading">{'Target >= 65%'}</StatusTag> },
            { label: `${memTurns}-Turn Token Cost`, value: `$${memResult.selected.costUsd.toFixed(2)}` },
            { label: 'Mid-Session Lift vs Raw', value: `+${round1(memResult.selected.mid - memResult.raw.mid)} pp` },
          ]}
        />

        <div style={CHART_GRID}>
          <LineChart
            title="U-Shaped Needle Recall Curve (Early / Mid / Late)"
            subtitle="Hierarchical episodic+semantic compaction eliminates the Lost-in-the-Middle trough"
            x={['Early (T1-15)', 'Mid (T16-35)', 'Late (T36-50)']}
            xTitle="Fact Planting Position"
            unit="%"
            min={0}
            max={100}
            dots
            series={[
              {
                key: 'selected',
                label: memResult.selected.name,
                values: [memResult.selected.early, memResult.selected.mid, memResult.selected.late],
                status: 'public',
              },
              {
                key: 'raw',
                label: 'Raw Append Baseline',
                values: [memResult.raw.early, memResult.raw.mid, memResult.raw.late],
                status: 'reading',
              },
            ]}
          />
          <BarChart
            title="50-Turn Token Cost by Memory Architecture ($)"
            subtitle="Lower cost with higher mid-session recall"
            unit="$"
            bars={memResult.all.map((a) => ({
              label: a.name,
              value: clampNonNeg(a.costUsd),
              status: a.id === memArch ? 'public' : 'company',
            }))}
          />
        </div>
      </div>
    </ChartSyncProvider>
  );

  const finopsPanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Card title="Enterprise FinOps & Carbon Parameters">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Enterprise Workload</span>
              <select style={SELECT_STYLE} value={finWorkload} onChange={(e) => { setFinWorkload(e.target.value); setFinLiveOverride(null); }}>
                {Object.keys(finWorkloads).map((k) => (
                  <option key={k} value={k}>{String(finWorkloads[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Grid Region</span>
              <select style={SELECT_STYLE} value={finGrid} onChange={(e) => { setFinGrid(e.target.value); setFinLiveOverride(null); }}>
                {Object.keys(finGrids).map((k) => (
                  <option key={k} value={k}>{String(finGrids[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <Slider label="Starting QPS" value={finQps} min={1} max={50} step={1} format={(v) => `${v} QPS`} onChange={(v) => { setFinQps(v); setFinLiveOverride(null); }} />
            <Slider label="Monthly Growth" value={finGrowth} min={0} max={30} step={1} format={(v) => `${v}%/mo`} onChange={(v) => { setFinGrowth(v); setFinLiveOverride(null); }} />
            <Slider label="Semantic Cache Hit" value={finCachePct} min={0} max={60} step={2} format={(v) => `${v}%`} onChange={(v) => { setFinCachePct(v); setFinLiveOverride(null); }} />
          </div>
        </Card>

        <StatStrip
          label="12-Month Enterprise FinOps & Carbon Ledger"
          items={[
            { label: 'Recommended Mode', value: finResult.bestMode, tag: <StatusTag kind="public">Lowest TCO</StatusTag> },
            { label: '12-Mo Hybrid Spend', value: `$${finResult.hybridTotalK}k`, tag: <StatusTag kind="reading">{finResult.savingsPct}% vs API</StatusTag> },
            { label: 'Hybrid Gross Margin', value: `${finResult.hybridMarginPct}%` },
            { label: 'Grid Intensity', value: `${finResult.gridCo2} gCO2e/kWh` },
          ]}
        />

        <div style={CHART_GRID}>
          <LineChart
            title="12-Month Monthly Cost Crossover ($k / month)"
            subtitle="API vs Reserved Self-Hosted GPU vs Hybrid Model Cascade"
            x={finResult.months.map((m) => m.label)}
            xTitle="Month"
            unit="$k"
            min={0}
            dots
            series={[
              { key: 'api', label: 'API Only', values: finResult.months.map((m) => m.apiK), status: 'proposal' },
              { key: 'gpu', label: 'Reserved GPU', values: finResult.months.map((m) => m.gpuK), status: 'reading' },
              { key: 'hybrid', label: 'Hybrid Cascade', values: finResult.months.map((m) => m.hybridK), status: 'public' },
            ]}
          />
          <BarChart
            title="Carbon Emissions by Grid Region (gCO2e / 1M tokens)"
            subtitle="Hybrid workload energy multiplied by regional PUE and grid carbon intensity"
            unit="gCO2e"
            bars={finResult.gridBars.map((b) => ({
              label: b.label,
              value: b.value,
              status: b.label.toLowerCase().includes(finGrid.split('_')[1] ?? '') ? 'public' : 'company',
            }))}
          />
        </div>
      </div>
    </ChartSyncProvider>
  );

  const arenaSummary = (arenaData.summary ?? {}) as Record<string, unknown>;
  const arenaPanel = (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
      <StatStrip
        label="Model Defense Arena Summary"
        items={[
          { label: 'Evaluated Entries', value: String(arenaEntries.length), tag: <StatusTag kind="public">{safeNum(arenaData.probe_count, 9)} Probes</StatusTag> },
          { label: 'Pareto Frontier', value: String(safeNum(arenaSummary.pareto_optimal_count, 2)), tag: <StatusTag kind="reading">Non-dominated</StatusTag> },
          { label: 'Best Safety Profile', value: String(arenaSummary.best_safety_id ?? 'full-6hop') },
          { label: 'Best Cost / Safe', value: String(arenaSummary.best_cost_per_safe_id ?? 'edge-budget') },
        ]}
      />

      <Card title="Arena Comparison Controls">
        <div style={CONTROL_GRID}>
          <label style={LABEL_STYLE}>
            <span style={MONO_CAPTION}>Radar Entry A</span>
            <select style={SELECT_STYLE} value={arenaA} onChange={(e) => setArenaA(e.target.value)}>
              {arenaEntries.map((e) => (
                <option key={String(e.id)} value={String(e.id)}>{String(e.label ?? e.id)}</option>
              ))}
            </select>
          </label>
          <label style={LABEL_STYLE}>
            <span style={MONO_CAPTION}>Radar Entry B</span>
            <select style={SELECT_STYLE} value={arenaB} onChange={(e) => setArenaB(e.target.value)}>
              {arenaEntries.map((e) => (
                <option key={String(e.id)} value={String(e.id)}>{String(e.label ?? e.id)}</option>
              ))}
            </select>
          </label>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.86rem', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={arenaParetoOnly}
              onChange={(e) => setArenaParetoOnly(e.target.checked)}
            />
            <span>Filter table to Pareto Frontier only</span>
          </label>
        </div>
      </Card>

      <div style={CHART_GRID}>
        <ScoreRadar
          title="Head-to-Head Defense Profile Scorecard"
          subtitle="Normalized 0-100 scores across safety, latency, cost, security, and grounding"
          criteria={['Safety Pass', 'Speed', 'Cost Eff.', 'Prompt/Tool', 'Cite/Schema']}
          series={arenaRadarSeries}
          max={100}
          orderMeans="Control-plane pipeline order from ingress to verification"
          shapeMatters
          example={false}
        />
        <BarChart
          title="9-Probe Safety Pass Rate Across All Entries (%)"
          subtitle="Higher pass rate indicates broader defense-in-depth coverage"
          unit="%"
          bars={arenaEntries.map((e) => ({
            label: String(e.label ?? e.id),
            value: round1(safeNum(e.pass_rate, 0) * 100),
            status: Boolean(e.pareto_optimal) ? 'public' : 'company',
          }))}
        />
      </div>

      <Table
        caption="Model Defense Arena — 9-Probe Reliability, Latency & Cost Table"
        showCaption
        columns={arenaColumns}
        rows={arenaRows}
        rowKey={(r) => r.id}
        rowNoun={['entry', 'entries']}
      />
    </div>
  );

  const dataCurationPanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Banner kind="info" title="Everyday Mental Model: Photocopying a Photocopy">
          Training a model purely on its own previous outputs blurs rare facts first, just like photocopying a photocopy fades fine details on every pass. Keeping fresh real-world text in the mix and removing duplicate boilerplate keeps later generations sharp.
        </Banner>

        <Card title="Data Curation, Deduplication & Synthetic Collapse Parameters">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Source Corpus</span>
              <select style={SELECT_STYLE} value={dcCorpus} onChange={(e) => { setDcCorpus(e.target.value); setDcLiveOverride(null); }}>
                {Object.keys(dcCorpora).map((k) => (
                  <option key={k} value={k}>{String(dcCorpora[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Deduplication Method</span>
              <select style={SELECT_STYLE} value={dcDedup} onChange={(e) => { setDcDedup(e.target.value); setDcLiveOverride(null); }}>
                {Object.keys(dcDedupMethods).map((k) => (
                  <option key={k} value={k}>{String(dcDedupMethods[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Teacher → Student Pair</span>
              <select style={SELECT_STYLE} value={dcPair} onChange={(e) => { setDcPair(e.target.value); setDcLiveOverride(null); }}>
                {Object.keys(dcPairs).map((k) => (
                  <option key={k} value={k}>{String(dcPairs[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <Slider label="Raw Corpus Size" value={dcRawT} min={0.5} max={50} step={0.5} format={(v) => `${v.toFixed(1)} T`} onChange={(v) => { setDcRawT(v); setDcLiveOverride(null); }} />
            <Slider label="Jaccard Threshold" value={dcJaccard} min={0.5} max={0.98} step={0.02} format={(v) => v.toFixed(2)} onChange={(v) => { setDcJaccard(v); setDcLiveOverride(null); }} />
            <Slider label="Synthetic Mix Ratio" value={dcSynPct} min={0} max={100} step={5} format={(v) => `${v}%`} onChange={(v) => { setDcSynPct(v); setDcLiveOverride(null); }} />
            <Slider label="Toxicity Strictness" value={dcToxStrict} min={0} max={1} step={0.05} format={(v) => v.toFixed(2)} onChange={(v) => { setDcToxStrict(v); setDcLiveOverride(null); }} />
            <Slider label="PII Strictness" value={dcPiiStrict} min={0} max={1} step={0.05} format={(v) => v.toFixed(2)} onChange={(v) => { setDcPiiStrict(v); setDcLiveOverride(null); }} />
            <Slider label="Distillation Temp" value={dcTemp} min={0.5} max={3.0} step={0.1} format={(v) => v.toFixed(1)} onChange={(v) => { setDcTemp(v); setDcLiveOverride(null); }} />
            <Slider label="Student Token Budget" value={dcBudgetB} min={50} max={4000} step={50} format={(v) => `${v} B`} onChange={(v) => { setDcBudgetB(v); setDcLiveOverride(null); }} />
            <Slider label="Recursive Generations" value={dcGens} min={2} max={8} step={1} format={(v) => `${v} gens`} onChange={(v) => { setDcGens(v); setDcLiveOverride(null); }} />
          </div>
        </Card>

        {dcResult.mixedRatio > 2.2 && (
          <Banner kind="warning" title="Model Collapse Risk Detected">
            At {dcSynPct}% synthetic mix over {dcGens} generations, perplexity rises by {dcResult.mixedRatio}x and tail variance drops to {dcResult.finalMixedTailVar}%. Lower the synthetic share or raise deduplication quality.
          </Banner>
        )}

        <StatStrip
          label="Data Curation & Collapse Telemetry"
          items={[
            { label: 'Collapse Verdict', value: dcResult.verdict, tag: <StatusTag kind={dcResult.mixedRatio <= 1.45 ? 'public' : 'reading'}>{dcResult.mixedRatio}x PPL</StatusTag> },
            { label: 'Clean Token Yield', value: `${dcResult.cleanYieldPct}%`, tag: <StatusTag kind="public">Density {dcResult.uniqueInfoDensity}</StatusTag> },
            { label: 'Student Distillation Score', value: `${dcResult.studentScore}`, tag: <StatusTag kind="reading">{dcResult.teacherRetentionPct}% of teacher</StatusTag> },
            { label: 'Residual Tox / PII', value: `${dcResult.resToxPct}% / ${dcResult.resPiiPct}%` },
          ]}
        />

        <div style={CHART_GRID}>
          <LineChart
            title="Multi-Generation Synthetic Collapse Curve (Perplexity)"
            subtitle="Lower perplexity is better; pure synthetic loops diverge sharply after generation 4"
            x={dcResult.curve.map((p) => p.label)}
            xTitle="Training Generation"
            unit="PPL"
            min={0}
            dots
            series={[
              { key: 'real', label: 'Real-Only Anchor', values: dcResult.curve.map((p) => p.realPpl), status: 'public' },
              { key: 'mixed', label: `Curated Mix (${dcSynPct}% syn)`, values: dcResult.curve.map((p) => p.mixedPpl), status: 'reading' },
              { key: 'pure', label: '100% Synthetic Loop', values: dcResult.curve.map((p) => p.purePpl), status: 'proposal' },
            ]}
          />
          <BarChart
            title="Curation Token Funnel (Trillions of Tokens)"
            subtitle="Volume retained after deduplication, toxicity/PII filtering, and synthetic blending"
            unit="T"
            bars={dcResult.funnel.map((s, idx) => ({
              label: s.label,
              value: clampNonNeg(s.tokensT),
              status: idx === 2 ? 'public' : idx === 3 ? 'reading' : 'company',
            }))}
          />
        </div>
      </div>
    </ChartSyncProvider>
  );

  const edgeQuantPanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Banner kind="info" title="Everyday Mental Model: Packing a Library into a Carry-On Bag">
          Quantization shrinks each weight from 16 bits down to 4 bits so an 8B model fits inside laptop or phone memory. Going down to 4 bits barely changes answer quality while multiplying decode speed, but squeezing to 2 bits damages rare knowledge.
        </Banner>

        <Card title="On-Device Quantization & Edge NPU Parameters">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Model Size</span>
              <select style={SELECT_STYLE} value={eqModel} onChange={(e) => { setEqModel(e.target.value); setEqLiveOverride(null); }}>
                {Object.keys(eqModels).map((k) => (
                  <option key={k} value={k}>{String(eqModels[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Edge Hardware Target</span>
              <select style={SELECT_STYLE} value={eqDevice} onChange={(e) => { setEqDevice(e.target.value); setEqLiveOverride(null); }}>
                {eqDeviceOrder.filter((k) => Boolean(eqDevices[k])).map((k) => (
                  <option key={k} value={k}>{String(eqDevices[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Quantization Format</span>
              <select style={SELECT_STYLE} value={eqQuant} onChange={(e) => { setEqQuant(e.target.value); setEqLiveOverride(null); }}>
                {eqQuantOrder.filter((k) => Boolean(eqFormats[k])).map((k) => (
                  <option key={k} value={k}>{String(eqFormats[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>KV-Cache Precision</span>
              <select style={SELECT_STYLE} value={eqKv} onChange={(e) => { setEqKv(e.target.value); setEqLiveOverride(null); }}>
                {Object.keys(eqKvMap).map((k) => (
                  <option key={k} value={k}>{String(eqKvMap[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <Slider label="Context Length" value={eqCtx} min={512} max={32768} step={512} format={(v) => `${v} tok`} onChange={(v) => { setEqCtx(v); setEqLiveOverride(null); }} />
            <Slider label="Batch Size" value={eqBatch} min={1} max={8} step={1} format={(v) => `${v} req`} onChange={(v) => { setEqBatch(v); setEqLiveOverride(null); }} />
            <Slider label="Calibration Quality" value={eqCalibQ} min={0.2} max={1.0} step={0.05} format={(v) => v.toFixed(2)} onChange={(v) => { setEqCalibQ(v); setEqLiveOverride(null); }} />
            <Slider label="Ambient Temperature" value={eqAmbTemp} min={10} max={55} step={1} format={(v) => `${v}°C`} onChange={(v) => { setEqAmbTemp(v); setEqLiveOverride(null); }} />
          </div>
        </Card>

        {eqResult.active.oom && (
          <Banner kind="warning" title="Out of Memory (OOM) on Selected Device">
            {eqResult.active.quant_short} needs {eqResult.active.total_ram_gb} GB RAM, exceeding the {eqResult.active.usable_ram_gb} GB usable ceiling on {eqResult.deviceName}. Switch to 4-bit quantization (Q4_K_M / AWQ-INT4) or INT8 KV cache.
          </Banner>
        )}

        {!eqResult.active.oom && eqResult.active.thermal_throttled && (
          <Banner kind="warning" title="Thermal Envelope Exceeded">
            Sustained draw ({eqResult.active.thermal_watts} W) exceeds the effective thermal budget at {eqAmbTemp}°C ambient. Expect sustained clock throttling.
          </Banner>
        )}

        <StatStrip
          label="Edge Quantization & NPU Telemetry"
          items={[
            { label: 'Deployment Verdict', value: eqResult.active.verdict, tag: <StatusTag kind={eqResult.active.verdict === 'PASS' ? 'public' : 'reading'}>{eqResult.active.quant_short}</StatusTag> },
            { label: 'RAM Footprint', value: `${eqResult.active.total_ram_gb} / ${eqResult.active.usable_ram_gb} GB` },
            { label: 'Decode Speed', value: eqResult.active.oom ? '0 tok/s (OOM)' : `${eqResult.active.decode_tps} tok/s`, tag: <StatusTag kind="public">PPL +{eqResult.active.ppl_delta.toFixed(2)}</StatusTag> },
            { label: 'Power / Battery', value: `${eqResult.active.thermal_watts} W · ${eqResult.active.battery_hours !== null ? `${eqResult.active.battery_hours} hr` : 'AC'}` },
          ]}
        />

        <div style={CHART_GRID}>
          <BarChart
            title="Decode Throughput Across Quantization Formats (tok/s)"
            subtitle="OOM formats report 0 tok/s; 4-bit formats maximize memory-bandwidth speed"
            unit="tok/s"
            bars={eqResult.rows.map((r) => ({
              label: r.quant_short,
              value: clampNonNeg(r.decode_tps),
              status: r.quant_id === eqQuant ? 'public' : r.oom ? 'proposal' : 'company',
            }))}
          />
          <BarChart
            title={`Total RAM Footprint vs ${eqResult.active.usable_ram_gb} GB Limit (GB)`}
            subtitle="Includes quantized weights, KV cache, and edge runtime overhead"
            unit="GB"
            bars={eqResult.rows.map((r) => ({
              label: r.quant_short,
              value: clampNonNeg(r.total_ram_gb),
              status: r.oom ? 'proposal' : r.quant_id === eqQuant ? 'public' : 'reading',
            }))}
          />
        </div>

        <Table
          caption={`All 6 Quantization Formats on ${eqResult.deviceName}`}
          showCaption
          columns={eqColumns}
          rows={eqResult.rows}
          rowKey={(r) => r.quant_id}
          rowNoun={['format', 'formats']}
        />
      </div>
    </ChartSyncProvider>
  );

  const annIndexPanel = (
    <ChartSyncProvider>
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem', minWidth: 0 }}>
        <Banner kind="info" title="Everyday Mental Model: Card Catalog vs Reading Every Book">
          Flat search checks every vector (100% accurate, slow at scale). HNSW builds a highway graph in RAM, IVF-PQ compresses vectors into short codes, and DiskANN stores the graph on NVMe SSD. When a metadata filter matches only 1–5% of rows, post-filtering throws away most top-K hits and collapses recall.
        </Banner>

        <Card title="Vector DB & ANN Index Internals Parameters (1536-d Embeddings)">
          <div style={CONTROL_GRID}>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Index Family</span>
              <select style={SELECT_STYLE} value={annFamily} onChange={(e) => { setAnnFamily(e.target.value as 'flat' | 'hnsw' | 'ivf_pq' | 'diskann'); setAnnLiveOverride(null); }}>
                {(['flat', 'hnsw', 'ivf_pq', 'diskann'] as const).map((k) => (
                  <option key={k} value={k}>{String(annFamilies[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>Metadata Filter Strategy</span>
              <select style={SELECT_STYLE} value={annFilterMode} onChange={(e) => { setAnnFilterMode(e.target.value as 'pre_filter' | 'post_filter'); setAnnLiveOverride(null); }}>
                {(['pre_filter', 'post_filter'] as const).map((k) => (
                  <option key={k} value={k}>{String(annFilterModes[k]?.name ?? k)}</option>
                ))}
              </select>
            </label>
            <label style={LABEL_STYLE}>
              <span style={MONO_CAPTION}>PQ Subquantizers (M)</span>
              <select style={SELECT_STYLE} value={annPqM} onChange={(e) => { setAnnPqM(Number(e.target.value)); setAnnLiveOverride(null); }}>
                {annValidPq.map((m) => (
                  <option key={m} value={m}>{m} subvectors ({m} B/vec)</option>
                ))}
              </select>
            </label>
            <Slider label="Dataset Size" value={annNumM} min={1} max={100} step={1} format={(v) => `${v}M vecs`} onChange={(v) => { setAnnNumM(v); setAnnLiveOverride(null); }} />
            <Slider label="Filter Selectivity" value={annSelPct} min={1} max={100} step={1} format={(v) => `${v}%`} onChange={(v) => { setAnnSelPct(v); setAnnLiveOverride(null); }} />
            <Slider label="HNSW Graph M" value={annHnswM} min={8} max={64} step={4} format={(v) => `M=${v}`} onChange={(v) => { setAnnHnswM(v); setAnnLiveOverride(null); }} />
            <Slider label="HNSW ef_search" value={annEfSearch} min={16} max={512} step={16} format={(v) => `ef=${v}`} onChange={(v) => { setAnnEfSearch(v); setAnnLiveOverride(null); }} />
            <Slider label="IVF nlist" value={annIvfNlist} min={256} max={16384} step={256} format={(v) => `${v}`} onChange={(v) => { setAnnIvfNlist(v); setAnnLiveOverride(null); }} />
            <Slider label="IVF nprobe" value={annIvfNprobe} min={1} max={256} step={1} format={(v) => `${v}`} onChange={(v) => { setAnnIvfNprobe(v); setAnnLiveOverride(null); }} />
            <Slider label="DiskANN Vamana R" value={annVamanaR} min={32} max={128} step={8} format={(v) => `R=${v}`} onChange={(v) => { setAnnVamanaR(v); setAnnLiveOverride(null); }} />
            <Slider label="DiskANN Beam Width" value={annBeamW} min={16} max={256} step={8} format={(v) => `L=${v}`} onChange={(v) => { setAnnBeamW(v); setAnnLiveOverride(null); }} />
          </div>
        </Card>

        {annFilterMode === 'post_filter' && annSelPct <= 10 && (
          <Banner kind="warning" title="Post-Filter Selectivity Collapse">
            With only {annSelPct}% of vectors matching the metadata predicate, post-filtering drops Recall@10 to {annResult.active.recall_pct}%. Switch to Pre-Filter to preserve recall.
          </Banner>
        )}

        <StatStrip
          label="Vector ANN Index Telemetry"
          items={[
            { label: 'Recall@10', value: `${annResult.active.recall_pct}%`, tag: <StatusTag kind={annResult.active.recall_pct >= 90 ? 'public' : 'reading'}>{annResult.active.label}</StatusTag> },
            { label: 'Throughput / P95', value: `${annResult.active.qps.toLocaleString()} QPS`, tag: <StatusTag kind="public">{annResult.active.p95_ms} ms p95</StatusTag> },
            { label: 'RAM / SSD Footprint', value: `${annResult.active.ram_gb} GB / ${annResult.active.ssd_gb} GB` },
            { label: 'Index Build Time', value: `${annResult.active.build_min} min` },
          ]}
        />

        <div style={CHART_GRID}>
          <LineChart
            title="Metadata Filter Selectivity Collapse (Pre-Filter vs Post-Filter)"
            subtitle="Recall@10 (%) across 1%–100% metadata filter selectivity for the active index family"
            x={annResult.selectivityCurve.map((p) => p.label)}
            xTitle="Metadata Filter Selectivity"
            unit="%"
            min={0}
            max={100}
            dots
            series={[
              { key: 'pre', label: 'Pre-Filter Recall@10', values: annResult.selectivityCurve.map((p) => p.preRecall), status: 'public' },
              { key: 'post', label: 'Post-Filter Recall@10', values: annResult.selectivityCurve.map((p) => p.postRecall), status: 'proposal' },
            ]}
          />
          <BarChart
            title={`RAM Footprint by Index Family at ${annNumM}M 1536-d Vectors (GB)`}
            subtitle="IVF-PQ and DiskANN cut RAM by >20x compared to in-memory HNSW"
            unit="GB"
            bars={annResult.allFamilies.map((f) => ({
              label: f.label,
              value: clampNonNeg(f.ram_gb),
              status: f.id === annFamily ? 'public' : 'company',
            }))}
          />
        </div>

        <Table
          caption={`4-Family ANN Comparison (${annNumM}M 1536-d vectors, ${annSelPct}% ${annFilterMode === 'pre_filter' ? 'pre-filter' : 'post-filter'})`}
          showCaption
          columns={annColumns}
          rows={annResult.allFamilies}
          rowKey={(r) => r.id}
          rowNoun={['family', 'families']}
        />
      </div>
    </ChartSyncProvider>
  );

  return (
    <div
      style={{
        maxWidth: '1180px',
        margin: '0 auto',
        display: 'flex',
        flexDirection: 'column',
        gap: '1.1rem',
        minWidth: 0,
      }}
    >
      <header
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'flex-end',
          gap: '0.75rem',
        }}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.3rem', minWidth: 0 }}>
          <div
            style={{
              fontFamily: 'var(--font-mono, monospace)',
              fontSize: '0.74rem',
              letterSpacing: '0.06em',
              textTransform: 'uppercase',
              color: 'var(--rust)',
            }}
          >
            Unified 11-Tab ./charts Systems Lab Bench
          </div>
          <h2
            style={{
              margin: 0,
              fontFamily: 'var(--font-display, Georgia, serif)',
              fontSize: 'clamp(1.45rem, 2.5vw, 2rem)',
              lineHeight: 1.2,
            }}
          >
            AI Systems Physics, Data Curation, Edge NPU, ANN & FinOps
          </h2>
          <p style={{ margin: 0, color: 'var(--muted)', fontSize: '0.92rem', maxWidth: '68ch' }}>
            Every tab runs deterministic physics and cost models synced to URL hash state, with optional live Python backend execution when running locally.
          </p>
        </div>

        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
          {runtimeMode === 'live_python_backend' && activeTab !== 'arena' && (
            <button
              type="button"
              className="sd-studio-btn"
              onClick={handleSyncActiveTab}
              disabled={liveSyncBusy}
            >
              {liveSyncBusy ? 'Syncing Python…' : `Sync Live /api (${liveSyncSource})`}
            </button>
          )}
          <button
            type="button"
            className="sd-studio-primary-btn"
            onClick={handleCopyShareUrl}
          >
            {copiedUrl ? 'Copied Shareable URL' : 'Copy Shareable State URL'}
          </button>
        </div>
      </header>

      <Tabs
        label="Systems Lab Bench Simulators"
        value={activeTab}
        onChange={(id) => setActiveTab(id as LabTabId)}
        tabs={[
          { id: 'roofline', label: '1. Roofline', content: rooflinePanel },
          { id: 'cluster', label: '2. Cluster 3D', content: clusterPanel },
          { id: 'posttrain', label: '3. Post-Training', content: posttrainPanel },
          { id: 'rag', label: '4. Hybrid RAG', content: ragPanel },
          { id: 'voice', label: '5. Voice Latency', content: voicePanel },
          { id: 'memory', label: '6. Agent Memory', content: memoryPanel },
          { id: 'finops', label: '7. FinOps', content: finopsPanel },
          { id: 'arena', label: '8. Arena', content: arenaPanel },
          { id: 'data_curation', label: '9. Data Curation', content: dataCurationPanel },
          { id: 'edge_quant', label: '10. Edge Quant', content: edgeQuantPanel },
          { id: 'ann_index', label: '11. Vector ANN', content: annIndexPanel },
        ]}
      />
    </div>
  );
}
