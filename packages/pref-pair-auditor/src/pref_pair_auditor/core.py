"""Core auditing algorithms for human and synthetic preference pair datasets."""

from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable


def _normalize_text(text: str) -> str:
    """Normalize whitespace for canonical comparison."""
    return " ".join(text.strip().split())


def _word_count(text: str) -> int:
    """Return whitespace-delimited word count."""
    return len(text.split())


def _binomial_two_sided_z_test(successes: int, trials: int) -> tuple[float, float]:
    """Return (z_score, two_sided_p_value) for H0: p = 0.5."""
    if trials <= 0:
        return 0.0, 1.0
    expected = trials * 0.5
    std_err = math.sqrt(trials * 0.25)
    z_score = (successes - expected) / std_err
    p_value = math.erfc(abs(z_score) / math.sqrt(2.0))
    return round(z_score, 6), round(p_value, 6)


@dataclass(frozen=True)
class PreferencePair:
    """Single preference judgment comparing a chosen response over a rejected one."""

    pair_id: str
    prompt: str
    chosen: str
    rejected: str
    source: str = "human"
    annotator_id: str | None = None
    is_tie: bool = False
    prompt_group_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.pair_id, str) or not self.pair_id.strip():
            raise ValueError("pair_id must be a non-empty string.")
        if not isinstance(self.prompt, str) or not self.prompt.strip():
            raise ValueError(f"pair {self.pair_id!r}: prompt must be a non-empty string.")
        if not isinstance(self.chosen, str):
            raise ValueError(f"pair {self.pair_id!r}: chosen must be a string.")
        if not isinstance(self.rejected, str):
            raise ValueError(f"pair {self.pair_id!r}: rejected must be a string.")
        if not isinstance(self.source, str) or not self.source.strip():
            raise ValueError(f"pair {self.pair_id!r}: source must be a non-empty string.")
        if self.annotator_id is not None and (
            not isinstance(self.annotator_id, str) or not self.annotator_id.strip()
        ):
            raise ValueError(
                f"pair {self.pair_id!r}: annotator_id must be None or a non-empty string."
            )
        if not isinstance(self.is_tie, bool):
            raise ValueError(f"pair {self.pair_id!r}: is_tie must be a boolean.")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PreferencePair:
        """Construct a validated PreferencePair from a dictionary."""
        if not isinstance(data, dict):
            raise ValueError("Each preference record must be a JSON object.")
        required = ("pair_id", "prompt", "chosen", "rejected")
        missing = [key for key in required if key not in data]
        if missing:
            raise ValueError(f"Missing required fields: {', '.join(missing)}")
        return cls(
            pair_id=str(data["pair_id"]),
            prompt=data["prompt"],
            chosen=data["chosen"],
            rejected=data["rejected"],
            source=str(data.get("source", "human")),
            annotator_id=data.get("annotator_id"),
            is_tie=bool(data.get("is_tie", False)),
            prompt_group_id=data.get("prompt_group_id"),
            metadata=dict(data.get("metadata") or {}),
        )


@dataclass(frozen=True)
class AuditConfig:
    """Thresholds controlling audit warning flags."""

    length_bias_threshold: float = 0.10
    p_value_alpha: float = 0.05
    max_tie_rate: float = 0.15
    max_flip_rate: float = 0.05
    min_agreement_rate: float = 0.70

    def __post_init__(self) -> None:
        if not 0.0 <= self.length_bias_threshold <= 0.5:
            raise ValueError("length_bias_threshold must be between 0.0 and 0.5.")
        if not 0.0 < self.p_value_alpha <= 1.0:
            raise ValueError("p_value_alpha must be in (0.0, 1.0].")
        if not 0.0 <= self.max_tie_rate <= 1.0:
            raise ValueError("max_tie_rate must be between 0.0 and 1.0.")
        if not 0.0 <= self.max_flip_rate <= 1.0:
            raise ValueError("max_flip_rate must be between 0.0 and 1.0.")
        if not 0.0 <= self.min_agreement_rate <= 1.0:
            raise ValueError("min_agreement_rate must be between 0.0 and 1.0.")


@dataclass(frozen=True)
class LengthBiasReport:
    """Length bias statistics comparing chosen vs rejected responses."""

    evaluated_pairs: int
    longer_chosen_count: int
    shorter_chosen_count: int
    equal_length_count: int
    longer_chosen_rate: float
    mean_word_diff: float
    mean_char_diff: float
    mean_length_ratio: float
    z_score: float
    p_value: float
    flagged: bool


