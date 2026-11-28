"""Production extensions: bursty Poisson arrivals, chunked-prefill scheduler,
prefill/decode disaggregation, SLO-attainment curves, and benchmark suite."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
import time
from typing import Iterable, Sequence

from batch_slo_sim.core import (
    BatchEngineConfig,
    InferenceRequest,
    LatencyStats,
    RequestMetrics,
    SLOTargets,
    SimulationResult,
    _ActiveSequence,
    _queue_sort_key,
    _summarize_latencies,
    percentile,
    simulate_continuous_batching,
)

VALID_PREFILL_FAIRNESS = ("fcfs", "round_robin", "sjf")
VALID_ROUTING_POLICIES = ("least_loaded", "round_robin")


@dataclass(frozen=True)
class BurstyWorkloadConfig:
    """Two-state Markov-Modulated Poisson Process (MMPP) workload configuration."""

    num_requests: int = 100
    base_rate_rps: float = 4.0
    burst_multiplier: float = 4.0
    burst_duty_cycle: float = 0.25
    mean_burst_duration_ms: float = 500.0
    prompt_tokens_range: tuple[int, int] = (128, 768)
    output_tokens_range: tuple[int, int] = (32, 160)
    seed: int = 42

    def __post_init__(self) -> None:
        if self.num_requests < 1:
            raise ValueError("num_requests must be >= 1")
        if self.base_rate_rps <= 0.0 or not math.isfinite(self.base_rate_rps):
            raise ValueError("base_rate_rps must be a finite number > 0")
        if self.burst_multiplier < 1.0 or not math.isfinite(self.burst_multiplier):
            raise ValueError("burst_multiplier must be a finite number >= 1.0")
        if not (0.0 <= self.burst_duty_cycle <= 1.0) or not math.isfinite(self.burst_duty_cycle):
            raise ValueError("burst_duty_cycle must be in [0.0, 1.0]")
        if self.mean_burst_duration_ms <= 0.0 or not math.isfinite(self.mean_burst_duration_ms):
            raise ValueError("mean_burst_duration_ms must be a finite number > 0")
        p_min, p_max = self.prompt_tokens_range
        o_min, o_max = self.output_tokens_range
        if p_min < 1 or p_max < p_min:
            raise ValueError("prompt_tokens_range must satisfy 1 <= min <= max")
        if o_min < 1 or o_max < o_min:
            raise ValueError("output_tokens_range must satisfy 1 <= min <= max")


def generate_bursty_poisson_workload(
    num_requests: int = 100,
    base_rate_rps: float = 4.0,
    burst_multiplier: float = 4.0,
    burst_duty_cycle: float = 0.25,
    mean_burst_duration_ms: float = 500.0,
    prompt_tokens_range: tuple[int, int] = (128, 768),
    output_tokens_range: tuple[int, int] = (32, 160),
    seed: int = 42,
) -> list[InferenceRequest]:
    """Generate a deterministic two-state MMPP (bursty Poisson) request stream."""
    cfg = BurstyWorkloadConfig(
        num_requests=num_requests,
        base_rate_rps=base_rate_rps,
        burst_multiplier=burst_multiplier,
        burst_duty_cycle=burst_duty_cycle,
        mean_burst_duration_ms=mean_burst_duration_ms,
        prompt_tokens_range=prompt_tokens_range,
        output_tokens_range=output_tokens_range,
        seed=seed,
    )
    rng = random.Random(cfg.seed)
    p_min, p_max = cfg.prompt_tokens_range
    o_min, o_max = cfg.output_tokens_range

    burst_rate_rps = cfg.base_rate_rps * cfg.burst_multiplier
    t_ms = 0.0

    # Pure homogeneous boundary cases
    if cfg.burst_duty_cycle == 0.0 or cfg.burst_duty_cycle == 1.0 or cfg.burst_multiplier == 1.0:
        eff_rate = burst_rate_rps if cfg.burst_duty_cycle == 1.0 else cfg.base_rate_rps
        workload: list[InferenceRequest] = []
        for i in range(cfg.num_requests):
            if i > 0:
                t_ms += rng.expovariate(eff_rate) * 1000.0
            workload.append(
                InferenceRequest(
                    request_id=f"burst-{i + 1:04d}",
                    arrival_time_ms=t_ms,
                    prompt_tokens=rng.randint(p_min, p_max),
                    output_tokens=rng.randint(o_min, o_max),
                    priority=rng.randint(0, 2),
                )
            )
        return workload

    mean_calm_duration_ms = cfg.mean_burst_duration_ms * (1.0 - cfg.burst_duty_cycle) / cfg.burst_duty_cycle
    in_burst = rng.random() < cfg.burst_duty_cycle
    state_end_ms = rng.expovariate(
        1.0 / (cfg.mean_burst_duration_ms if in_burst else mean_calm_duration_ms)
    )

    workload = []
    for i in range(cfg.num_requests):
        if i > 0:
            while True:
                rate_rps = burst_rate_rps if in_burst else cfg.base_rate_rps
                candidate_ms = t_ms + rng.expovariate(rate_rps) * 1000.0
                if candidate_ms <= state_end_ms:
                    t_ms = candidate_ms
                    break
                # Transition to the opposite state at state_end_ms (memoryless renewal)
                t_ms = state_end_ms
                in_burst = not in_burst
                duration_mean = cfg.mean_burst_duration_ms if in_burst else mean_calm_duration_ms
                state_end_ms = t_ms + rng.expovariate(1.0 / duration_mean)

        workload.append(
            InferenceRequest(
                request_id=f"burst-{i + 1:04d}",
                arrival_time_ms=t_ms,
                prompt_tokens=rng.randint(p_min, p_max),
                output_tokens=rng.randint(o_min, o_max),
                priority=rng.randint(0, 2),
            )
        )
    return workload


@dataclass(frozen=True)
class ChunkedPrefillConfig:
    """Fine-grained chunked-prefill token-budget scheduler configuration."""

    max_tokens_per_step: int = 1024
    chunk_size_tokens: int = 256
    max_prefill_tokens_per_step: int = 512
    decode_priority: bool = True
    prefill_fairness: str = "fcfs"

    def __post_init__(self) -> None:
        if self.max_tokens_per_step < 1:
            raise ValueError("max_tokens_per_step must be >= 1")
        if self.chunk_size_tokens < 1:
            raise ValueError("chunk_size_tokens must be >= 1")
        if self.max_prefill_tokens_per_step < 1:
            raise ValueError("max_prefill_tokens_per_step must be >= 1")
        if self.prefill_fairness not in VALID_PREFILL_FAIRNESS:
            raise ValueError(
                f"prefill_fairness must be one of {VALID_PREFILL_FAIRNESS}, got {self.prefill_fairness!r}"
            )


@dataclass(frozen=True)
class ChunkedPrefillStep:
    """Scheduled token allocations for a single forward pass."""

    decode_ids: list[str]
    prefill_chunks: list[tuple[str, int]]
    decode_tokens: int
    prefill_tokens: int
    remaining_budget: int


class ChunkedPrefillScheduler:
    """Schedules decode tokens and bounded prefill chunks per forward step."""

    def __init__(self, config: ChunkedPrefillConfig | None = None) -> None:
        self.config = config or ChunkedPrefillConfig()
        self._rr_cursor = 0

    def plan_step(
        self,
        active_prefills: Sequence[tuple[str, int]],
        active_decodes: Sequence[str],
    ) -> ChunkedPrefillStep:
        """Compute decode and prefill token allocations for one step.

        Args:
            active_prefills: Sequence of ``(request_id, remaining_prompt_tokens)``.
            active_decodes: Sequence of ``request_id`` ready for a decode token.
        """
        cfg = self.config
        budget = cfg.max_tokens_per_step
        decode_ids: list[str] = []
        prefill_chunks: list[tuple[str, int]] = []

        def _allocate_decodes() -> None:
            nonlocal budget
            for req_id in active_decodes:
                if budget < 1:
                    break
                decode_ids.append(req_id)
                budget -= 1

        def _allocate_prefills() -> None:
            nonlocal budget
            if not active_prefills or budget <= 0:
                return
            prefill_budget = min(budget, cfg.max_prefill_tokens_per_step)
            ordered = list(active_prefills)
            if cfg.prefill_fairness == "sjf":
                ordered.sort(key=lambda item: (item[1], item[0]))
            elif cfg.prefill_fairness == "round_robin" and len(ordered) > 1:
                offset = self._rr_cursor % len(ordered)
                ordered = ordered[offset:] + ordered[:offset]
                self._rr_cursor = (self._rr_cursor + 1) % len(ordered)

            for req_id, remaining in ordered:
                if prefill_budget <= 0 or budget <= 0:
                    break
                if remaining <= 0:
                    continue
                chunk = min(remaining, cfg.chunk_size_tokens, prefill_budget, budget)
                if chunk > 0:
                    prefill_chunks.append((req_id, chunk))
                    prefill_budget -= chunk
                    budget -= chunk

        if cfg.decode_priority:
            _allocate_decodes()
            _allocate_prefills()
        else:
            _allocate_prefills()
            _allocate_decodes()

        return ChunkedPrefillStep(
            decode_ids=decode_ids,
            prefill_chunks=prefill_chunks,
            decode_tokens=len(decode_ids),
            prefill_tokens=sum(c for _, c in prefill_chunks),
            remaining_budget=budget,
        )


def _validate_requests_for_kv(
    req_list: list[InferenceRequest],
    kv_capacity: int,
) -> None:
    if not req_list:
        raise ValueError("requests must contain at least one InferenceRequest")
    seen_ids: set[str] = set()
    for req in req_list:
        if req.request_id in seen_ids:
            raise ValueError(f"duplicate request_id: {req.request_id!r}")
        seen_ids.add(req.request_id)
        peak_kv = req.prompt_tokens + req.output_tokens
        if peak_kv > kv_capacity:
            raise ValueError(
                f"request {req.request_id!r} requires {peak_kv} KV tokens, "
                f"exceeding kv_cache_capacity_tokens={kv_capacity}"
            )


def _evaluate_slo(
    ttft_stats: LatencyStats,
    tpot_stats: LatencyStats,
    e2e_stats: LatencyStats,
    slo: SLOTargets | None,
) -> tuple[bool | None, list[str]]:
    if slo is None:
        return None, []
    violations: list[str] = []
    if ttft_stats.p95_ms > slo.ttft_p95_ms:
        violations.append(f"ttft_p95_ms={ttft_stats.p95_ms:.2f} > target={slo.ttft_p95_ms:.2f}")
    if tpot_stats.p95_ms > slo.tpot_p95_ms:
        violations.append(f"tpot_p95_ms={tpot_stats.p95_ms:.2f} > target={slo.tpot_p95_ms:.2f}")
    if e2e_stats.p95_ms > slo.e2e_p95_ms:
        violations.append(f"e2e_p95_ms={e2e_stats.p95_ms:.2f} > target={slo.e2e_p95_ms:.2f}")
    return len(violations) == 0, violations


def simulate_chunked_prefill(
    requests: Iterable[InferenceRequest],
    config: BatchEngineConfig | None = None,
    scheduler_config: ChunkedPrefillConfig | None = None,
    slo: SLOTargets | None = None,
) -> SimulationResult:
    """Run continuous batching driven by the fine-grained ChunkedPrefillScheduler."""
    cfg = config or BatchEngineConfig()
    sched_cfg = scheduler_config or ChunkedPrefillConfig(
        max_tokens_per_step=cfg.max_tokens_per_step,
        chunk_size_tokens=min(256, cfg.max_tokens_per_step),
        max_prefill_tokens_per_step=min(512, cfg.max_tokens_per_step),
    )
    scheduler = ChunkedPrefillScheduler(sched_cfg)

    req_list = list(requests)
    _validate_requests_for_kv(req_list, cfg.kv_cache_capacity_tokens)

    pending = sorted(req_list, key=lambda r: (r.arrival_time_ms, r.request_id))
    pending_idx = 0
    total_count = len(pending)

    waiting: list[InferenceRequest] = []
    active: list[_ActiveSequence] = []
    completed: list[RequestMetrics] = []

    now_ms = pending[0].arrival_time_ms
    reserved_kv = 0
    total_steps = 0
    sum_batch_sizes = 0
    sum_token_utilization = 0.0

    def admit_arrived(current_ms: float) -> None:
        nonlocal pending_idx
        while pending_idx < total_count and pending[pending_idx].arrival_time_ms <= current_ms:
            waiting.append(pending[pending_idx])
            pending_idx += 1

    while len(completed) < total_count:
        admit_arrived(now_ms)
        if not active and not waiting:
            now_ms = pending[pending_idx].arrival_time_ms
            admit_arrived(now_ms)

        if waiting:
            waiting.sort(key=lambda r: _queue_sort_key(r, cfg.scheduling_policy))
            remaining_waiting: list[InferenceRequest] = []
            for req in waiting:
                need_kv = req.prompt_tokens + req.output_tokens
                if (
                    len(active) < cfg.max_batch_size
                    and reserved_kv + need_kv <= cfg.kv_cache_capacity_tokens
                ):
                    active.append(_ActiveSequence(request=req, admit_time_ms=now_ms))
                    reserved_kv += need_kv
                else:
                    remaining_waiting.append(req)
            waiting = remaining_waiting

        by_id = {seq.request.request_id: seq for seq in active}
        active_decodes = [seq.request.request_id for seq in active if seq.is_prefill_complete]
        active_prefills = [
            (seq.request.request_id, seq.request.prompt_tokens - seq.prefill_done)
            for seq in active
            if not seq.is_prefill_complete
        ]

        plan = scheduler.plan_step(active_prefills=active_prefills, active_decodes=active_decodes)
        tokens_processed = plan.prefill_tokens + plan.decode_tokens
        active_kv_tokens = sum(seq.active_kv_tokens for seq in active) + plan.prefill_tokens

        step_ms = (
            cfg.base_step_overhead_ms
            + plan.prefill_tokens * cfg.ms_per_prefill_token
            + plan.decode_tokens * cfg.ms_per_decode_token
            + (active_kv_tokens / 1000.0) * cfg.kv_read_ms_per_1k_tokens
        )

        now_ms += step_ms
        total_steps += 1
        sum_batch_sizes += len(plan.decode_ids) + len(plan.prefill_chunks)
        sum_token_utilization += tokens_processed / sched_cfg.max_tokens_per_step

        for req_id in plan.decode_ids:
            by_id[req_id].output_generated += 1

        for req_id, chunk in plan.prefill_chunks:
            seq = by_id[req_id]
            seq.prefill_done += chunk
            if seq.is_prefill_complete:
                seq.first_token_time_ms = now_ms
                seq.output_generated += 1

        still_active: list[_ActiveSequence] = []
        for seq in active:
            if seq.output_generated >= seq.request.output_tokens:
                seq.completion_time_ms = now_ms
                reserved_kv -= seq.reserved_kv_tokens
                first_ms = seq.first_token_time_ms if seq.first_token_time_ms is not None else now_ms
                ttft_ms = first_ms - seq.request.arrival_time_ms
                e2e_ms = now_ms - seq.request.arrival_time_ms
                queue_wait_ms = seq.admit_time_ms - seq.request.arrival_time_ms
                tpot_ms = (
                    (now_ms - first_ms) / (seq.request.output_tokens - 1)
                    if seq.request.output_tokens > 1
                    else 0.0
                )
                completed.append(
                    RequestMetrics(
                        request_id=seq.request.request_id,
                        arrival_time_ms=seq.request.arrival_time_ms,
                        admit_time_ms=seq.admit_time_ms,
                        first_token_time_ms=first_ms,
                        completion_time_ms=now_ms,
                        queue_wait_ms=queue_wait_ms,
                        ttft_ms=ttft_ms,
                        tpot_ms=tpot_ms,
                        e2e_latency_ms=e2e_ms,
                        prompt_tokens=seq.request.prompt_tokens,
                        output_tokens=seq.request.output_tokens,
                    )
                )
            else:
                still_active.append(seq)
        active = still_active

    completed.sort(key=lambda m: (m.arrival_time_ms, m.request_id))
    first_arrival_ms = min(m.arrival_time_ms for m in completed)
    last_completion_ms = max(m.completion_time_ms for m in completed)
    makespan_ms = max(last_completion_ms - first_arrival_ms, 1e-9)
    makespan_s = makespan_ms / 1000.0

    total_prompt = sum(m.prompt_tokens for m in completed)
    total_output = sum(m.output_tokens for m in completed)

    ttft_stats = _summarize_latencies([m.ttft_ms for m in completed])
    tpot_stats = _summarize_latencies([m.tpot_ms for m in completed if m.output_tokens > 1])
    e2e_stats = _summarize_latencies([m.e2e_latency_ms for m in completed])
    queue_stats = _summarize_latencies([m.queue_wait_ms for m in completed])
    slo_passed, slo_violations = _evaluate_slo(ttft_stats, tpot_stats, e2e_stats, slo)

    return SimulationResult(
        total_requests=total_count,
        total_prompt_tokens=total_prompt,
        total_output_tokens=total_output,
        total_steps=total_steps,
        makespan_ms=makespan_ms,
        throughput_req_per_s=total_count / makespan_s,
        output_tokens_per_s=total_output / makespan_s,
        total_tokens_per_s=(total_prompt + total_output) / makespan_s,
        avg_batch_size=sum_batch_sizes / max(total_steps, 1),
        avg_token_budget_utilization=sum_token_utilization / max(total_steps, 1),
        ttft=ttft_stats,
        tpot=tpot_stats,
        e2e_latency=e2e_stats,
        queue_wait=queue_stats,
        slo_passed=slo_passed,
        slo_violations=slo_violations,
        requests=completed,
    )


@dataclass(frozen=True)
class DisaggregatedEngineConfig:
    """Configuration for a prefill/decode disaggregated LLM serving cluster."""

    num_prefill_workers: int = 2
    num_decode_workers: int = 2
    prefill_config: BatchEngineConfig = field(
        default_factory=lambda: BatchEngineConfig(
            max_batch_size=8,
            max_tokens_per_step=2048,
            kv_cache_capacity_tokens=32768,
            base_step_overhead_ms=3.5,
            ms_per_prefill_token=0.07,
            ms_per_decode_token=0.45,
            kv_read_ms_per_1k_tokens=0.10,
            chunked_prefill=True,
        )
    )
    decode_config: BatchEngineConfig = field(
        default_factory=lambda: BatchEngineConfig(
            max_batch_size=32,
            max_tokens_per_step=512,
            kv_cache_capacity_tokens=65536,
            base_step_overhead_ms=3.0,
            ms_per_prefill_token=0.08,
            ms_per_decode_token=0.35,
            kv_read_ms_per_1k_tokens=0.12,
            chunked_prefill=True,
        )
    )
    kv_transfer_base_latency_ms: float = 2.0
    kv_transfer_tokens_per_ms: float = 500.0
    routing_policy: str = "least_loaded"

    def __post_init__(self) -> None:
        if self.num_prefill_workers < 1:
            raise ValueError("num_prefill_workers must be >= 1")
        if self.num_decode_workers < 1:
            raise ValueError("num_decode_workers must be >= 1")
        if self.kv_transfer_base_latency_ms < 0.0 or not math.isfinite(
            self.kv_transfer_base_latency_ms
        ):
            raise ValueError("kv_transfer_base_latency_ms must be a finite number >= 0")
        if self.kv_transfer_tokens_per_ms <= 0.0 or not math.isfinite(
            self.kv_transfer_tokens_per_ms
        ):
            raise ValueError("kv_transfer_tokens_per_ms must be a finite number > 0")
        if self.routing_policy not in VALID_ROUTING_POLICIES:
            raise ValueError(
                f"routing_policy must be one of {VALID_ROUTING_POLICIES}, got {self.routing_policy!r}"
            )


@dataclass(frozen=True)
class DisaggregatedSimulationResult:
    """Aggregated metrics for prefill/decode disaggregated serving."""

    total_requests: int
    total_prompt_tokens: int
    total_output_tokens: int
    prefill_steps: int
    decode_steps: int
    makespan_ms: float
    throughput_req_per_s: float
    output_tokens_per_s: float
    total_tokens_per_s: float
    prefill_worker_utilization: float
    decode_worker_utilization: float
    ttft: LatencyStats
    tpot: LatencyStats
    e2e_latency: LatencyStats
    queue_wait: LatencyStats
    kv_transfer_latency: LatencyStats
    slo_passed: bool | None = None
    slo_violations: list[str] = field(default_factory=list)
    requests: list[RequestMetrics] = field(default_factory=list)

    def to_dict(self, include_requests: bool = False) -> dict[str, object]:
        payload: dict[str, object] = {
            "total_requests": self.total_requests,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_output_tokens": self.total_output_tokens,
            "prefill_steps": self.prefill_steps,
            "decode_steps": self.decode_steps,
            "makespan_ms": round(self.makespan_ms, 3),
            "throughput_req_per_s": round(self.throughput_req_per_s, 3),
            "output_tokens_per_s": round(self.output_tokens_per_s, 3),
            "total_tokens_per_s": round(self.total_tokens_per_s, 3),
            "prefill_worker_utilization": round(self.prefill_worker_utilization, 4),
            "decode_worker_utilization": round(self.decode_worker_utilization, 4),
            "ttft": self.ttft.to_dict(),
            "tpot": self.tpot.to_dict(),
            "e2e_latency": self.e2e_latency.to_dict(),
            "queue_wait": self.queue_wait.to_dict(),
            "kv_transfer_latency": self.kv_transfer_latency.to_dict(),
            "slo_passed": self.slo_passed,
            "slo_violations": list(self.slo_violations),
        }
        if include_requests:
            payload["requests"] = [r.to_dict() for r in self.requests]
        return payload


@dataclass
class _PrefillCompletion:
    request: InferenceRequest
    admit_time_ms: float
    first_token_time_ms: float
    kv_transfer_ms: float
    decode_arrival_ms: float


def _simulate_prefill_worker(
    worker_requests: list[InferenceRequest],
    cfg: BatchEngineConfig,
    kv_base_ms: float,
    kv_tokens_per_ms: float,
) -> tuple[list[_PrefillCompletion], int, float]:
    """Simulate a single prefill-only worker producing first tokens and KV transfers."""
    if not worker_requests:
        return [], 0, 0.0

    pending = sorted(worker_requests, key=lambda r: (r.arrival_time_ms, r.request_id))
    pending_idx = 0
    total = len(pending)
    waiting: list[InferenceRequest] = []
    active: list[_ActiveSequence] = []
    done: list[_PrefillCompletion] = []

    now_ms = pending[0].arrival_time_ms
    reserved_kv = 0
    steps = 0
    busy_ms = 0.0

    def admit(curr: float) -> None:
        nonlocal pending_idx
        while pending_idx < total and pending[pending_idx].arrival_time_ms <= curr:
            waiting.append(pending[pending_idx])
            pending_idx += 1

    while len(done) < total:
        admit(now_ms)
        if not active and not waiting:
            now_ms = pending[pending_idx].arrival_time_ms
            admit(now_ms)

        if waiting:
            waiting.sort(key=lambda r: _queue_sort_key(r, cfg.scheduling_policy))
            rem: list[InferenceRequest] = []
            for req in waiting:
                need_kv = req.prompt_tokens
                if (
                    len(active) < cfg.max_batch_size
                    and reserved_kv + need_kv <= cfg.kv_cache_capacity_tokens
                ):
                    active.append(_ActiveSequence(request=req, admit_time_ms=now_ms))
                    reserved_kv += need_kv
                else:
                    rem.append(req)
            waiting = rem

        token_budget = cfg.max_tokens_per_step
        allocs: list[tuple[_ActiveSequence, int]] = []
        for seq in active:
            remaining = seq.request.prompt_tokens - seq.prefill_done
            if cfg.chunked_prefill:
                if token_budget <= 0:
                    break
                chunk = min(remaining, token_budget)
                allocs.append((seq, chunk))
                token_budget -= chunk
            else:
                if token_budget >= remaining:
                    allocs.append((seq, remaining))
                    token_budget -= remaining

        prefill_tokens = sum(c for _, c in allocs)
        active_kv = sum(seq.active_kv_tokens for seq in active) + prefill_tokens
        step_ms = (
            cfg.base_step_overhead_ms
            + prefill_tokens * cfg.ms_per_prefill_token
            + (active_kv / 1000.0) * cfg.kv_read_ms_per_1k_tokens
        )
        now_ms += step_ms
        busy_ms += step_ms
        steps += 1

        for seq, chunk in allocs:
            seq.prefill_done += chunk

        still_active: list[_ActiveSequence] = []
        for seq in active:
            if seq.is_prefill_complete:
                reserved_kv -= seq.request.prompt_tokens
                xfer_ms = (
                    kv_base_ms + (seq.request.prompt_tokens / kv_tokens_per_ms)
                    if seq.request.output_tokens > 1
                    else 0.0
                )
                done.append(
                    _PrefillCompletion(
                        request=seq.request,
                        admit_time_ms=seq.admit_time_ms,
                        first_token_time_ms=now_ms,
                        kv_transfer_ms=xfer_ms,
                        decode_arrival_ms=now_ms + xfer_ms,
                    )
                )
            else:
                still_active.append(seq)
        active = still_active

    return done, steps, busy_ms


def _simulate_decode_worker(
    worker_items: list[_PrefillCompletion],
    cfg: BatchEngineConfig,
) -> tuple[list[RequestMetrics], int, float]:
    """Simulate a single decode-only worker handling autoregressive token generation."""
    if not worker_items:
        return [], 0, 0.0

    pending = sorted(worker_items, key=lambda c: (c.decode_arrival_ms, c.request.request_id))
    pending_idx = 0
    total = len(pending)
    waiting: list[_PrefillCompletion] = []
    active: list[tuple[_PrefillCompletion, int]] = []  # (item, output_generated)
    completed: list[RequestMetrics] = []

    now_ms = pending[0].decode_arrival_ms
    reserved_kv = 0
    steps = 0
    busy_ms = 0.0

    def admit(curr: float) -> None:
        nonlocal pending_idx
        while pending_idx < total and pending[pending_idx].decode_arrival_ms <= curr:
            waiting.append(pending[pending_idx])
            pending_idx += 1

    while len(completed) < total:
        admit(now_ms)
        if not active and not waiting:
            now_ms = pending[pending_idx].decode_arrival_ms
            admit(now_ms)

        if waiting:
            waiting.sort(key=lambda c: _queue_sort_key(c.request, cfg.scheduling_policy))
            rem: list[_PrefillCompletion] = []
            for item in waiting:
                need_kv = item.request.prompt_tokens + item.request.output_tokens
                if (
                    len(active) < cfg.max_batch_size
                    and reserved_kv + need_kv <= cfg.kv_cache_capacity_tokens
                ):
                    active.append((item, 1))  # 1st token already generated during prefill
                    reserved_kv += need_kv
                else:
                    rem.append(item)
            waiting = rem

        decode_count = min(len(active), cfg.max_tokens_per_step)
        active_kv = sum(
            item.request.prompt_tokens + gen for item, gen in active[:decode_count]
        )
        step_ms = (
            cfg.base_step_overhead_ms
            + decode_count * cfg.ms_per_decode_token
            + (active_kv / 1000.0) * cfg.kv_read_ms_per_1k_tokens
        )
        now_ms += step_ms
        busy_ms += step_ms
        steps += 1

        still_active: list[tuple[_PrefillCompletion, int]] = []
        for idx, (item, gen) in enumerate(active):
            new_gen = gen + (1 if idx < decode_count else 0)
            if new_gen >= item.request.output_tokens:
                reserved_kv -= item.request.prompt_tokens + item.request.output_tokens
                req = item.request
                ttft_ms = item.first_token_time_ms - req.arrival_time_ms
                e2e_ms = now_ms - req.arrival_time_ms
                queue_wait_ms = item.admit_time_ms - req.arrival_time_ms
                tpot_ms = (now_ms - item.first_token_time_ms) / (req.output_tokens - 1)
                completed.append(
                    RequestMetrics(
                        request_id=req.request_id,
                        arrival_time_ms=req.arrival_time_ms,
                        admit_time_ms=item.admit_time_ms,
                        first_token_time_ms=item.first_token_time_ms,
                        completion_time_ms=now_ms,
                        queue_wait_ms=queue_wait_ms,
                        ttft_ms=ttft_ms,
                        tpot_ms=tpot_ms,
                        e2e_latency_ms=e2e_ms,
                        prompt_tokens=req.prompt_tokens,
                        output_tokens=req.output_tokens,
                    )
                )
            else:
                still_active.append((item, new_gen))
        active = still_active

    return completed, steps, busy_ms


def simulate_disaggregated_serving(
    requests: Iterable[InferenceRequest],
    config: DisaggregatedEngineConfig | None = None,
    slo: SLOTargets | None = None,
) -> DisaggregatedSimulationResult:
    """Simulate a prefill/decode disaggregated cluster with KV-cache transfer."""
    cfg = config or DisaggregatedEngineConfig()
    req_list = list(requests)
    if not req_list:
        raise ValueError("requests must contain at least one InferenceRequest")

    seen_ids: set[str] = set()
    for req in req_list:
        if req.request_id in seen_ids:
            raise ValueError(f"duplicate request_id: {req.request_id!r}")
        seen_ids.add(req.request_id)
        if req.prompt_tokens > cfg.prefill_config.kv_cache_capacity_tokens:
            raise ValueError(
                f"request {req.request_id!r} requires {req.prompt_tokens} prefill KV tokens, "
                f"exceeding prefill kv_cache_capacity_tokens={cfg.prefill_config.kv_cache_capacity_tokens}"
            )
        if not cfg.prefill_config.chunked_prefill and req.prompt_tokens > cfg.prefill_config.max_tokens_per_step:
            raise ValueError(
                f"request {req.request_id!r} prompt_tokens={req.prompt_tokens} exceeds "
                f"prefill max_tokens_per_step={cfg.prefill_config.max_tokens_per_step} with chunked_prefill=False"
            )
        if req.output_tokens > 1:
            peak_kv = req.prompt_tokens + req.output_tokens
            if peak_kv > cfg.decode_config.kv_cache_capacity_tokens:
                raise ValueError(
                    f"request {req.request_id!r} requires {peak_kv} decode KV tokens, "
                    f"exceeding decode kv_cache_capacity_tokens={cfg.decode_config.kv_cache_capacity_tokens}"
                )

    ordered = sorted(req_list, key=lambda r: (r.arrival_time_ms, r.request_id))

    # Route requests across prefill workers
    prefill_buckets: list[list[InferenceRequest]] = [[] for _ in range(cfg.num_prefill_workers)]
    prefill_load = [0] * cfg.num_prefill_workers
    for idx, req in enumerate(ordered):
        if cfg.routing_policy == "round_robin":
            w = idx % cfg.num_prefill_workers
        else:
            w = min(range(cfg.num_prefill_workers), key=lambda i: (prefill_load[i], i))
        prefill_buckets[w].append(req)
        prefill_load[w] += req.prompt_tokens

    prefill_completions: list[_PrefillCompletion] = []
    total_prefill_steps = 0
    total_prefill_busy_ms = 0.0
    for bucket in prefill_buckets:
        done, steps, busy = _simulate_prefill_worker(
            bucket,
            cfg.prefill_config,
            cfg.kv_transfer_base_latency_ms,
            cfg.kv_transfer_tokens_per_ms,
        )
        prefill_completions.extend(done)
        total_prefill_steps += steps
        total_prefill_busy_ms += busy

    # Separate single-token requests (already complete) from multi-token decode requests
    completed: list[RequestMetrics] = []
    decode_candidates: list[_PrefillCompletion] = []
    for item in prefill_completions:
        req = item.request
        if req.output_tokens == 1:
            ttft_ms = item.first_token_time_ms - req.arrival_time_ms
            completed.append(
                RequestMetrics(
                    request_id=req.request_id,
                    arrival_time_ms=req.arrival_time_ms,
                    admit_time_ms=item.admit_time_ms,
                    first_token_time_ms=item.first_token_time_ms,
                    completion_time_ms=item.first_token_time_ms,
                    queue_wait_ms=item.admit_time_ms - req.arrival_time_ms,
                    ttft_ms=ttft_ms,
                    tpot_ms=0.0,
                    e2e_latency_ms=ttft_ms,
                    prompt_tokens=req.prompt_tokens,
                    output_tokens=req.output_tokens,
                )
            )
        else:
            decode_candidates.append(item)

    decode_candidates.sort(key=lambda c: (c.decode_arrival_ms, c.request.request_id))
    decode_buckets: list[list[_PrefillCompletion]] = [[] for _ in range(cfg.num_decode_workers)]
    decode_load = [0] * cfg.num_decode_workers
    for idx, item in enumerate(decode_candidates):
        if cfg.routing_policy == "round_robin":
            w = idx % cfg.num_decode_workers
        else:
            w = min(range(cfg.num_decode_workers), key=lambda i: (decode_load[i], i))
        decode_buckets[w].append(item)
        decode_load[w] += item.request.prompt_tokens + item.request.output_tokens

    total_decode_steps = 0
    total_decode_busy_ms = 0.0
    for bucket in decode_buckets:
        done_metrics, steps, busy = _simulate_decode_worker(bucket, cfg.decode_config)
        completed.extend(done_metrics)
        total_decode_steps += steps
        total_decode_busy_ms += busy

    completed.sort(key=lambda m: (m.arrival_time_ms, m.request_id))
    first_arrival_ms = min(m.arrival_time_ms for m in completed)
    last_completion_ms = max(m.completion_time_ms for m in completed)
    makespan_ms = max(last_completion_ms - first_arrival_ms, 1e-9)
    makespan_s = makespan_ms / 1000.0

    total_prompt = sum(m.prompt_tokens for m in completed)
    total_output = sum(m.output_tokens for m in completed)

    ttft_stats = _summarize_latencies([m.ttft_ms for m in completed])
    tpot_stats = _summarize_latencies([m.tpot_ms for m in completed if m.output_tokens > 1])
    e2e_stats = _summarize_latencies([m.e2e_latency_ms for m in completed])
    queue_stats = _summarize_latencies([m.queue_wait_ms for m in completed])
    kv_xfer_stats = _summarize_latencies([c.kv_transfer_ms for c in prefill_completions])
    slo_passed, slo_violations = _evaluate_slo(ttft_stats, tpot_stats, e2e_stats, slo)

    prefill_util = min(total_prefill_busy_ms / (makespan_ms * cfg.num_prefill_workers), 1.0)
    decode_util = min(total_decode_busy_ms / (makespan_ms * cfg.num_decode_workers), 1.0)

    return DisaggregatedSimulationResult(
        total_requests=len(completed),
        total_prompt_tokens=total_prompt,
        total_output_tokens=total_output,
        prefill_steps=total_prefill_steps,
        decode_steps=total_decode_steps,
        makespan_ms=makespan_ms,
        throughput_req_per_s=len(completed) / makespan_s,
        output_tokens_per_s=total_output / makespan_s,
        total_tokens_per_s=(total_prompt + total_output) / makespan_s,
        prefill_worker_utilization=prefill_util,
        decode_worker_utilization=decode_util,
        ttft=ttft_stats,
        tpot=tpot_stats,
        e2e_latency=e2e_stats,
        queue_wait=queue_stats,
        kv_transfer_latency=kv_xfer_stats,
        slo_passed=slo_passed,
        slo_violations=slo_violations,
        requests=completed,
    )


@dataclass(frozen=True)
class SLOAttainmentPoint:
    """SLO attainment and p50/p95/p99 TTFT & TPOT summary at one arrival rate."""

    arrival_rate_rps: float
    throughput_req_per_s: float
    output_tokens_per_s: float
    ttft_p50_ms: float
    ttft_p95_ms: float
    ttft_p99_ms: float
    tpot_p50_ms: float
    tpot_p95_ms: float
    tpot_p99_ms: float
    e2e_p50_ms: float
    e2e_p95_ms: float
    e2e_p99_ms: float
    ttft_attainment_rate: float
    tpot_attainment_rate: float
    joint_attainment_rate: float
    slo_passed: bool

    def to_dict(self) -> dict[str, object]:
        return {
            "arrival_rate_rps": round(self.arrival_rate_rps, 3),
            "throughput_req_per_s": round(self.throughput_req_per_s, 3),
            "output_tokens_per_s": round(self.output_tokens_per_s, 3),
            "ttft_p50_ms": round(self.ttft_p50_ms, 3),
            "ttft_p95_ms": round(self.ttft_p95_ms, 3),
            "ttft_p99_ms": round(self.ttft_p99_ms, 3),
            "tpot_p50_ms": round(self.tpot_p50_ms, 3),
            "tpot_p95_ms": round(self.tpot_p95_ms, 3),
            "tpot_p99_ms": round(self.tpot_p99_ms, 3),
            "e2e_p50_ms": round(self.e2e_p50_ms, 3),
            "e2e_p95_ms": round(self.e2e_p95_ms, 3),
            "e2e_p99_ms": round(self.e2e_p99_ms, 3),
            "ttft_attainment_rate": round(self.ttft_attainment_rate, 4),
            "tpot_attainment_rate": round(self.tpot_attainment_rate, 4),
            "joint_attainment_rate": round(self.joint_attainment_rate, 4),
            "slo_passed": self.slo_passed,
        }


@dataclass(frozen=True)
class SLOAttainmentCurve:
    """p50/p95/p99 TTFT & TPOT SLO-attainment curve across arrival rates."""

    mode: str
    ttft_slo_ms: float
    tpot_slo_ms: float
    target_attainment: float
    goodput_rps: float
    points: list[SLOAttainmentPoint]

    def to_dict(self) -> dict[str, object]:
        return {
            "mode": self.mode,
            "ttft_slo_ms": round(self.ttft_slo_ms, 3),
            "tpot_slo_ms": round(self.tpot_slo_ms, 3),
            "target_attainment": round(self.target_attainment, 4),
            "goodput_rps": round(self.goodput_rps, 3),
            "points": [p.to_dict() for p in self.points],
        }


def compute_slo_attainment_curve(
    arrival_rates_rps: Sequence[float],
    ttft_slo_ms: float = 250.0,
    tpot_slo_ms: float = 35.0,
    target_attainment: float = 0.95,
    num_requests: int = 80,
    mode: str = "colocated",
    engine_config: BatchEngineConfig | None = None,
    scheduler_config: ChunkedPrefillConfig | None = None,
    disaggregated_config: DisaggregatedEngineConfig | None = None,
    bursty: bool = False,
    burst_multiplier: float = 4.0,
    burst_duty_cycle: float = 0.25,
    prompt_tokens_range: tuple[int, int] = (128, 768),
    output_tokens_range: tuple[int, int] = (32, 160),
    seed: int = 42,
) -> SLOAttainmentCurve:
    """Sweep arrival rates to compute p50/p95/p99 TTFT & TPOT SLO-attainment curves."""
    if not arrival_rates_rps:
        raise ValueError("arrival_rates_rps must be non-empty")
    if ttft_slo_ms <= 0.0 or not math.isfinite(ttft_slo_ms):
        raise ValueError("ttft_slo_ms must be a finite number > 0")
    if tpot_slo_ms <= 0.0 or not math.isfinite(tpot_slo_ms):
        raise ValueError("tpot_slo_ms must be a finite number > 0")
    if not (0.0 < target_attainment <= 1.0) or not math.isfinite(target_attainment):
        raise ValueError("target_attainment must be in (0.0, 1.0]")
    if mode not in ("colocated", "chunked", "disaggregated"):
        raise ValueError(f"mode must be 'colocated', 'chunked', or 'disaggregated', got {mode!r}")

    points: list[SLOAttainmentPoint] = []
    for rate in arrival_rates_rps:
        workload = generate_bursty_poisson_workload(
            num_requests=num_requests,
            base_rate_rps=rate,
            burst_multiplier=burst_multiplier if bursty else 1.0,
            burst_duty_cycle=burst_duty_cycle if bursty else 0.0,
            prompt_tokens_range=prompt_tokens_range,
            output_tokens_range=output_tokens_range,
            seed=seed,
        )
        if mode == "colocated":
            res: SimulationResult | DisaggregatedSimulationResult = simulate_continuous_batching(
                workload, config=engine_config
            )
        elif mode == "chunked":
            res = simulate_chunked_prefill(
                workload, config=engine_config, scheduler_config=scheduler_config
            )
        else:
            res = simulate_disaggregated_serving(workload, config=disaggregated_config)

        reqs = res.requests
        ttft_ok = sum(1 for r in reqs if r.ttft_ms <= ttft_slo_ms)
        multi_tok = [r for r in reqs if r.output_tokens > 1]
        tpot_ok = sum(1 for r in multi_tok if r.tpot_ms <= tpot_slo_ms)
        joint_ok = sum(
            1
            for r in reqs
            if r.ttft_ms <= ttft_slo_ms and (r.output_tokens <= 1 or r.tpot_ms <= tpot_slo_ms)
        )

        ttft_rate = ttft_ok / len(reqs)
        tpot_rate = tpot_ok / len(multi_tok) if multi_tok else 1.0
        joint_rate = joint_ok / len(reqs)

        points.append(
            SLOAttainmentPoint(
                arrival_rate_rps=rate,
                throughput_req_per_s=res.throughput_req_per_s,
                output_tokens_per_s=res.output_tokens_per_s,
                ttft_p50_ms=res.ttft.p50_ms,
                ttft_p95_ms=res.ttft.p95_ms,
                ttft_p99_ms=res.ttft.p99_ms,
                tpot_p50_ms=res.tpot.p50_ms,
                tpot_p95_ms=res.tpot.p95_ms,
                tpot_p99_ms=res.tpot.p99_ms,
                e2e_p50_ms=res.e2e_latency.p50_ms,
                e2e_p95_ms=res.e2e_latency.p95_ms,
                e2e_p99_ms=res.e2e_latency.p99_ms,
                ttft_attainment_rate=ttft_rate,
                tpot_attainment_rate=tpot_rate,
                joint_attainment_rate=joint_rate,
                slo_passed=joint_rate >= target_attainment,
            )
        )

    goodput_rps = max((p.arrival_rate_rps for p in points if p.slo_passed), default=0.0)
    return SLOAttainmentCurve(
        mode=mode,
        ttft_slo_ms=ttft_slo_ms,
        tpot_slo_ms=tpot_slo_ms,
        target_attainment=target_attainment,
        goodput_rps=goodput_rps,
        points=points,
    )


def run_benchmark(seed: int = 42) -> dict[str, object]:
    """Run a fast, deterministic scale/stress benchmark (<= 200ms) and return JSON receipts."""
    t0 = time.perf_counter()

    bursty_workload = generate_bursty_poisson_workload(
        num_requests=120,
        base_rate_rps=8.0,
        burst_multiplier=4.0,
        burst_duty_cycle=0.25,
        mean_burst_duration_ms=400.0,
        prompt_tokens_range=(128, 768),
        output_tokens_range=(24, 96),
        seed=seed,
    )

    colocated_cfg = BatchEngineConfig(
        max_batch_size=16,
        max_tokens_per_step=1024,
        kv_cache_capacity_tokens=32768,
        chunked_prefill=True,
    )
    chunked_sched_cfg = ChunkedPrefillConfig(
        max_tokens_per_step=1024,
        chunk_size_tokens=256,
        max_prefill_tokens_per_step=512,
        decode_priority=True,
        prefill_fairness="round_robin",
    )
    disagg_cfg = DisaggregatedEngineConfig(
        num_prefill_workers=2,
        num_decode_workers=2,
        kv_transfer_base_latency_ms=2.0,
        kv_transfer_tokens_per_ms=500.0,
    )
    slo = SLOTargets(ttft_p95_ms=250.0, tpot_p95_ms=35.0, e2e_p95_ms=3000.0)

    colocated_res = simulate_continuous_batching(bursty_workload, config=colocated_cfg, slo=slo)
    chunked_res = simulate_chunked_prefill(
        bursty_workload, config=colocated_cfg, scheduler_config=chunked_sched_cfg, slo=slo
    )
    disagg_res = simulate_disaggregated_serving(bursty_workload, config=disagg_cfg, slo=slo)

    sweep_rates = [4.0, 10.0, 18.0]
    colocated_curve = compute_slo_attainment_curve(
        arrival_rates_rps=sweep_rates,
        ttft_slo_ms=250.0,
        tpot_slo_ms=35.0,
        num_requests=60,
        mode="colocated",
        engine_config=colocated_cfg,
        bursty=True,
        seed=seed,
    )
    disagg_curve = compute_slo_attainment_curve(
        arrival_rates_rps=sweep_rates,
        ttft_slo_ms=250.0,
        tpot_slo_ms=35.0,
        num_requests=60,
        mode="disaggregated",
        disaggregated_config=disagg_cfg,
        bursty=True,
        seed=seed,
    )

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_simulated_requests = len(bursty_workload) * 3 + len(sweep_rates) * 60 * 2

    return {
        "mode": "benchmark",
        "seed": seed,
        "elapsed_ms": round(elapsed_ms, 3),
        "total_simulated_requests": total_simulated_requests,
        "sim_requests_per_s": round(total_simulated_requests / max(elapsed_ms / 1000.0, 1e-9), 1),
        "bursty_stress": {
            "num_requests": len(bursty_workload),
            "colocated": colocated_res.to_dict(include_requests=False),
            "chunked_prefill": chunked_res.to_dict(include_requests=False),
            "disaggregated": disagg_res.to_dict(include_requests=False),
        },
        "slo_attainment_curves": {
            "colocated": colocated_curve.to_dict(),
            "disaggregated": disagg_curve.to_dict(),
        },
    }
