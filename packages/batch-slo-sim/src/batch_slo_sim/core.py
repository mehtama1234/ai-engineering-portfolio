"""Core discrete-event continuous-batching simulator and SLO metrics."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import math
import random
from typing import Iterable, Sequence

VALID_POLICIES = ("fcfs", "priority", "sjf")


@dataclass(frozen=True)
class InferenceRequest:
    """Single inference request arriving at the serving engine."""

    request_id: str
    arrival_time_ms: float
    prompt_tokens: int
    output_tokens: int
    priority: int = 0

    def __post_init__(self) -> None:
        if not self.request_id:
            raise ValueError("request_id must be a non-empty string")
        if self.arrival_time_ms < 0.0 or not math.isfinite(self.arrival_time_ms):
            raise ValueError("arrival_time_ms must be a finite number >= 0")
        if self.prompt_tokens < 1:
            raise ValueError("prompt_tokens must be >= 1")
        if self.output_tokens < 1:
            raise ValueError("output_tokens must be >= 1")


@dataclass(frozen=True)
class BatchEngineConfig:
    """Hardware and scheduler configuration for a continuous-batching engine."""

    max_batch_size: int = 16
    max_tokens_per_step: int = 1024
    kv_cache_capacity_tokens: int = 32768
    base_step_overhead_ms: float = 4.0
    ms_per_prefill_token: float = 0.08
    ms_per_decode_token: float = 0.45
    kv_read_ms_per_1k_tokens: float = 0.15
    chunked_prefill: bool = True
    scheduling_policy: str = "fcfs"

    def __post_init__(self) -> None:
        if self.max_batch_size < 1:
            raise ValueError("max_batch_size must be >= 1")
        if self.max_tokens_per_step < 1:
            raise ValueError("max_tokens_per_step must be >= 1")
        if self.kv_cache_capacity_tokens < 1:
            raise ValueError("kv_cache_capacity_tokens must be >= 1")
        for attr in (
            "base_step_overhead_ms",
            "ms_per_prefill_token",
            "ms_per_decode_token",
            "kv_read_ms_per_1k_tokens",
        ):
            val = getattr(self, attr)
            if val < 0.0 or not math.isfinite(val):
                raise ValueError(f"{attr} must be a finite number >= 0")
        if self.scheduling_policy not in VALID_POLICIES:
            raise ValueError(
                f"scheduling_policy must be one of {VALID_POLICIES}, got {self.scheduling_policy!r}"
            )


@dataclass(frozen=True)
class SLOTargets:
    """Service-level objective thresholds in milliseconds."""

    ttft_p95_ms: float = 250.0
    tpot_p95_ms: float = 35.0
    e2e_p95_ms: float = 3000.0

    def __post_init__(self) -> None:
        for attr in ("ttft_p95_ms", "tpot_p95_ms", "e2e_p95_ms"):
            val = getattr(self, attr)
            if val <= 0.0 or not math.isfinite(val):
                raise ValueError(f"{attr} must be a finite number > 0")


@dataclass(frozen=True)
class LatencyStats:
    """Summary percentiles for a latency distribution in milliseconds."""

    mean_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    max_ms: float

    def to_dict(self) -> dict[str, float]:
        return {
            "mean_ms": round(self.mean_ms, 3),
            "p50_ms": round(self.p50_ms, 3),
            "p95_ms": round(self.p95_ms, 3),
            "p99_ms": round(self.p99_ms, 3),
            "max_ms": round(self.max_ms, 3),
        }


@dataclass(frozen=True)
class RequestMetrics:
    """Per-request timing breakdown produced by the simulator."""

    request_id: str
    arrival_time_ms: float
    admit_time_ms: float
    first_token_time_ms: float
    completion_time_ms: float
    queue_wait_ms: float
    ttft_ms: float
    tpot_ms: float
    e2e_latency_ms: float
    prompt_tokens: int
    output_tokens: int

    def to_dict(self) -> dict[str, object]:
        return {
            "request_id": self.request_id,
            "arrival_time_ms": round(self.arrival_time_ms, 3),
            "admit_time_ms": round(self.admit_time_ms, 3),
            "first_token_time_ms": round(self.first_token_time_ms, 3),
            "completion_time_ms": round(self.completion_time_ms, 3),
            "queue_wait_ms": round(self.queue_wait_ms, 3),
            "ttft_ms": round(self.ttft_ms, 3),
            "tpot_ms": round(self.tpot_ms, 3),
            "e2e_latency_ms": round(self.e2e_latency_ms, 3),
            "prompt_tokens": self.prompt_tokens,
            "output_tokens": self.output_tokens,
        }


@dataclass(frozen=True)
class SimulationResult:
    """Aggregated continuous-batching simulation metrics and SLO verdict."""

    total_requests: int
    total_prompt_tokens: int
    total_output_tokens: int
    total_steps: int
    makespan_ms: float
    throughput_req_per_s: float
    output_tokens_per_s: float
    total_tokens_per_s: float
    avg_batch_size: float
    avg_token_budget_utilization: float
    ttft: LatencyStats
    tpot: LatencyStats
    e2e_latency: LatencyStats
    queue_wait: LatencyStats
    slo_passed: bool | None = None
    slo_violations: list[str] = field(default_factory=list)
    requests: list[RequestMetrics] = field(default_factory=list)

    def to_dict(self, include_requests: bool = False) -> dict[str, object]:
        payload: dict[str, object] = {
            "total_requests": self.total_requests,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_output_tokens": self.total_output_tokens,
            "total_steps": self.total_steps,
            "makespan_ms": round(self.makespan_ms, 3),
            "throughput_req_per_s": round(self.throughput_req_per_s, 3),
            "output_tokens_per_s": round(self.output_tokens_per_s, 3),
            "total_tokens_per_s": round(self.total_tokens_per_s, 3),
            "avg_batch_size": round(self.avg_batch_size, 3),
            "avg_token_budget_utilization": round(self.avg_token_budget_utilization, 4),
            "ttft": self.ttft.to_dict(),
            "tpot": self.tpot.to_dict(),
            "e2e_latency": self.e2e_latency.to_dict(),
            "queue_wait": self.queue_wait.to_dict(),
            "slo_passed": self.slo_passed,
            "slo_violations": list(self.slo_violations),
        }
        if include_requests:
            payload["requests"] = [r.to_dict() for r in self.requests]
        return payload


@dataclass(frozen=True)
class LoadSweepPoint:
    """Single arrival-rate measurement in a load sweep."""

    arrival_rate_rps: float
    throughput_req_per_s: float
    output_tokens_per_s: float
    ttft_p95_ms: float
    tpot_p95_ms: float
    e2e_p95_ms: float
    avg_batch_size: float
    slo_passed: bool | None
    slo_violations: list[str]

    def to_dict(self) -> dict[str, object]:
        data = asdict(self)
        for key in (
            "arrival_rate_rps",
            "throughput_req_per_s",
            "output_tokens_per_s",
            "ttft_p95_ms",
            "tpot_p95_ms",
            "e2e_p95_ms",
            "avg_batch_size",
        ):
            data[key] = round(float(data[key]), 3)
        return data


@dataclass
class _ActiveSequence:
    request: InferenceRequest
    admit_time_ms: float
    prefill_done: int = 0
    output_generated: int = 0
    first_token_time_ms: float | None = None
    completion_time_ms: float | None = None

    @property
    def is_prefill_complete(self) -> bool:
        return self.prefill_done >= self.request.prompt_tokens

    @property
    def active_kv_tokens(self) -> int:
        return self.prefill_done + self.output_generated

    @property
    def reserved_kv_tokens(self) -> int:
        return self.request.prompt_tokens + self.request.output_tokens


def percentile(values: Sequence[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0 <= pct <= 100)."""
    if not values:
        return 0.0
    if pct < 0.0 or pct > 100.0:
        raise ValueError("pct must be between 0 and 100")
    ordered = sorted(values)
    if len(ordered) == 1:
        return float(ordered[0])
    rank = (pct / 100.0) * (len(ordered) - 1)
    low = int(math.floor(rank))
    high = int(math.ceil(rank))
    if low == high:
        return float(ordered[low])
    weight = rank - low
    return float(ordered[low] * (1.0 - weight) + ordered[high] * weight)


