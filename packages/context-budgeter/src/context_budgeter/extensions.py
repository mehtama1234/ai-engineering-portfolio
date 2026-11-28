"""Production extensions: calibrated token estimation, priority-queue eviction,
prefix-cache-preserving layout, overflow telemetry, and deterministic benchmarks.
"""

from __future__ import annotations

import hashlib
import heapq
import math
import time
from dataclasses import dataclass
from typing import Any, Sequence

from .core import (
    SECTION_ORDER,
    VALID_SECTIONS,
    AllocationReport,
    BudgetConfig,
    BudgetError,
    BudgetOverflowError,
    ContextItem,
    DroppedItem,
    PackedItem,
    SectionKind,
    SectionQuota,
    _normalize_dedup_key,
    estimate_tokens,
)


@dataclass(frozen=True)
class CalibrationSample:
    """Observed ground-truth token count for calibrating the heuristic estimator."""

    text: str
    actual_tokens: int


@dataclass(frozen=True)
class CalibratedTokenEstimator:
    """Linearly calibrated token estimator with configurable safety headroom.

    Wraps :func:`estimate_tokens` with a fitted ``scale`` and ``bias`` plus a
    conservative ``safety_margin`` so packed prompts do not exceed model BPE
    limits when exact tokenizer bindings are unavailable.
    """

    scale: float = 1.0
    bias: float = 0.0
    safety_margin: float = 0.05
    sample_count: int = 0
    mae: float = 0.0
    max_underestimate: int = 0

    def __post_init__(self) -> None:
        if self.scale <= 0:
            raise BudgetError("estimator scale must be > 0")
        if self.safety_margin < 0:
            raise BudgetError("estimator safety_margin must be >= 0")

    @classmethod
    def fit(
        cls,
        samples: Sequence[CalibrationSample],
        *,
        safety_margin: float = 0.05,
        min_scale: float = 0.25,
        max_scale: float = 4.0,
    ) -> CalibratedTokenEstimator:
        """Fit scale and bias against ground-truth token counts via OLS."""
        if not samples:
            raise BudgetError("calibration requires at least one sample")
        if safety_margin < 0:
            raise BudgetError("safety_margin must be >= 0")

        xs: list[float] = []
        ys: list[float] = []
        for sample in samples:
            if sample.actual_tokens < 0:
                raise BudgetError("actual_tokens must be >= 0")
            xs.append(float(estimate_tokens(sample.text)))
            ys.append(float(sample.actual_tokens))

        n = len(xs)
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        var_x = sum((x - mean_x) ** 2 for x in xs)

        if var_x > 1e-9:
            cov_xy = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
            raw_scale = cov_xy / var_x
            scale = min(max_scale, max(min_scale, raw_scale))
            bias = mean_y - scale * mean_x
        else:
            sum_x = sum(xs)
            sum_y = sum(ys)
            ratio = (sum_y / sum_x) if sum_x > 0 else 1.0
            scale = min(max_scale, max(min_scale, ratio))
            bias = 0.0

        # Compute residual diagnostics against the fitted (pre-margin) estimator.
        abs_errors: list[float] = []
        max_under = 0
        for sample, raw_x in zip(samples, xs):
            if not sample.text:
                pred = 0
            else:
                pred = max(1, math.ceil((raw_x * scale + bias) * (1.0 + safety_margin)))
            abs_errors.append(abs(pred - sample.actual_tokens))
            if sample.actual_tokens > pred:
                max_under = max(max_under, sample.actual_tokens - pred)

        mae = round(sum(abs_errors) / n, 4)
        return cls(
            scale=round(scale, 6),
            bias=round(bias, 6),
            safety_margin=safety_margin,
            sample_count=n,
            mae=mae,
            max_underestimate=max_under,
        )

    def estimate(self, text: str, *, overhead: int = 0) -> int:
        """Estimate token count for ``text`` using calibrated parameters."""
        if overhead < 0:
            raise BudgetError("overhead must be >= 0")
        if not text:
            return overhead
        raw = estimate_tokens(text)
        calibrated = (raw * self.scale + self.bias) * (1.0 + self.safety_margin)
        return max(1, math.ceil(calibrated)) + overhead

    def truncate(self, text: str, max_tokens: int, *, suffix: str = "...") -> str:
        """Truncate ``text`` on word/character boundaries under calibrated counts."""
        if max_tokens <= 0:
            return ""
        if self.estimate(text) <= max_tokens:
            return text

        suffix_tokens = self.estimate(suffix) if suffix else 0
        if max_tokens <= suffix_tokens:
            return suffix[:max_tokens] if suffix else ""

        words = text.split()
        if not words:
            return ""

        # Binary search the largest prefix of words that fits max_tokens with suffix.
        lo, hi = 1, len(words)
        best_count = 0
        while lo <= hi:
            mid = (lo + hi) // 2
            candidate = f"{' '.join(words[:mid])}{suffix}"
            if self.estimate(candidate) <= max_tokens:
                best_count = mid
                lo = mid + 1
            else:
                hi = mid - 1

        if best_count > 0:
            return f"{' '.join(words[:best_count])}{suffix}"

        # Fall back to binary-searching characters of the first word.
        first = words[0]
        lo_c, hi_c = 1, len(first)
        best_chars = ""
        while lo_c <= hi_c:
            mid_c = (lo_c + hi_c) // 2
            candidate = f"{first[:mid_c]}{suffix}"
            if self.estimate(candidate) <= max_tokens:
                best_chars = candidate
                lo_c = mid_c + 1
            else:
                hi_c = mid_c - 1
        return best_chars

    def to_dict(self) -> dict[str, Any]:
        return {
            "scale": self.scale,
            "bias": self.bias,
            "safety_margin": self.safety_margin,
            "sample_count": self.sample_count,
            "mae": self.mae,
            "max_underestimate": self.max_underestimate,
        }


