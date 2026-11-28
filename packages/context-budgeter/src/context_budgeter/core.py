"""Core token-budget allocation engine for packing LLM context windows."""

from __future__ import annotations

import hashlib
import math
import re
from dataclasses import dataclass, field
from typing import Any, Literal, Sequence

SectionKind = Literal["system", "retrieval", "tool", "history"]

VALID_SECTIONS: tuple[SectionKind, ...] = ("system", "retrieval", "tool", "history")
SECTION_ORDER: dict[str, int] = {name: idx for idx, name in enumerate(VALID_SECTIONS)}

_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[^\sA-Za-z0-9_]|\n")
_WHITESPACE_RE = re.compile(r"\s+")


class BudgetError(ValueError):
    """Base error raised for invalid budget configuration or item inputs."""


class BudgetOverflowError(BudgetError):
    """Raised when required items cannot fit within the available token budget."""


def estimate_tokens(text: str, *, overhead: int = 0) -> int:
    """Estimate token count deterministically without external tokenizers.

    Uses a subword-aware heuristic:
    - Short words (<= 4 chars) count as 1 token.
    - Longer alphanumeric runs split roughly every 4 characters.
    - Punctuation, symbols, and newlines count as 1 token each.
    - Non-ASCII characters (e.g. CJK or accented scripts) count conservatively.
    """
    if overhead < 0:
        raise BudgetError("overhead must be >= 0")
    if not text:
        return overhead

    count = 0
    for match in _TOKEN_RE.finditer(text):
        piece = match.group(0)
        if piece.isascii() and piece.isalnum():
            count += max(1, math.ceil(len(piece) / 4))
        elif piece.isascii():
            count += 1
        else:
            count += max(1, math.ceil(len(piece.encode("utf-8")) / 2))
    return count + overhead


def truncate_to_tokens(text: str, max_tokens: int, *, suffix: str = "...") -> str:
    """Truncate text on token/word boundaries so its estimate fits max_tokens."""
    if max_tokens <= 0:
        return ""
    if estimate_tokens(text) <= max_tokens:
        return text

    suffix_tokens = estimate_tokens(suffix) if suffix else 0
    if max_tokens <= suffix_tokens:
        return suffix[:max_tokens] if suffix else ""

    target = max_tokens - suffix_tokens
    words = text.split()
    if not words:
        return ""

    kept: list[str] = []
    for word in words:
        candidate = " ".join((*kept, word))
        if estimate_tokens(candidate) <= target:
            kept.append(word)
        else:
            break

    if not kept:
        # Single long token: slice characters down to fit target budget.
        chars = words[0]
        lo, hi = 1, len(chars)
        best = ""
        while lo <= hi:
            mid = (lo + hi) // 2
            cand = chars[:mid]
            if estimate_tokens(cand) <= target:
                best = cand
                lo = mid + 1
            else:
                hi = mid - 1
        return f"{best}{suffix}" if best else ""

    return f"{' '.join(kept)}{suffix}"


@dataclass(frozen=True)
class SectionQuota:
    """Per-section floor and ceiling constraints in tokens and item count."""

    min_tokens: int = 0
    max_tokens: int | None = None
    max_items: int | None = None

    def validate(self, section: str) -> None:
        if self.min_tokens < 0:
            raise BudgetError(f"quota[{section}].min_tokens must be >= 0")
        if self.max_tokens is not None and self.max_tokens < 0:
            raise BudgetError(f"quota[{section}].max_tokens must be >= 0")
        if self.max_tokens is not None and self.min_tokens > self.max_tokens:
            raise BudgetError(
                f"quota[{section}].min_tokens ({self.min_tokens}) exceeds "
                f"max_tokens ({self.max_tokens})"
            )
        if self.max_items is not None and self.max_items < 0:
            raise BudgetError(f"quota[{section}].max_items must be >= 0")