def _summarize_latencies(values: Sequence[float]) -> LatencyStats:
    if not values:
        return LatencyStats(0.0, 0.0, 0.0, 0.0, 0.0)
    return LatencyStats(
        mean_ms=sum(values) / len(values),
        p50_ms=percentile(values, 50.0),
        p95_ms=percentile(values, 95.0),
        p99_ms=percentile(values, 99.0),
        max_ms=max(values),
    )


def _queue_sort_key(req: InferenceRequest, policy: str) -> tuple[object, ...]:
    if policy == "priority":
        return (req.priority, req.arrival_time_ms, req.request_id)
    if policy == "sjf":
        return (req.prompt_tokens, req.arrival_time_ms, req.request_id)
    return (req.arrival_time_ms, req.request_id)


def simulate_continuous_batching(
    requests: Iterable[InferenceRequest],
    config: BatchEngineConfig | None = None,
    slo: SLOTargets | None = None,
) -> SimulationResult:
    """Run a discrete-event continuous-batching simulation over incoming requests."""
    cfg = config or BatchEngineConfig()
    req_list = list(requests)
    if not req_list:
        raise ValueError("requests must contain at least one InferenceRequest")

    seen_ids: set[str] = set()
    for req in req_list:
        if req.request_id in seen_ids:
            raise ValueError(f"duplicate request_id: {req.request_id!r}")
        seen_ids.add(req.request_id)
        peak_kv = req.prompt_tokens + req.output_tokens
        if peak_kv > cfg.kv_cache_capacity_tokens:
            raise ValueError(
                f"request {req.request_id!r} requires {peak_kv} KV tokens, "
                f"exceeding kv_cache_capacity_tokens={cfg.kv_cache_capacity_tokens}"
            )
        if not cfg.chunked_prefill and req.prompt_tokens > cfg.max_tokens_per_step:
            raise ValueError(
                f"request {req.request_id!r} has {req.prompt_tokens} prompt tokens, "
                f"exceeding max_tokens_per_step={cfg.max_tokens_per_step} with chunked_prefill=False"
            )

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

        # Build one continuous-batching forward step.
        token_budget = cfg.max_tokens_per_step
        decode_seqs: list[_ActiveSequence] = []
        prefill_allocs: list[tuple[_ActiveSequence, int]] = []

        # Prioritize active decode sequences (1 token each) to keep TPOT bounded.
        for seq in active:
            if seq.is_prefill_complete and token_budget >= 1:
                decode_seqs.append(seq)
                token_budget -= 1

        # Allocate remaining token budget to prefill sequences.
        for seq in active:
            if seq.is_prefill_complete:
                continue
            remaining_prompt = seq.request.prompt_tokens - seq.prefill_done
            if cfg.chunked_prefill:
                if token_budget <= 0:
                    break
                chunk = min(remaining_prompt, token_budget)
                prefill_allocs.append((seq, chunk))
                token_budget -= chunk
            else:
                if token_budget >= remaining_prompt:
                    prefill_allocs.append((seq, remaining_prompt))
                    token_budget -= remaining_prompt

        prefill_tokens_step = sum(chunk for _, chunk in prefill_allocs)
        decode_tokens_step = len(decode_seqs)
        tokens_processed = prefill_tokens_step + decode_tokens_step
        active_kv_tokens = sum(seq.active_kv_tokens for seq in active) + prefill_tokens_step

        step_ms = (
            cfg.base_step_overhead_ms
            + prefill_tokens_step * cfg.ms_per_prefill_token
            + decode_tokens_step * cfg.ms_per_decode_token
            + (active_kv_tokens / 1000.0) * cfg.kv_read_ms_per_1k_tokens
        )

        now_ms += step_ms
        total_steps += 1
        sum_batch_sizes += len(decode_seqs) + len(prefill_allocs)
        sum_token_utilization += tokens_processed / cfg.max_tokens_per_step

        # Apply state updates at step completion.
        for seq in decode_seqs:
            seq.output_generated += 1

        for seq, chunk in prefill_allocs:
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
                if seq.request.output_tokens > 1:
                    tpot_ms = (now_ms - first_ms) / (seq.request.output_tokens - 1)
                else:
                    tpot_ms = 0.0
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
    tpot_values = [m.tpot_ms for m in completed if m.output_tokens > 1]
    tpot_stats = _summarize_latencies(tpot_values)
    e2e_stats = _summarize_latencies([m.e2e_latency_ms for m in completed])
    queue_stats = _summarize_latencies([m.queue_wait_ms for m in completed])

    slo_passed: bool | None = None
    slo_violations: list[str] = []
    if slo is not None:
        if ttft_stats.p95_ms > slo.ttft_p95_ms:
            slo_violations.append(
                f"ttft_p95_ms={ttft_stats.p95_ms:.2f} > target={slo.ttft_p95_ms:.2f}"
            )
        if tpot_stats.p95_ms > slo.tpot_p95_ms:
            slo_violations.append(
                f"tpot_p95_ms={tpot_stats.p95_ms:.2f} > target={slo.tpot_p95_ms:.2f}"
            )
        if e2e_stats.p95_ms > slo.e2e_p95_ms:
            slo_violations.append(
                f"e2e_p95_ms={e2e_stats.p95_ms:.2f} > target={slo.e2e_p95_ms:.2f}"
            )
        slo_passed = len(slo_violations) == 0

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