@dataclass(frozen=True)
class EvictionEvent:
    """Single eviction or rejection event recorded during budget enforcement."""

    item_id: str
    section: SectionKind
    tokens_freed: int
    priority: float
    recency: float
    reason: str
    eviction_order: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "section": self.section,
            "tokens_freed": self.tokens_freed,
            "priority": self.priority,
            "recency": self.recency,
            "reason": self.reason,
            "eviction_order": self.eviction_order,
        }


@dataclass(frozen=True)
class OverflowTelemetry:
    """Structured telemetry describing budget pressure, evictions, and prefix caching."""

    candidate_tokens: int
    overflow_tokens: int
    evicted_count: int
    evicted_tokens: int
    truncated_count: int
    tokens_saved_by_truncation: int
    pinned_prefix_tokens: int
    pinned_prefix_items: int
    prefix_cache_hash: str
    prefix_preserved: bool
    evictions_by_section: dict[str, int]
    evictions_by_reason: dict[str, int]
    pressure_ratio: float
    events: list[EvictionEvent]

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_tokens": self.candidate_tokens,
            "overflow_tokens": self.overflow_tokens,
            "evicted_count": self.evicted_count,
            "evicted_tokens": self.evicted_tokens,
            "truncated_count": self.truncated_count,
            "tokens_saved_by_truncation": self.tokens_saved_by_truncation,
            "pinned_prefix_tokens": self.pinned_prefix_tokens,
            "pinned_prefix_items": self.pinned_prefix_items,
            "prefix_cache_hash": self.prefix_cache_hash,
            "prefix_preserved": self.prefix_preserved,
            "evictions_by_section": dict(self.evictions_by_section),
            "evictions_by_reason": dict(self.evictions_by_reason),
            "pressure_ratio": self.pressure_ratio,
            "events": [e.to_dict() for e in self.events],
        }


@dataclass(frozen=True)
class PrefixCachePlan:
    """Combined allocation report, prefix-cache receipt, and overflow telemetry."""

    report: AllocationReport
    telemetry: OverflowTelemetry
    pinned_prefix_ids: list[str]
    prefix_cache_hash: str
    estimator: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "report": self.report.to_dict(),
            "telemetry": self.telemetry.to_dict(),
            "pinned_prefix_ids": list(self.pinned_prefix_ids),
            "prefix_cache_hash": self.prefix_cache_hash,
            "estimator": dict(self.estimator),
        }