@dataclass(frozen=True)
class TieReport:
    """Summary of explicit ties, identical-response ties, and empty responses."""

    total_ties: int
    explicit_tie_count: int
    identical_text_tie_count: int
    empty_response_count: int
    tie_rate: float
    tie_pair_ids: list[str]
    flagged: bool


@dataclass(frozen=True)
class FlipGroup:
    """Canonical (prompt, {response_a, response_b}) group with conflicting labels."""

    prompt_preview: str
    count_a_over_b: int
    count_b_over_a: int
    pair_ids_a_over_b: list[str]
    pair_ids_b_over_a: list[str]
    sources_involved: list[str]
    cross_source: bool
    self_flip_annotators: list[str]


@dataclass(frozen=True)
class LabelFlipReport:
    """Summary of contradictory preference labels and exact duplicates."""

    canonical_groups: int
    duplicate_consistent_groups: int
    total_flipped_groups: int
    total_flipped_pairs: int
    cross_source_flip_groups: int
    self_flip_groups: int
    flip_rate: float
    flip_groups: list[FlipGroup]
    flagged: bool


@dataclass(frozen=True)
class AnnotatorStats:
    """Per-annotator volume, agreement with peers, and self-consistency."""

    annotator_id: str
    total_judgments: int
    shared_item_judgments: int
    peer_agreement_rate: float | None
    self_flip_count: int


@dataclass(frozen=True)
class AgreementReport:
    """Inter-annotator and cross-source agreement metrics."""

    multi_annotated_items: int
    raw_agreement_rate: float | None
    krippendorff_alpha: float | None
    human_vs_synthetic_items: int
    human_vs_synthetic_agreement: float | None
    annotators: list[AnnotatorStats]
    flagged: bool


@dataclass(frozen=True)
class SourceSummary:
    """Per-source breakdown of length bias and ties."""

    source: str
    total_pairs: int
    valid_non_tie_pairs: int
    tie_rate: float
    longer_chosen_rate: float
    mean_word_diff: float
    z_score: float
    p_value: float
    length_bias_flagged: bool


@dataclass(frozen=True)
class AuditReport:
    """Complete deterministic audit report for a preference dataset."""

    total_pairs: int
    valid_non_tie_pairs: int
    length_bias: LengthBiasReport
    ties: TieReport
    label_flips: LabelFlipReport
    agreement: AgreementReport
    by_source: dict[str, SourceSummary]
    warnings: list[str]
    passed: bool

    def to_dict(self) -> dict[str, Any]:
        """Convert report to a JSON-serializable dictionary."""
        return asdict(self)


def _is_effective_tie(pair: PreferencePair) -> tuple[bool, bool, bool]:
    """Return (is_explicit_tie, is_identical_text, is_empty_response)."""
    norm_chosen = _normalize_text(pair.chosen)
    norm_rejected = _normalize_text(pair.rejected)
    is_empty = not norm_chosen or not norm_rejected
    is_identical = (not is_empty) and (norm_chosen == norm_rejected)
    return pair.is_tie, is_identical, is_empty


def _compute_length_bias(
    non_tie_pairs: list[PreferencePair],
    config: AuditConfig,
) -> LengthBiasReport:
    if not non_tie_pairs:
        return LengthBiasReport(
            evaluated_pairs=0,
            longer_chosen_count=0,
            shorter_chosen_count=0,
            equal_length_count=0,
            longer_chosen_rate=0.0,
            mean_word_diff=0.0,
            mean_char_diff=0.0,
            mean_length_ratio=1.0,
            z_score=0.0,
            p_value=1.0,
            flagged=False,
        )

    longer = 0
    shorter = 0
    equal = 0
    word_diffs: list[int] = []
    char_diffs: list[int] = []
    ratios: list[float] = []

    for pair in non_tie_pairs:
        chosen_words = _word_count(pair.chosen)
        rejected_words = _word_count(pair.rejected)
        word_diffs.append(chosen_words - rejected_words)
        char_diffs.append(len(pair.chosen.strip()) - len(pair.rejected.strip()))
        ratios.append((chosen_words + 1.0) / (rejected_words + 1.0))

        if chosen_words > rejected_words:
            longer += 1
        elif chosen_words < rejected_words:
            shorter += 1
        else:
            equal += 1

    decisive = longer + shorter
    longer_rate = (longer / decisive) if decisive > 0 else 0.5
    z_score, p_value = _binomial_two_sided_z_test(longer, decisive)
    flagged = (
        decisive > 0
        and p_value < config.p_value_alpha
        and abs(longer_rate - 0.5) >= config.length_bias_threshold
    )

    n = len(non_tie_pairs)
    return LengthBiasReport(
        evaluated_pairs=n,
        longer_chosen_count=longer,
        shorter_chosen_count=shorter,
        equal_length_count=equal,
        longer_chosen_rate=round(longer_rate, 6),
        mean_word_diff=round(sum(word_diffs) / n, 4),
        mean_char_diff=round(sum(char_diffs) / n, 4),
        mean_length_ratio=round(sum(ratios) / n, 4),
        z_score=z_score,
        p_value=p_value,
        flagged=flagged,
    )