def generate_poisson_workload(
    num_requests: int,
    arrival_rate_rps: float,
    prompt_tokens_range: tuple[int, int] = (128, 768),
    output_tokens_range: tuple[int, int] = (32, 160),
    seed: int = 42,
) -> list[InferenceRequest]:
    """Generate a deterministic Poisson-arrival synthetic inference workload."""
    if num_requests < 1:
        raise ValueError("num_requests must be >= 1")
    if arrival_rate_rps <= 0.0 or not math.isfinite(arrival_rate_rps):
        raise ValueError("arrival_rate_rps must be a finite number > 0")
    p_min, p_max = prompt_tokens_range
    o_min, o_max = output_tokens_range
    if p_min < 1 or p_max < p_min:
        raise ValueError("prompt_tokens_range must satisfy 1 <= min <= max")
    if o_min < 1 or o_max < o_min:
        raise ValueError("output_tokens_range must satisfy 1 <= min <= max")

    rng = random.Random(seed)
    t_ms = 0.0
    workload: list[InferenceRequest] = []
    for i in range(num_requests):
        if i > 0:
            inter_arrival_s = rng.expovariate(arrival_rate_rps)
            t_ms += inter_arrival_s * 1000.0
        workload.append(
            InferenceRequest(
                request_id=f"req-{i + 1:04d}",
                arrival_time_ms=t_ms,
                prompt_tokens=rng.randint(p_min, p_max),
                output_tokens=rng.randint(o_min, o_max),
                priority=rng.randint(0, 2),
            )
        )
    return workload