@dataclass
class _ActiveItem:
    item: ContextItem
    index: int
    content: str
    content_tokens: int
    original_tokens: int
    effective_tokens: int
    truncated: bool
    pinned_prefix: bool
    version: int = 0
    evicted: bool = False


def _is_pinned_prefix(item: ContextItem, *, pin_static_system_prefix: bool) -> bool:
    if item.metadata.get("cache_pin") is True:
        return True
    if not pin_static_system_prefix:
        return False
    if item.section != "system":
        return False
    # System items are treated as static prefix unless explicitly marked dynamic.
    if item.metadata.get("static_prefix") is False or item.metadata.get("dynamic") is True:
        return False
    return True


def _compute_prefix_hash(pinned_items: Sequence[_ActiveItem]) -> str:
    hasher = hashlib.sha256()
    for entry in pinned_items:
        hasher.update(entry.item.item_id.encode("utf-8"))
        hasher.update(b"\x1f")
        hasher.update(entry.content.encode("utf-8"))
        hasher.update(b"\x1e")
    return hasher.hexdigest()[:16]


def _eviction_key(entry: _ActiveItem, *, floor_protected: bool) -> tuple[Any, ...]:
    """Min-heap key: smallest key is evicted FIRST.

    Ordering:
    1. Non-protected items before section-floor-protected items.
    2. Lower utility density (or older recency for history) first.
    3. Lower raw priority first.
    4. Larger token footprint first (frees more space per eviction).
    5. Deterministic tie-break on item_id.
    """
    density = entry.item.priority / max(entry.effective_tokens, 1)
    if entry.item.section == "history":
        return (
            1 if floor_protected else 0,
            entry.item.recency,
            entry.item.priority,
            -entry.effective_tokens,
            entry.item.item_id,
        )
    return (
        1 if floor_protected else 0,
        density,
        entry.item.priority,
        entry.item.recency,
        -entry.effective_tokens,
        entry.item.item_id,
    )