def _canonical_item_key(pair: PreferencePair) -> tuple[str, str, str, int]:
    """Return (prompt_key, resp_a, resp_b, direction) where direction=1 if chosen==resp_a else -1."""
    prompt_key = (
        pair.prompt_group_id.strip()
        if pair.prompt_group_id is not None and pair.prompt_group_id.strip()
        else _normalize_text(pair.prompt)
    )
    norm_chosen = _normalize_text(pair.chosen)
    norm_rejected = _normalize_text(pair.rejected)
    if norm_chosen <= norm_rejected:
        return prompt_key, norm_chosen, norm_rejected, 1
    return prompt_key, norm_rejected, norm_chosen, -1


def audit_preference_pairs(
    pairs: Iterable[PreferencePair],
    config: AuditConfig | None = None,
) -> AuditReport:
    """Run full audit for length bias, ties, label flips, and annotator disagreement."""
    cfg = config or AuditConfig()
    pair_list = list(pairs)
    total_pairs = len(pair_list)

    seen_ids: set[str] = set()
    for pair in pair_list:
        if pair.pair_id in seen_ids:
            raise ValueError(f"Duplicate pair_id detected: {pair.pair_id!r}")
        seen_ids.add(pair.pair_id)

    explicit_ties = 0
    identical_ties = 0
    empty_responses = 0
    tie_pair_ids: list[str] = []
    non_tie_pairs: list[PreferencePair] = []

    for pair in pair_list:
        is_explicit, is_identical, is_empty = _is_effective_tie(pair)
        if is_explicit:
            explicit_ties += 1
        if is_identical:
            identical_ties += 1
        if is_empty:
            empty_responses += 1
        if is_explicit or is_identical or is_empty:
            tie_pair_ids.append(pair.pair_id)
        else:
            non_tie_pairs.append(pair)

    total_ties = len(tie_pair_ids)
    tie_rate = (total_ties / total_pairs) if total_pairs > 0 else 0.0
    ties_report = TieReport(
        total_ties=total_ties,
        explicit_tie_count=explicit_ties,
        identical_text_tie_count=identical_ties,
        empty_response_count=empty_responses,
        tie_rate=round(tie_rate, 6),
        tie_pair_ids=sorted(tie_pair_ids),
        flagged=total_pairs > 0 and tie_rate > cfg.max_tie_rate,
    )

    length_bias = _compute_length_bias(non_tie_pairs, cfg)

    # Group non-tie pairs by canonical (prompt, {resp_a, resp_b})
    grouped: dict[tuple[str, str, str], list[tuple[PreferencePair, int]]] = defaultdict(list)
    for pair in non_tie_pairs:
        prompt_key, resp_a, resp_b, direction = _canonical_item_key(pair)
        grouped[(prompt_key, resp_a, resp_b)].append((pair, direction))

    flip_groups: list[FlipGroup] = []
    duplicate_consistent_groups = 0
    total_flipped_pairs = 0
    cross_source_flip_groups = 0
    self_flip_groups = 0
    annotator_self_flips: dict[str, int] = defaultdict(int)

    for (prompt_key, _resp_a, _resp_b), entries in sorted(grouped.items()):
        a_entries = [p for p, d in entries if d == 1]
        b_entries = [p for p, d in entries if d == -1]

        if a_entries and b_entries:
            sources = sorted({p.source for p, _ in entries})
            cross_source = len(sources) > 1
            if cross_source:
                cross_source_flip_groups += 1

            annotator_dirs: dict[str, set[int]] = defaultdict(set)
            for p, d in entries:
                if p.annotator_id is not None:
                    annotator_dirs[p.annotator_id].add(d)
            self_flippers = sorted(
                ann for ann, dirs in annotator_dirs.items() if len(dirs) > 1
            )
            if self_flippers:
                self_flip_groups += 1
                for ann in self_flippers:
                    annotator_self_flips[ann] += 1

            total_flipped_pairs += len(entries)
            preview = prompt_key if len(prompt_key) <= 80 else prompt_key[:77] + "..."
            flip_groups.append(
                FlipGroup(
                    prompt_preview=preview,
                    count_a_over_b=len(a_entries),
                    count_b_over_a=len(b_entries),
                    pair_ids_a_over_b=sorted(p.pair_id for p in a_entries),
                    pair_ids_b_over_a=sorted(p.pair_id for p in b_entries),
                    sources_involved=sources,
                    cross_source=cross_source,
                    self_flip_annotators=self_flippers,
                )
            )
        elif len(entries) > 1:
            duplicate_consistent_groups += 1

    canonical_groups = len(grouped)
    flip_rate = (len(flip_groups) / canonical_groups) if canonical_groups > 0 else 0.0
    label_flips = LabelFlipReport(
        canonical_groups=canonical_groups,
        duplicate_consistent_groups=duplicate_consistent_groups,
        total_flipped_groups=len(flip_groups),
        total_flipped_pairs=total_flipped_pairs,
        cross_source_flip_groups=cross_source_flip_groups,
        self_flip_groups=self_flip_groups,
        flip_rate=round(flip_rate, 6),
        flip_groups=flip_groups,
        flagged=canonical_groups > 0 and flip_rate > cfg.max_flip_rate,
    )

    # Inter-annotator agreement (pairwise raw agreement + Krippendorff's nominal alpha)
    multi_items = [entries for entries in grouped.values() if len(entries) >= 2]
    raw_agreement_rate: float | None = None
    krippendorff_alpha: float | None = None

    if multi_items:
        item_agreements: list[float] = []
        total_n = 0
        total_a = 0
        total_b = 0
        disagreement_sum = 0.0

        for entries in multi_items:
            n_i = len(entries)
            k_a = sum(1 for _, d in entries if d == 1)
            k_b = n_i - k_a
            pairwise_agree = (k_a * (k_a - 1) + k_b * (k_b - 1)) / (n_i * (n_i - 1))
            item_agreements.append(pairwise_agree)

            total_n += n_i
            total_a += k_a
            total_b += k_b
            disagreement_sum += (2.0 * k_a * k_b) / (n_i - 1)

        raw_agreement_rate = round(sum(item_agreements) / len(item_agreements), 6)
        d_obs = disagreement_sum / total_n
        d_exp = (2.0 * total_a * total_b) / (total_n * (total_n - 1))
        if d_exp == 0.0:
            krippendorff_alpha = 1.0 if d_obs == 0.0 else 0.0
        else:
            krippendorff_alpha = round(1.0 - (d_obs / d_exp), 6)

    # Human vs synthetic agreement on shared canonical items
    hs_items = 0
    hs_agreements = 0
    for entries in multi_items:
        human_dirs = [d for p, d in entries if p.source == "human"]
        synth_dirs = [d for p, d in entries if p.source == "synthetic"]
        if human_dirs and synth_dirs:
            human_sum = sum(human_dirs)
            synth_sum = sum(synth_dirs)
            if human_sum != 0 and synth_sum != 0:
                hs_items += 1
                if (human_sum > 0 and synth_sum > 0) or (human_sum < 0 and synth_sum < 0):
                    hs_agreements += 1

    human_vs_synthetic_agreement = (
        round(hs_agreements / hs_items, 6) if hs_items > 0 else None
    )

    # Per-annotator statistics
    annotator_total: dict[str, int] = defaultdict(int)
    annotator_shared: dict[str, int] = defaultdict(int)
    annotator_peer_agree_sum: dict[str, float] = defaultdict(float)

    for pair in non_tie_pairs:
        if pair.annotator_id is not None:
            annotator_total[pair.annotator_id] += 1

    for entries in multi_items:
        for idx, (pair, direction) in enumerate(entries):
            if pair.annotator_id is None:
                continue
            peer_dirs = [d for j, (_, d) in enumerate(entries) if j != idx]
            if not peer_dirs:
                continue
            annotator_shared[pair.annotator_id] += 1
            agree_frac = sum(1 for d in peer_dirs if d == direction) / len(peer_dirs)
            annotator_peer_agree_sum[pair.annotator_id] += agree_frac

    annotator_stats: list[AnnotatorStats] = []
    for ann_id in sorted(annotator_total):
        shared_count = annotator_shared[ann_id]
        peer_rate = (
            round(annotator_peer_agree_sum[ann_id] / shared_count, 6)
            if shared_count > 0
            else None
        )
        annotator_stats.append(
            AnnotatorStats(
                annotator_id=ann_id,
                total_judgments=annotator_total[ann_id],
                shared_item_judgments=shared_count,
                peer_agreement_rate=peer_rate,
                self_flip_count=annotator_self_flips[ann_id],
            )
        )

    agreement_flagged = (
        raw_agreement_rate is not None and raw_agreement_rate < cfg.min_agreement_rate
    )
    agreement = AgreementReport(
        multi_annotated_items=len(multi_items),
        raw_agreement_rate=raw_agreement_rate,
        krippendorff_alpha=krippendorff_alpha,
        human_vs_synthetic_items=hs_items,
        human_vs_synthetic_agreement=human_vs_synthetic_agreement,
        annotators=annotator_stats,
        flagged=agreement_flagged,
    )

    # Per-source breakdown
    pairs_by_source: dict[str, list[PreferencePair]] = defaultdict(list)
    for pair in pair_list:
        pairs_by_source[pair.source].append(pair)

    by_source: dict[str, SourceSummary] = {}
    for source in sorted(pairs_by_source):
        src_pairs = pairs_by_source[source]
        src_non_ties = [
            p for p in src_pairs if not any(_is_effective_tie(p))
        ]
        src_ties = len(src_pairs) - len(src_non_ties)
        src_tie_rate = src_ties / len(src_pairs) if src_pairs else 0.0
        src_lb = _compute_length_bias(src_non_ties, cfg)
        by_source[source] = SourceSummary(
            source=source,
            total_pairs=len(src_pairs),
            valid_non_tie_pairs=len(src_non_ties),
            tie_rate=round(src_tie_rate, 6),
            longer_chosen_rate=src_lb.longer_chosen_rate,
            mean_word_diff=src_lb.mean_word_diff,
            z_score=src_lb.z_score,
            p_value=src_lb.p_value,
            length_bias_flagged=src_lb.flagged,
        )

    warnings: list[str] = []
    if length_bias.flagged:
        warnings.append(
            f"Length bias detected: longer response chosen {length_bias.longer_chosen_rate:.1%} "
            f"of decisive pairs (z={length_bias.z_score:.2f}, p={length_bias.p_value:.4f})."
        )
    if ties_report.flagged:
        warnings.append(
            f"High tie/degenerate rate: {ties_report.tie_rate:.1%} exceeds max {cfg.max_tie_rate:.1%}."
        )
    if label_flips.flagged:
        warnings.append(
            f"Label flip rate {label_flips.flip_rate:.1%} ({label_flips.total_flipped_groups} groups) "
            f"exceeds max {cfg.max_flip_rate:.1%}."
        )
    if agreement.flagged and raw_agreement_rate is not None:
        warnings.append(
            f"Low inter-annotator agreement: {raw_agreement_rate:.1%} below min {cfg.min_agreement_rate:.1%}."
        )

    return AuditReport(
        total_pairs=total_pairs,
        valid_non_tie_pairs=len(non_tie_pairs),
        length_bias=length_bias,
        ties=ties_report,
        label_flips=label_flips,
        agreement=agreement,
        by_source=by_source,
        warnings=warnings,
        passed=len(warnings) == 0,
    )