def run_load_sweep(
    arrival_rates_rps: Sequence[float],
    num_requests: int = 80,
    config: BatchEngineConfig | None = None,
    slo: SLOTargets | None = None,
    prompt_tokens_range: tuple[int, int] = (128, 768),
    output_tokens_range: tuple[int, int] = (32, 160),
    seed: int = 42,
) -> list[LoadSweepPoint]:
    """Evaluate engine latency and throughput across increasing arrival rates."""
    if not arrival_rates_rps:
        raise ValueError("arrival_rates_rps must be non-empty")

    points: list[LoadSweepPoint] = []
    for rate in arrival_rates_rps:
        workload = generate_poisson_workload(
            num_requests=num_requests,
            arrival_rate_rps=rate,
            prompt_tokens_range=prompt_tokens_range,
            output_tokens_range=output_tokens_range,
            seed=seed,
        )
        result = simulate_continuous_batching(workload, config=config, slo=slo)
        points.append(
            LoadSweepPoint(
                arrival_rate_rps=rate,
                throughput_req_per_s=result.throughput_req_per_s,
                output_tokens_per_s=result.output_tokens_per_s,
                ttft_p95_ms=result.ttft.p95_ms,
                tpot_p95_ms=result.tpot.p95_ms,
                e2e_p95_ms=result.e2e_latency.p95_ms,
                avg_batch_size=result.avg_batch_size,
                slo_passed=result.slo_passed,
                slo_violations=list(result.slo_violations),
            )
        )
    return points