class PriorityQueueBudgeter:
    """Context-window allocator using min-heap eviction and prefix-cache pinning.

    Guarantees:
    - Pinned static system prefix items are placed contiguously at indices ``0..k-1``
      in stable prefix order (preserving KV-cache hits across turns).
    - Token counts are resolved via a :class:`CalibratedTokenEstimator` (unless
      explicit ``item.tokens`` is provided).
    - Section ceilings (``max_items``, ``max_tokens``) and global window limits are
      enforced by popping lowest-utility items from a ``heapq`` priority queue,
      applying in-place bounded truncation when eligible.
    - Full :class:`OverflowTelemetry` is emitted on every run.
    """

    def __init__(
        self,
        estimator: CalibratedTokenEstimator | None = None,
        *,
        pin_static_system_prefix: bool = True,
    ) -> None:
        self.estimator = estimator or CalibratedTokenEstimator(scale=1.0, bias=0.0, safety_margin=0.0)
        self.pin_static_system_prefix = pin_static_system_prefix

    def allocate(
        self,
        items: Sequence[ContextItem],
        config: BudgetConfig,
    ) -> PrefixCachePlan:
        """Pack items with prefix-cache preservation and min-heap eviction."""
        config.validate()

        seen_ids: set[str] = set()
        resolved: list[_ActiveItem] = []
        for idx, item in enumerate(items):
            item.validate()
            if item.item_id in seen_ids:
                raise BudgetError(f"duplicate item_id: {item.item_id!r}")
            seen_ids.add(item.item_id)
            content_tokens = (
                item.tokens if item.tokens is not None else self.estimator.estimate(item.content)
            )
            effective_tokens = content_tokens + config.per_item_overhead
            resolved.append(
                _ActiveItem(
                    item=item,
                    index=idx,
                    content=item.content,
                    content_tokens=content_tokens,
                    original_tokens=content_tokens,
                    effective_tokens=effective_tokens,
                    truncated=False,
                    pinned_prefix=_is_pinned_prefix(
                        item, pin_static_system_prefix=self.pin_static_system_prefix
                    ),
                )
            )

        dropped: list[DroppedItem] = []
        warnings: list[str] = []
        events: list[EvictionEvent] = []
        evictions_by_section: dict[str, int] = {sec: 0 for sec in VALID_SECTIONS}
        evictions_by_reason: dict[str, int] = {}
        eviction_seq = 0
        tokens_saved_by_truncation = 0

        def record_eviction(entry: _ActiveItem, reason: str, *, dropped_reason: str | None = None) -> None:
            nonlocal eviction_seq
            eviction_seq += 1
            entry.evicted = True
            evictions_by_section[entry.item.section] += 1
            evictions_by_reason[reason] = evictions_by_reason.get(reason, 0) + 1
            events.append(
                EvictionEvent(
                    item_id=entry.item.item_id,
                    section=entry.item.section,
                    tokens_freed=entry.effective_tokens,
                    priority=entry.item.priority,
                    recency=entry.item.recency,
                    reason=reason,
                    eviction_order=eviction_seq,
                )
            )
            dropped.append(
                DroppedItem(
                    item_id=entry.item.item_id,
                    section=entry.item.section,
                    tokens=entry.effective_tokens,
                    reason=dropped_reason or reason,
                )
            )

        # Step 1: Deduplication
        if config.deduplicate:
            groups: dict[str, list[_ActiveItem]] = {}
            passthrough: list[_ActiveItem] = []
            for entry in resolved:
                dkey = _normalize_dedup_key(entry.item)
                if dkey is None:
                    passthrough.append(entry)
                else:
                    groups.setdefault(dkey, []).append(entry)

            deduped: list[_ActiveItem] = list(passthrough)
            for group in groups.values():
                if len(group) == 1:
                    deduped.append(group[0])
                    continue
                group.sort(
                    key=lambda e: (
                        not e.pinned_prefix,
                        not e.item.required,
                        -e.item.priority,
                        -e.item.recency,
                        e.index,
                    )
                )
                deduped.append(group[0])
                for dup in group[1:]:
                    record_eviction(dup, "duplicate")
            resolved = deduped

        available = config.available_budget
        candidate_tokens = sum(e.effective_tokens for e in resolved)
        overflow_tokens = max(0, candidate_tokens - available)

        # Partition into pinned prefix, required non-pinned, and evictable optional items.
        pinned_entries = [e for e in resolved if e.pinned_prefix]
        pinned_entries.sort(
            key=lambda e: (
                int(e.item.metadata.get("prefix_order", e.index)),
                e.index,
                e.item.item_id,
            )
        )
        required_entries = [e for e in resolved if not e.pinned_prefix and e.item.required]
        required_entries.sort(
            key=lambda e: (
                SECTION_ORDER[e.item.section],
                -e.item.priority,
                -e.item.recency,
                e.index,
            )
        )
        optional_entries = [e for e in resolved if not e.pinned_prefix and not e.item.required]

        # Validate pinned + required items against available budget and section quotas.
        active: list[_ActiveItem] = []
        section_tokens: dict[str, int] = {sec: 0 for sec in VALID_SECTIONS}
        section_counts: dict[str, int] = {sec: 0 for sec in VALID_SECTIONS}
        used_tokens = 0
        prefix_preserved = True

        def try_admit_mandatory(entry: _ActiveItem, *, is_prefix: bool) -> bool:
            nonlocal used_tokens, tokens_saved_by_truncation, prefix_preserved
            sec = entry.item.section
            quota = config.quotas.get(sec)
            if quota is not None and quota.max_items is not None and section_counts[sec] >= quota.max_items:
                fail_reason = "section_item_limit"
            else:
                rem_global = available - used_tokens
                rem_sec = (
                    None
                    if quota is None or quota.max_tokens is None
                    else max(0, quota.max_tokens - section_tokens[sec])
                )
                allowed = rem_global if rem_sec is None else min(rem_global, rem_sec)
                if entry.effective_tokens <= allowed:
                    used_tokens += entry.effective_tokens
                    section_tokens[sec] += entry.effective_tokens
                    section_counts[sec] += 1
                    active.append(entry)
                    return True
                # Only allow truncating non-prefix required items (never mutate pinned prefix).
                if not is_prefix and entry.item.truncatable:
                    max_content = allowed - config.per_item_overhead
                    floor_content = max(1, entry.item.min_tokens)
                    if max_content >= floor_content:
                        trimmed = self.estimator.truncate(entry.content, max_content)
                        trimmed_tokens = self.estimator.estimate(trimmed) if trimmed else 0
                        if trimmed and trimmed_tokens <= max_content:
                            saved = entry.content_tokens - trimmed_tokens
                            tokens_saved_by_truncation += max(0, saved)
                            entry.content = trimmed
                            entry.content_tokens = trimmed_tokens
                            entry.effective_tokens = trimmed_tokens + config.per_item_overhead
                            entry.truncated = True
                            used_tokens += entry.effective_tokens
                            section_tokens[sec] += entry.effective_tokens
                            section_counts[sec] += 1
                            active.append(entry)
                            return True
                fail_reason = (
                    "section_quota_exceeded"
                    if rem_sec is not None and rem_sec < entry.effective_tokens and rem_global >= entry.effective_tokens
                    else ("prefix_overflow" if is_prefix else "window_limit_exceeded")
                )

            if is_prefix:
                prefix_preserved = False
            if config.strict_required and (entry.item.required or is_prefix):
                raise BudgetOverflowError(
                    f"mandatory item {entry.item.item_id!r} ({entry.effective_tokens} tokens) "
                    f"could not fit ({fail_reason}); remaining={available - used_tokens}"
                )
            warnings.append(
                f"mandatory item {entry.item.item_id!r} dropped due to {fail_reason}"
            )
            record_eviction(
                entry,
                "prefix_overflow" if is_prefix else "required_overflow",
                dropped_reason="prefix_overflow" if is_prefix else "required_overflow",
            )
            return False

        for entry in pinned_entries:
            try_admit_mandatory(entry, is_prefix=True)
        for entry in required_entries:
            try_admit_mandatory(entry, is_prefix=False)

        # Admit all optional candidates, then enforce section ceilings & global window via min-heap eviction.
        evictable: list[_ActiveItem] = []
        for entry in optional_entries:
            sec = entry.item.section
            used_tokens += entry.effective_tokens
            section_tokens[sec] += entry.effective_tokens
            section_counts[sec] += 1
            active.append(entry)
            evictable.append(entry)

        def try_truncate_in_place(entry: _ActiveItem, deficit: int) -> int:
            """Shrink a truncatable item to recover up to ``deficit`` tokens."""
            nonlocal used_tokens, tokens_saved_by_truncation
            if not entry.item.truncatable or deficit <= 0:
                return 0
            target_content = entry.content_tokens - deficit
            floor_content = max(1, entry.item.min_tokens)
            if target_content < floor_content:
                target_content = floor_content
            if target_content >= entry.content_tokens:
                return 0
            trimmed = self.estimator.truncate(entry.content, target_content)
            if not trimmed:
                return 0
            new_content_tokens = self.estimator.estimate(trimmed)
            if new_content_tokens >= entry.content_tokens or new_content_tokens < floor_content:
                return 0
            freed = entry.content_tokens - new_content_tokens
            entry.content = trimmed
            entry.content_tokens = new_content_tokens
            entry.effective_tokens = new_content_tokens + config.per_item_overhead
            entry.truncated = True
            entry.version += 1
            used_tokens -= freed
            section_tokens[entry.item.section] -= freed
            tokens_saved_by_truncation += freed
            return freed

        # Step 2: Per-section max_items and max_tokens enforcement via section min-heaps.
        for sec in VALID_SECTIONS:
            quota = config.quotas.get(sec)
            if quota is None:
                continue
            sec_heap: list[tuple[Any, ...]] = []
            for entry in evictable:
                if entry.evicted or entry.item.section != sec:
                    continue
                heapq.heappush(sec_heap, (*_eviction_key(entry, floor_protected=False), entry.version, entry.index, entry))

            # Enforce max_items first.
            if quota.max_items is not None:
                while section_counts[sec] > quota.max_items and sec_heap:
                    *_, ver, _, entry = heapq.heappop(sec_heap)
                    if entry.evicted or entry.version != ver:
                        continue
                    used_tokens -= entry.effective_tokens
                    section_tokens[sec] -= entry.effective_tokens
                    section_counts[sec] -= 1
                    record_eviction(entry, "section_item_limit")

            # Enforce max_tokens next (with in-place truncation option).
            if quota.max_tokens is not None:
                while section_tokens[sec] > quota.max_tokens and sec_heap:
                    *_, ver, _, entry = heapq.heappop(sec_heap)
                    if entry.evicted or entry.version != ver:
                        continue
                    deficit = section_tokens[sec] - quota.max_tokens
                    freed = try_truncate_in_place(entry, deficit)
                    if freed > 0 and section_tokens[sec] <= quota.max_tokens:
                        heapq.heappush(
                            sec_heap,
                            (*_eviction_key(entry, floor_protected=False), entry.version, entry.index, entry),
                        )
                        continue
                    if freed > 0:
                        # Still over section quota after max truncation -> evict.
                        pass
                    used_tokens -= entry.effective_tokens
                    section_tokens[sec] -= entry.effective_tokens
                    section_counts[sec] -= 1
                    record_eviction(entry, "section_quota_exceeded")

        # Step 3: Global window enforcement via priority-queue eviction.
        # Protect items needed to maintain each section's min_tokens floor until
        # all unprotected items have been evicted.
        def section_floor_protected(entry: _ActiveItem) -> bool:
            quota = config.quotas.get(entry.item.section)
            if quota is None or quota.min_tokens <= 0:
                return False
            return (section_tokens[entry.item.section] - entry.effective_tokens) < quota.min_tokens

        global_heap: list[tuple[Any, ...]] = []
        for entry in evictable:
            if entry.evicted:
                continue
            prot = section_floor_protected(entry)
            heapq.heappush(global_heap, (*_eviction_key(entry, floor_protected=prot), entry.version, entry.index, entry))

        while used_tokens > available and global_heap:
            popped = heapq.heappop(global_heap)
            was_protected = bool(popped[0])
            ver = popped[-3]
            entry: _ActiveItem = popped[-1]
            if entry.evicted or entry.version != ver:
                continue

            # Lazy re-check of floor protection status as section_tokens changes.
            now_protected = section_floor_protected(entry)
            if not was_protected and now_protected:
                entry.version += 1
                heapq.heappush(
                    global_heap,
                    (*_eviction_key(entry, floor_protected=True), entry.version, entry.index, entry),
                )
                continue

            deficit = used_tokens - available
            freed = try_truncate_in_place(entry, deficit)
            if freed > 0 and used_tokens <= available:
                # Truncation resolved the global deficit; keep item in active set.
                break

            used_tokens -= entry.effective_tokens
            section_tokens[entry.item.section] -= entry.effective_tokens
            section_counts[entry.item.section] -= 1
            record_eviction(entry, "pq_eviction", dropped_reason="window_limit_exceeded")

        # Step 4: Prefix-cache-preserving layout assembly.
        # Pinned static prefix items ALWAYS appear first in stable prefix order,
        # followed by remaining packed items in canonical section order.
        surviving = [e for e in active if not e.evicted]
        surviving_pinned = [e for e in surviving if e.pinned_prefix]
        surviving_pinned.sort(
            key=lambda e: (
                int(e.item.metadata.get("prefix_order", e.index)),
                e.index,
                e.item.item_id,
            )
        )
        surviving_dynamic = [e for e in surviving if not e.pinned_prefix]

        def dynamic_assembly_key(entry: _ActiveItem) -> tuple[Any, ...]:
            sec_rank = SECTION_ORDER[entry.item.section]
            if entry.item.section == "history":
                rec_key = entry.item.recency if config.history_order == "chronological" else -entry.item.recency
                return (sec_rank, rec_key, entry.index)
            return (sec_rank, -entry.item.priority, entry.index)

        surviving_dynamic.sort(key=dynamic_assembly_key)
        ordered_entries = [*surviving_pinned, *surviving_dynamic]

        packed_items: list[PackedItem] = []
        for entry in ordered_entries:
            if entry.pinned_prefix:
                reason = "pinned_prefix"
            elif entry.item.required:
                reason = "required_truncated" if entry.truncated else "required"
            else:
                reason = "optional_truncated" if entry.truncated else "optional"
            packed_items.append(
                PackedItem(
                    item_id=entry.item.item_id,
                    section=entry.item.section,
                    content=entry.content,
                    tokens=entry.effective_tokens,
                    content_tokens=entry.content_tokens,
                    original_tokens=entry.original_tokens,
                    truncated=entry.truncated,
                    priority=entry.item.priority,
                    recency=entry.item.recency,
                    reason=reason,
                )
            )

        dropped.sort(key=lambda d: (SECTION_ORDER[d.section], d.item_id))
        remaining = available - used_tokens
        utilization = round(used_tokens / available, 4) if available > 0 else 0.0

        report = AllocationReport(
            window_limit=config.window_limit,
            reserve_output=config.reserve_output,
            framing_overhead=config.framing_overhead,
            available_budget=available,
            used_tokens=used_tokens,
            remaining_tokens=remaining,
            utilization=utilization,
            section_usage=section_tokens,
            packed=packed_items,
            dropped=dropped,
            warnings=warnings,
        )

        prefix_hash = _compute_prefix_hash(surviving_pinned)
        pinned_tokens = sum(e.effective_tokens for e in surviving_pinned)
        truncated_count = sum(1 for e in surviving if e.truncated)
        evicted_tokens = sum(ev.tokens_freed for ev in events)
        pressure_ratio = round(candidate_tokens / available, 4) if available > 0 else 0.0

        telemetry = OverflowTelemetry(
            candidate_tokens=candidate_tokens,
            overflow_tokens=overflow_tokens,
            evicted_count=len(events),
            evicted_tokens=evicted_tokens,
            truncated_count=truncated_count,
            tokens_saved_by_truncation=tokens_saved_by_truncation,
            pinned_prefix_tokens=pinned_tokens,
            pinned_prefix_items=len(surviving_pinned),
            prefix_cache_hash=prefix_hash,
            prefix_preserved=prefix_preserved and all(
                packed_items[i].item_id == surviving_pinned[i].item.item_id
                for i in range(len(surviving_pinned))
            ),
            evictions_by_section=evictions_by_section,
            evictions_by_reason=evictions_by_reason,
            pressure_ratio=pressure_ratio,
            events=events,
        )

        return PrefixCachePlan(
            report=report,
            telemetry=telemetry,
            pinned_prefix_ids=[e.item.item_id for e in surviving_pinned],
            prefix_cache_hash=prefix_hash,
            estimator=self.estimator.to_dict(),
        )