@dataclass(frozen=True)
class BudgetConfig:
    """Global context-window budget and packing policy."""

    window_limit: int
    reserve_output: int = 256
    framing_overhead: int = 0
    per_item_overhead: int = 4
    quotas: dict[str, SectionQuota] = field(default_factory=dict)
    deduplicate: bool = True
    history_order: Literal["chronological", "reverse"] = "chronological"
    strict_required: bool = True

    @property
    def available_budget(self) -> int:
        return self.window_limit - self.reserve_output - self.framing_overhead

    def validate(self) -> None:
        if self.window_limit <= 0:
            raise BudgetError("window_limit must be > 0")
        if self.reserve_output < 0:
            raise BudgetError("reserve_output must be >= 0")
        if self.framing_overhead < 0:
            raise BudgetError("framing_overhead must be >= 0")
        if self.per_item_overhead < 0:
            raise BudgetError("per_item_overhead must be >= 0")
        if self.available_budget < 0:
            raise BudgetError(
                f"available_budget ({self.available_budget}) is negative; "
                "reduce reserve_output or framing_overhead"
            )
        if self.history_order not in ("chronological", "reverse"):
            raise BudgetError("history_order must be 'chronological' or 'reverse'")

        min_sum = 0
        for section, quota in self.quotas.items():
            if section not in SECTION_ORDER:
                raise BudgetError(f"unknown section in quotas: {section!r}")
            quota.validate(section)
            min_sum += quota.min_tokens

        if min_sum > self.available_budget:
            raise BudgetError(
                f"sum of section min_tokens ({min_sum}) exceeds "
                f"available_budget ({self.available_budget})"
            )


@dataclass(frozen=True)
class ContextItem:
    """Candidate context block to pack into the prompt window."""

    item_id: str
    section: SectionKind
    content: str
    tokens: int | None = None
    priority: float = 1.0
    required: bool = False
    recency: float = 0.0
    truncatable: bool = False
    min_tokens: int = 0
    dedup_key: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        if not self.item_id:
            raise BudgetError("item_id must be non-empty")
        if self.section not in SECTION_ORDER:
            raise BudgetError(f"invalid section {self.section!r} for item {self.item_id!r}")
        if self.tokens is not None and self.tokens < 0:
            raise BudgetError(f"tokens must be >= 0 for item {self.item_id!r}")
        if self.priority < 0:
            raise BudgetError(f"priority must be >= 0 for item {self.item_id!r}")
        if self.min_tokens < 0:
            raise BudgetError(f"min_tokens must be >= 0 for item {self.item_id!r}")


@dataclass(frozen=True)
class PackedItem:
    """Item selected for inclusion in the packed context window."""

    item_id: str
    section: SectionKind
    content: str
    tokens: int
    content_tokens: int
    original_tokens: int
    truncated: bool
    priority: float
    recency: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "section": self.section,
            "content": self.content,
            "tokens": self.tokens,
            "content_tokens": self.content_tokens,
            "original_tokens": self.original_tokens,
            "truncated": self.truncated,
            "priority": self.priority,
            "recency": self.recency,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class DroppedItem:
    """Item excluded from the packed context window with an explicit reason."""

    item_id: str
    section: SectionKind
    tokens: int
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "section": self.section,
            "tokens": self.tokens,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class AllocationReport:
    """Deterministic result of packing candidate items into a context budget."""

    window_limit: int
    reserve_output: int
    framing_overhead: int
    available_budget: int
    used_tokens: int
    remaining_tokens: int
    utilization: float
    section_usage: dict[str, int]
    packed: list[PackedItem]
    dropped: list[DroppedItem]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "window_limit": self.window_limit,
            "reserve_output": self.reserve_output,
            "framing_overhead": self.framing_overhead,
            "available_budget": self.available_budget,
            "used_tokens": self.used_tokens,
            "remaining_tokens": self.remaining_tokens,
            "utilization": self.utilization,
            "section_usage": dict(self.section_usage),
            "packed": [item.to_dict() for item in self.packed],
            "dropped": [item.to_dict() for item in self.dropped],
            "warnings": list(self.warnings),
        }

    def render_prompt(self) -> str:
        """Render packed items into a readable sectioned prompt string."""
        blocks: list[str] = []
        current_section: str | None = None
        for item in self.packed:
            if item.section != current_section:
                blocks.append(f"[{item.section.upper()}]")
                current_section = item.section
            blocks.append(f"({item.item_id}) {item.content}")
        return "\n".join(blocks)


@dataclass
class _Candidate:
    item: ContextItem
    index: int
    content_tokens: int
    effective_tokens: int


def _normalize_dedup_key(item: ContextItem) -> str | None:
    if item.dedup_key is not None:
        return f"key:{item.dedup_key}"
    if item.section == "retrieval":
        normalized = _WHITESPACE_RE.sub(" ", item.content.strip().lower())
        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]
        return f"retrieval:{digest}"
    return None


