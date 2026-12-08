import { useEffect, useMemo, useState } from 'react';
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
  | 'arena';

const VALID_TABS: readonly LabTabId[] = [
  'roofline',
  'cluster',
  'posttrain',
  'rag',
  'voice',
  'memory',
  'finops',
  'arena',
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
    }
  }, [
    activeTab, rfAcc, rfModel, rfQuant, rfBatch, rfCtx, rfTp,
    clModel, clGpu, clSharding, clNumGpus, clMtbf,
    ptModel, ptMethod, ptOpt, ptKlBeta, ptRank,
    ragPipeline, ragRrfK, ragTopK,
    voiceProfile,
    memArch, memTurns, memMaxCtx,
    finWorkload, finGrid, finQps, finCachePct,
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
            Unified 8-Tab ./charts Systems Lab Bench
          </div>
          <h2
            style={{
              margin: 0,
              fontFamily: 'var(--font-display, Georgia, serif)',
              fontSize: 'clamp(1.45rem, 2.5vw, 2rem)',
              lineHeight: 1.2,
            }}
          >
            AI Systems Physics, Memory, FinOps & Defense Arena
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
        ]}
      />
    </div>
  );
}