def pack_with_eviction(
    items: Sequence[ContextItem],
    config: BudgetConfig,
    *,
    estimator: CalibratedTokenEstimator | None = None,
    pin_static_system_prefix: bool = True,
) -> PrefixCachePlan:
    """Functional helper for priority-queue eviction with prefix-cache preservation."""
    budgeter = PriorityQueueBudgeter(
        estimator=estimator,
        pin_static_system_prefix=pin_static_system_prefix,
    )
    return budgeter.allocate(items, config)


def run_benchmark(
    *,
    num_items: int = 240,
    rounds: int = 4,
    window_limit: int = 1600,
) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark (<= 200ms) and return JSON receipts."""
    if num_items <= 0 or rounds <= 0 or window_limit <= 0:
        raise BudgetError("benchmark parameters num_items, rounds, and window_limit must be > 0")

    t0 = time.perf_counter()

    # 1. Calibrate estimator on deterministic synthetic samples.
    samples = [
        CalibrationSample("You are a concise production incident response assistant.", 11),
        CalibrationSample("p99_latency_ms=188.4 error_rate=0.042 pool_size=128 region=us-east-1", 24),
        CalibrationSample("Revert connection pool to 64 and drain canary pods for 10 minutes.", 15),
        CalibrationSample("def allocate(items, budget): return sorted(items, key=lambda x: -x.score)", 19),
    ]
    estimator = CalibratedTokenEstimator.fit(samples, safety_margin=0.05)
    budgeter = PriorityQueueBudgeter(estimator=estimator, pin_static_system_prefix=True)

    config = BudgetConfig(
        window_limit=window_limit,
        reserve_output=256,
        framing_overhead=16,
        per_item_overhead=4,
        quotas={
            "system": SectionQuota(min_tokens=40, max_tokens=240),
            "retrieval": SectionQuota(min_tokens=120, max_tokens=640, max_items=24),
            "tool": SectionQuota(min_tokens=0, max_tokens=240, max_items=8),
            "history": SectionQuota(min_tokens=80, max_tokens=420),
        },
        deduplicate=True,
        history_order="chronological",
    )

    static_prefix = [
        ContextItem(
            item_id="sys-policy",
            section="system",
            content="You are a deterministic reliability engineer. Cite evidence ids and exact metrics.",
            priority=10.0,
            required=True,
            metadata={"static_prefix": True, "prefix_order": 0},
        ),
        ContextItem(
            item_id="sys-format",
            section="system",
            content="Respond in structured JSON with fields root_cause, mitigation, and verification.",
            priority=9.0,
            required=True,
            metadata={"static_prefix": True, "prefix_order": 1},
        ),
    ]

    prefix_hashes: list[str] = []
    total_evicted = 0
    total_packed = 0
    total_truncated = 0
    max_utilization = 0.0
    max_pressure = 0.0
    last_plan: PrefixCachePlan | None = None

    for r in range(rounds):
        items: list[ContextItem] = list(static_prefix)
        for i in range(num_items):
            mod = i % 10
            if mod < 5:
                sec: SectionKind = "retrieval"
                # Inject deterministic duplicates every 15 items to exercise dedup + eviction.
                dup_idx = (i // 15) if (i % 15 == 14) else i
                content = (
                    f"Runbook chunk {dup_idx} round {r}: service shard-{dup_idx % 8} "
                    f"observed latency={40 + (dup_idx % 120)}ms retry_budget={dup_idx % 5}."
                )
                items.append(
                    ContextItem(
                        item_id=f"ret-{r}-{i}",
                        section=sec,
                        content=content,
                        priority=round(1.0 + ((i * 7 + r * 3) % 100) / 10.0, 2),
                        truncatable=(i % 3 == 0),
                        min_tokens=8,
                    )
                )
            elif mod < 7:
                items.append(
                    ContextItem(
                        item_id=f"tool-{r}-{i}",
                        section="tool",
                        content=f"kubectl_status shard={i % 6} ready=4/5 restarts={(i + r) % 4} p99={90 + i % 70}ms",
                        priority=round(2.0 + ((i * 5 + r) % 80) / 10.0, 2),
                        truncatable=True,
                        min_tokens=6,
                    )
                )
            else:
                items.append(
                    ContextItem(
                        item_id=f"hist-{r}-{i}",
                        section="history",
                        content=f"Turn {i} (round {r}): Checked pool metrics and verified canary health.",
                        priority=round(1.0 + (i % 5), 2),
                        recency=float(r * num_items + i + 1),
                    )
                )

        plan = budgeter.allocate(items, config)
        last_plan = plan
        prefix_hashes.append(plan.prefix_cache_hash)
        total_evicted += plan.telemetry.evicted_count
        total_packed += len(plan.report.packed)
        total_truncated += plan.telemetry.truncated_count
        max_utilization = max(max_utilization, plan.report.utilization)
        max_pressure = max(max_pressure, plan.telemetry.pressure_ratio)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    total_candidates = (num_items + len(static_prefix)) * rounds
    items_per_sec = round(total_candidates / max(elapsed_ms / 1000.0, 1e-6), 1)

    return {
        "benchmark": "context-budgeter-pq-eviction",
        "rounds": rounds,
        "items_per_round": num_items + len(static_prefix),
        "total_candidates": total_candidates,
        "window_limit": window_limit,
        "elapsed_ms": elapsed_ms,
        "items_per_sec": items_per_sec,
        "prefix_cache_stable": len(set(prefix_hashes)) == 1,
        "prefix_cache_hash": prefix_hashes[0] if prefix_hashes else "",
        "total_packed": total_packed,
        "total_evicted": total_evicted,
        "total_truncated": total_truncated,
        "max_utilization": max_utilization,
        "max_pressure_ratio": max_pressure,
        "estimator": estimator.to_dict(),
        "last_round_section_usage": dict(last_plan.report.section_usage) if last_plan else {},
        "last_round_evictions_by_reason": dict(last_plan.telemetry.evictions_by_reason) if last_plan else {},
    }