def _candidate_rank(cand: _Candidate) -> tuple[Any, ...]:
    """Deterministic ranking key (higher is better; invert for ascending sort)."""
    density = cand.item.priority / max(cand.effective_tokens, 1)
    if cand.item.section == "history":
        return (-cand.item.recency, -cand.item.priority, cand.effective_tokens, cand.item.item_id)
    return (-density, -cand.item.priority, -cand.item.recency, cand.effective_tokens, cand.item.item_id)


def allocate_budget(
    items: Sequence[ContextItem],
    config: BudgetConfig,
) -> AllocationReport:
    """Pack system rules, retrieved chunks, tool outputs, and history under strict limits.

    Algorithm:
    1. Validate configuration and candidate items, resolving token estimates.
    2. Deduplicate items sharing a dedup_key (or identical normalized retrieval text),
       keeping the highest-priority / most-recent representative.
    3. Pack all required items first, truncating only if explicitly truncatable.
       Raises BudgetOverflowError when strict_required=True and a required item cannot fit.
    4. Reserve and fill per-section min_tokens floors for optional items.
    5. Greedily pack remaining optional items by value density (or recency for history),
       applying bounded truncation when an item is truncatable and fits >= min_tokens.
    6. Emit packed items in canonical prompt order: system -> retrieval -> tool -> history.
    """
    config.validate()

    seen_ids: set[str] = set()
    resolved: list[_Candidate] = []
    for idx, item in enumerate(items):
        item.validate()
        if item.item_id in seen_ids:
            raise BudgetError(f"duplicate item_id: {item.item_id!r}")
        seen_ids.add(item.item_id)
        content_tokens = item.tokens if item.tokens is not None else estimate_tokens(item.content)
        effective_tokens = content_tokens + config.per_item_overhead
        resolved.append(
            _Candidate(
                item=item,
                index=idx,
                content_tokens=content_tokens,
                effective_tokens=effective_tokens,
            )
        )

    dropped: list[DroppedItem] = []
    warnings: list[str] = []

    # Step 1: Deduplication
    if config.deduplicate:
        groups: dict[str, list[_Candidate]] = {}
        passthrough: list[_Candidate] = []
        for cand in resolved:
            dkey = _normalize_dedup_key(cand.item)
            if dkey is None:
                passthrough.append(cand)
            else:
                groups.setdefault(dkey, []).append(cand)

        deduped: list[_Candidate] = list(passthrough)
        for group in groups.values():
            if len(group) == 1:
                deduped.append(group[0])
                continue
            # Prefer required > higher priority > higher recency > earlier input index
            group.sort(
                key=lambda c: (
                    not c.item.required,
                    -c.item.priority,
                    -c.item.recency,
                    c.index,
                )
            )
            deduped.append(group[0])
            for dup in group[1:]:
                dropped.append(
                    DroppedItem(
                        item_id=dup.item.item_id,
                        section=dup.item.section,
                        tokens=dup.effective_tokens,
                        reason="duplicate",
                    )
                )
        resolved = deduped

    available = config.available_budget
    used_tokens = 0
    section_tokens: dict[str, int] = {sec: 0 for sec in VALID_SECTIONS}
    section_counts: dict[str, int] = {sec: 0 for sec in VALID_SECTIONS}
    packed_map: dict[str, tuple[PackedItem, int]] = {}

    def section_remaining_budget(section: str) -> int | None:
        quota = config.quotas.get(section)
        if quota is None or quota.max_tokens is None:
            return None
        return max(0, quota.max_tokens - section_tokens[section])

    def section_at_item_limit(section: str) -> bool:
        quota = config.quotas.get(section)
        return quota is not None and quota.max_items is not None and section_counts[section] >= quota.max_items

    def try_pack(cand: _Candidate, reason: str, global_cap: int) -> tuple[bool, str]:
        nonlocal used_tokens
        sec = cand.item.section
        if section_at_item_limit(sec):
            return False, "section_item_limit"

        rem_global = global_cap - used_tokens
        rem_sec = section_remaining_budget(sec)
        allowed = rem_global if rem_sec is None else min(rem_global, rem_sec)

        if cand.effective_tokens <= allowed:
            used_tokens += cand.effective_tokens
            section_tokens[sec] += cand.effective_tokens
            section_counts[sec] += 1
            packed_map[cand.item.item_id] = (
                PackedItem(
                    item_id=cand.item.item_id,
                    section=sec,
                    content=cand.item.content,
                    tokens=cand.effective_tokens,
                    content_tokens=cand.content_tokens,
                    original_tokens=cand.content_tokens,
                    truncated=False,
                    priority=cand.item.priority,
                    recency=cand.item.recency,
                    reason=reason,
                ),
                cand.index,
            )
            return True, reason

        # Attempt bounded truncation when explicitly permitted.
        if cand.item.truncatable:
            max_content = allowed - config.per_item_overhead
            floor_content = max(1, cand.item.min_tokens)
            if max_content >= floor_content:
                trimmed = truncate_to_tokens(cand.item.content, max_content)
                trimmed_content_tokens = estimate_tokens(trimmed)
                if trimmed and trimmed_content_tokens <= max_content:
                    total_tokens = trimmed_content_tokens + config.per_item_overhead
                    used_tokens += total_tokens
                    section_tokens[sec] += total_tokens
                    section_counts[sec] += 1
                    packed_map[cand.item.item_id] = (
                        PackedItem(
                            item_id=cand.item.item_id,
                            section=sec,
                            content=trimmed,
                            tokens=total_tokens,
                            content_tokens=trimmed_content_tokens,
                            original_tokens=cand.content_tokens,
                            truncated=True,
                            priority=cand.item.priority,
                            recency=cand.item.recency,
                            reason=f"{reason}_truncated",
                        ),
                        cand.index,
                    )
                    return True, f"{reason}_truncated"

        if rem_sec is not None and rem_sec < cand.effective_tokens and rem_global >= cand.effective_tokens:
            return False, "section_quota_exceeded"
        return False, "window_limit_exceeded"

    # Step 2: Required items
    required_cands = [c for c in resolved if c.item.required]
    optional_cands = [c for c in resolved if not c.item.required]

    required_cands.sort(
        key=lambda c: (
            SECTION_ORDER[c.item.section],
            -c.item.priority,
            -c.item.recency,
            c.index,
        )
    )
    for cand in required_cands:
        ok, fail_reason = try_pack(cand, "required", available)
        if not ok:
            if config.strict_required:
                raise BudgetOverflowError(
                    f"required item {cand.item.item_id!r} ({cand.effective_tokens} tokens) "
                    f"could not fit ({fail_reason}); remaining={available - used_tokens}"
                )
            warnings.append(
                f"required item {cand.item.item_id!r} dropped due to {fail_reason}"
            )
            dropped.append(
                DroppedItem(
                    item_id=cand.item.item_id,
                    section=cand.item.section,
                    tokens=cand.effective_tokens,
                    reason="required_overflow",
                )
            )

    # Step 3: Per-section min_tokens floors
    remaining_optional: list[_Candidate] = list(optional_cands)
    for sec in VALID_SECTIONS:
        quota = config.quotas.get(sec)
        if quota is None or quota.min_tokens <= 0:
            continue
        sec_cands = [c for c in remaining_optional if c.item.section == sec]
        sec_cands.sort(key=_candidate_rank)
        for cand in sec_cands:
            if section_tokens[sec] >= quota.min_tokens:
                break
            ok, _ = try_pack(cand, "section_floor", available)
            if ok:
                remaining_optional.remove(cand)

    # Step 4: Global optional fill
    remaining_optional.sort(key=_candidate_rank)
    for cand in remaining_optional:
        ok, fail_reason = try_pack(cand, "optional", available)
        if not ok:
            dropped.append(
                DroppedItem(
                    item_id=cand.item.item_id,
                    section=cand.item.section,
                    tokens=cand.effective_tokens,
                    reason=fail_reason,
                )
            )

    # Step 5: Canonical prompt assembly order
    def assembly_key(entry: tuple[PackedItem, int]) -> tuple[Any, ...]:
        pitem, orig_idx = entry
        sec_rank = SECTION_ORDER[pitem.section]
        if pitem.section == "history":
            rec_key = pitem.recency if config.history_order == "chronological" else -pitem.recency
            return (sec_rank, rec_key, orig_idx)
        return (sec_rank, -pitem.priority, orig_idx)

    ordered_packed = [p for p, _ in sorted(packed_map.values(), key=assembly_key)]
    dropped.sort(key=lambda d: (SECTION_ORDER[d.section], d.item_id))

    remaining = available - used_tokens
    utilization = round(used_tokens / available, 4) if available > 0 else 0.0

    return AllocationReport(
        window_limit=config.window_limit,
        reserve_output=config.reserve_output,
        framing_overhead=config.framing_overhead,
        available_budget=available,
        used_tokens=used_tokens,
        remaining_tokens=remaining,
        utilization=utilization,
        section_usage=section_tokens,
        packed=ordered_packed,
        dropped=dropped,
        warnings=warnings,
    )