def load_pairs_from_jsonl(path: str | Path) -> list[PreferencePair]:
    """Load preference pairs from a JSON Lines file."""
    file_path = Path(path)
    pairs: list[PreferencePair] = []
    with file_path.open("r", encoding="utf-8") as handle:
        for line_num, raw_line in enumerate(handle, start=1):
            stripped = raw_line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_num}: {exc}") from exc
            pairs.append(PreferencePair.from_dict(record))
    return pairs


def load_pairs_from_json(path: str | Path) -> list[PreferencePair]:
    """Load preference pairs from a JSON array file."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, list):
        raise ValueError("JSON input must be a list of preference pair objects.")
    return [PreferencePair.from_dict(item) for item in payload]


def load_pairs_from_file(path: str | Path) -> list[PreferencePair]:
    """Load preference pairs from either .jsonl or .json based on file suffix."""
    file_path = Path(path)
    if file_path.suffix.lower() == ".jsonl":
        return load_pairs_from_jsonl(file_path)
    return load_pairs_from_json(file_path)


def build_demo_dataset() -> list[PreferencePair]:
    """Build a deterministic mixed human + synthetic dataset illustrating common audit findings."""
    return [
        # Shared item 1: human and synthetic agree, chosen is longer
        PreferencePair(
            pair_id="p01",
            prompt="Explain why hash tables have O(1) average lookup.",
            chosen="A hash table maps keys through a hash function to array buckets so lookups inspect only one slot on average when collisions stay low.",
            rejected="Hash tables use hashes to find keys fast.",
            source="human",
            annotator_id="ann_alice",
        ),
        PreferencePair(
            pair_id="p02",
            prompt="Explain why hash tables have O(1) average lookup.",
            chosen="A hash table maps keys through a hash function to array buckets so lookups inspect only one slot on average when collisions stay low.",
            rejected="Hash tables use hashes to find keys fast.",
            source="synthetic",
            annotator_id="judge_v1",
        ),
        # Shared item 2: cross-source label flip (human prefers concise, synthetic prefers verbose)
        PreferencePair(
            pair_id="p03",
            prompt="What is the HTTP status code for Not Found?",
            chosen="404 Not Found.",
            rejected="The HTTP status code that servers return when a requested resource cannot be located at the target URL is 404 Not Found.",
            source="human",
            annotator_id="ann_alice",
        ),
        PreferencePair(
            pair_id="p04",
            prompt="What is the HTTP status code for Not Found?",
            chosen="The HTTP status code that servers return when a requested resource cannot be located at the target URL is 404 Not Found.",
            rejected="404 Not Found.",
            source="synthetic",
            annotator_id="judge_v1",
        ),
        # Shared item 3: human annotator disagreement
        PreferencePair(
            pair_id="p05",
            prompt="Summarize gradient clipping in one sentence.",
            chosen="Gradient clipping caps the norm of parameter gradients during backpropagation to prevent exploding updates.",
            rejected="Gradient clipping shrinks large gradients so training stays stable.",
            source="human",
            annotator_id="ann_alice",
        ),
        PreferencePair(
            pair_id="p06",
            prompt="Summarize gradient clipping in one sentence.",
            chosen="Gradient clipping shrinks large gradients so training stays stable.",
            rejected="Gradient clipping caps the norm of parameter gradients during backpropagation to prevent exploding updates.",
            source="human",
            annotator_id="ann_bob",
        ),
        # Synthetic pairs with strong length bias
        PreferencePair(
            pair_id="p07",
            prompt="Define idempotency in REST APIs.",
            chosen="An HTTP method is idempotent when sending the exact same request multiple times leaves the server in the same state as sending it once.",
            rejected="Repeating the call gives the same server state.",
            source="synthetic",
            annotator_id="judge_v1",
        ),
        PreferencePair(
            pair_id="p08",
            prompt="Why use a virtual environment in Python?",
            chosen="A virtual environment isolates project dependencies in a dedicated directory so package versions for one project do not conflict with system tools or other projects.",
            rejected="It isolates Python packages per project.",
            source="synthetic",
            annotator_id="judge_v1",
        ),
        PreferencePair(
            pair_id="p09",
            prompt="What does SQL COALESCE do?",
            chosen="COALESCE evaluates its arguments in order and returns the first non-NULL expression, which makes it useful for supplying fallback values in queries.",
            rejected="Returns the first non-NULL argument.",
            source="synthetic",
            annotator_id="judge_v1",
        ),
        PreferencePair(
            pair_id="p10",
            prompt="Explain TCP three-way handshake.",
            chosen="The client sends SYN, the server replies with SYN-ACK, and the client confirms with ACK to synchronize sequence numbers before transferring data.",
            rejected="Client and server exchange SYN, SYN-ACK, and ACK.",
            source="synthetic",
            annotator_id="judge_v1",
        ),
        # Explicit tie
        PreferencePair(
            pair_id="p11",
            prompt="Name two prime numbers under 10.",
            chosen="2 and 3.",
            rejected="5 and 7.",
            source="human",
            annotator_id="ann_bob",
            is_tie=True,
        ),
        # Implicit identical-text tie
        PreferencePair(
            pair_id="p12",
            prompt="Convert 0 Celsius to Kelvin.",
            chosen="273.15 K",
            rejected="273.15   K",
            source="synthetic",
            annotator_id="judge_v1",
        ),
    ]
