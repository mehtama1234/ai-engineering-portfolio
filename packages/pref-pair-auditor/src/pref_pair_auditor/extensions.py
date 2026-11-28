"""Production extensions: Bradley-Terry transitivity detection, annotator confusion matrix, de-biased sampler, and benchmark."""

from __future__ import annotations

import math
import random
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from typing import Any, Iterable

from .core import (
    AuditConfig,
    PreferencePair,
    _canonical_item_key,
    _compute_length_bias,
    _is_effective_tie,
    _normalize_text,
    _word_count,
    audit_preference_pairs,
)


def _prompt_key(pair: PreferencePair) -> str:
    """Return canonical prompt grouping key."""
    if pair.prompt_group_id is not None and pair.prompt_group_id.strip():
        return pair.prompt_group_id.strip()
    return _normalize_text(pair.prompt)


@dataclass(frozen=True)
class TransitivityCycle:
    """A 3-cycle (A > B > C > A) violating stochastic transitivity under a single prompt."""

    prompt_preview: str
    cycle: tuple[str, str, str]
    edge_win_rates: tuple[float, float, float]
    min_edge_margin: int
    bt_inconsistency: float


@dataclass(frozen=True)
class TransitivityReport:
    """Bradley-Terry fit and transitivity-violation (3-cycle) audit report."""

    prompts_evaluated: int
    total_triads: int
    cycle_count: int
    violation_rate: float
    bt_pair_accuracy: float
    cycles: list[TransitivityCycle]
    bt_scores_by_prompt: dict[str, dict[str, float]]
    flagged: bool

    def to_dict(self) -> dict[str, Any]:
        """Convert report to a JSON-serializable dictionary."""
        return asdict(self)


def _fit_bradley_terry(
    items: list[str],
    wins: dict[tuple[str, str], int],
    *,
    prior: float = 1e-3,
    max_iter: int = 60,
    tol: float = 1e-6,
) -> dict[str, float]:
    """Fit regularized Bradley-Terry log-strength scores via MM updates."""
    if not items:
        return {}
    if len(items) == 1:
        return {items[0]: 0.0}

    # Build sparse undirected neighbor list of compared pairs
    neighbors: dict[str, list[tuple[str, float]]] = {item: [] for item in items}
    win_totals: dict[str, float] = {item: 0.0 for item in items}

    seen_pairs: set[tuple[str, str]] = set()
    for (u, v), w_uv in wins.items():
        if w_uv <= 0 or u == v:
            continue
        pair_key = (u, v) if u < v else (v, u)
        if pair_key in seen_pairs:
            continue
        seen_pairs.add(pair_key)
        a, b = pair_key
        w_ab = wins.get((a, b), 0)
        w_ba = wins.get((b, a), 0)
        n_ab = float(w_ab + w_ba) + 2.0 * prior
        win_totals[a] += float(w_ab) + prior
        win_totals[b] += float(w_ba) + prior
        neighbors[a].append((b, n_ab))
        neighbors[b].append((a, n_ab))

    strengths = {item: 1.0 for item in items}
    for _ in range(max_iter):
        max_delta = 0.0
        new_strengths: dict[str, float] = {}
        for item in items:
            denom = 0.0
            s_i = strengths[item]
            for other, n_ij in neighbors[item]:
                denom += n_ij / (s_i + strengths[other])
            updated = (win_totals[item] / denom) if denom > 0.0 else 1.0
            new_strengths[item] = updated

        # Normalize geometric mean to 1.0 for numerical stability
        log_mean = sum(math.log(max(v, 1e-12)) for v in new_strengths.values()) / len(items)
        scale = math.exp(log_mean)
        for item in items:
            normalized = new_strengths[item] / scale
            delta = abs(normalized - strengths[item])
            if delta > max_delta:
                max_delta = delta
            strengths[item] = normalized

        if max_delta < tol:
            break

    return {item: round(math.log(max(strengths[item], 1e-12)), 6) for item in items}


def _bt_prob(theta_a: float, theta_b: float) -> float:
    """Compute Bradley-Terry P(a > b) = sigmoid(theta_a - theta_b)."""
    diff = max(-30.0, min(30.0, theta_a - theta_b))
    return 1.0 / (1.0 + math.exp(-diff))


def detect_transitivity_violations(
    pairs: Iterable[PreferencePair],
    *,
    max_violation_rate: float = 0.0,
) -> TransitivityReport:
    """Detect Bradley-Terry transitivity violations (A > B > C > A cycles) per prompt."""
    if not 0.0 <= max_violation_rate <= 1.0:
        raise ValueError("max_violation_rate must be between 0.0 and 1.0.")

    wins_by_prompt: dict[str, dict[tuple[str, str], int]] = defaultdict(lambda: defaultdict(int))
    items_by_prompt: dict[str, set[str]] = defaultdict(set)

    for pair in pairs:
        if any(_is_effective_tie(pair)):
            continue
        p_key = _prompt_key(pair)
        chosen = _normalize_text(pair.chosen)
        rejected = _normalize_text(pair.rejected)
        if chosen == rejected:
            continue
        wins_by_prompt[p_key][(chosen, rejected)] += 1
        items_by_prompt[p_key].add(chosen)
        items_by_prompt[p_key].add(rejected)

    prompts_evaluated = 0
    total_triads = 0
    cycles: list[TransitivityCycle] = []
    bt_scores_by_prompt: dict[str, dict[str, float]] = {}
    bt_correct = 0
    bt_total_edges = 0

    for p_key in sorted(items_by_prompt):
        items = sorted(items_by_prompt[p_key])
        wins = wins_by_prompt[p_key]
        bt_scores = _fit_bradley_terry(items, wins)
        bt_scores_by_prompt[p_key] = bt_scores

        # Build strict majority directed graph and undirected complete-edge graph
        adj: dict[str, set[str]] = defaultdict(set)
        undir: dict[str, set[str]] = defaultdict(set)
        edge_rates: dict[tuple[str, str], float] = {}
        edge_margins: dict[tuple[str, str], int] = {}

        seen_unordered: set[tuple[str, str]] = set()
        for u, v in wins:
            unordered = (u, v) if u < v else (v, u)
            if unordered in seen_unordered:
                continue
            seen_unordered.add(unordered)
            a, b = unordered
            w_ab = wins.get((a, b), 0)
            w_ba = wins.get((b, a), 0)
            total = w_ab + w_ba
            if w_ab > w_ba:
                adj[a].add(b)
                undir[a].add(b)
                undir[b].add(a)
                edge_rates[(a, b)] = w_ab / total
                edge_margins[(a, b)] = w_ab - w_ba
                bt_total_edges += 1
                if bt_scores[a] > bt_scores[b]:
                    bt_correct += 1
            elif w_ba > w_ab:
                adj[b].add(a)
                undir[a].add(b)
                undir[b].add(a)
                edge_rates[(b, a)] = w_ba / total
                edge_margins[(b, a)] = w_ba - w_ab
                bt_total_edges += 1
                if bt_scores[b] > bt_scores[a]:
                    bt_correct += 1

        # Count complete triads (all 3 pairs have strict majority edges)
        prompt_triads = 0
        for u in items:
            u_neighbors = [v for v in undir[u] if v > u]
            for v in u_neighbors:
                common = undir[u].intersection(undir[v])
                for w in common:
                    if w > v:
                        prompt_triads += 1

        if prompt_triads > 0:
            prompts_evaluated += 1
            total_triads += prompt_triads

        # Enumerate every canonical 3-cycle (u > v > w > u with u < v and u < w)
        preview = p_key if len(p_key) <= 80 else p_key[:77] + "..."
        for u in items:
            for v in sorted(adj[u]):
                if v <= u:
                    continue
                for w in sorted(adj[v]):
                    if w <= u:
                        continue
                    if u in adj[w]:
                        r_uv = edge_rates[(u, v)]
                        r_vw = edge_rates[(v, w)]
                        r_wu = edge_rates[(w, u)]
                        min_margin = min(
                            edge_margins[(u, v)],
                            edge_margins[(v, w)],
                            edge_margins[(w, u)],
                        )
                        p_uv = _bt_prob(bt_scores[u], bt_scores[v])
                        p_vw = _bt_prob(bt_scores[v], bt_scores[w])
                        p_wu = _bt_prob(bt_scores[w], bt_scores[u])
                        inconsistency = (
                            abs(r_uv - p_uv) + abs(r_vw - p_vw) + abs(r_wu - p_wu)
                        ) / 3.0
                        cycles.append(
                            TransitivityCycle(
                                prompt_preview=preview,
                                cycle=(u, v, w),
                                edge_win_rates=(
                                    round(r_uv, 6),
                                    round(r_vw, 6),
                                    round(r_wu, 6),
                                ),
                                min_edge_margin=min_margin,
                                bt_inconsistency=round(inconsistency, 6),
                            )
                        )

    cycle_count = len(cycles)
    violation_rate = (cycle_count / total_triads) if total_triads > 0 else 0.0
    bt_pair_accuracy = (bt_correct / bt_total_edges) if bt_total_edges > 0 else 1.0
    flagged = cycle_count > 0 and violation_rate > max_violation_rate

    return TransitivityReport(
        prompts_evaluated=prompts_evaluated,
        total_triads=total_triads,
        cycle_count=cycle_count,
        violation_rate=round(violation_rate, 6),
        bt_pair_accuracy=round(bt_pair_accuracy, 6),
        cycles=cycles,
        bt_scores_by_prompt=bt_scores_by_prompt,
        flagged=flagged,
    )


@dataclass(frozen=True)
class AnnotatorPairConfusion:
    """2x2 confusion counts and agreement metrics for a pair of annotators."""

    annotator_a: str
    annotator_b: str
    shared_items: int
    both_first: int
    both_second: int
    a_first_b_second: int
    a_second_b_first: int
    agreement_rate: float
    cohen_kappa: float


@dataclass(frozen=True)
class AnnotatorConfusionMatrix:
    """Inter-annotator pairwise confusion matrix and Cohen's kappa matrix."""

    annotator_ids: list[str]
    agreement_matrix: dict[str, dict[str, float | None]]
    cohen_kappa_matrix: dict[str, dict[str, float | None]]
    shared_counts: dict[str, dict[str, int]]
    pairwise_cells: list[AnnotatorPairConfusion]
    most_disagreeing_pair: tuple[str, str] | None

    def to_dict(self) -> dict[str, Any]:
        """Convert matrix report to a JSON-serializable dictionary."""
        return asdict(self)


def compute_annotator_confusion_matrix(
    pairs: Iterable[PreferencePair],
) -> AnnotatorConfusionMatrix:
    """Build inter-annotator 2x2 confusion counts, agreement matrix, and Cohen's kappa."""
    # Map canonical item -> annotator_id -> list of directions (+1 or -1)
    item_votes: dict[tuple[str, str, str], dict[str, list[int]]] = defaultdict(
        lambda: defaultdict(list)
    )
    all_annotators: set[str] = set()

    for pair in pairs:
        if pair.annotator_id is None or any(_is_effective_tie(pair)):
            continue
        p_key, resp_a, resp_b, direction = _canonical_item_key(pair)
        item_votes[(p_key, resp_a, resp_b)][pair.annotator_id].append(direction)
        all_annotators.add(pair.annotator_id)

    annotator_ids = sorted(all_annotators)
    agreement_matrix: dict[str, dict[str, float | None]] = {
        a: {b: None for b in annotator_ids} for a in annotator_ids
    }
    cohen_kappa_matrix: dict[str, dict[str, float | None]] = {
        a: {b: None for b in annotator_ids} for a in annotator_ids
    }
    shared_counts: dict[str, dict[str, int]] = {
        a: {b: 0 for b in annotator_ids} for a in annotator_ids
    }

    # Diagonal: self-consistency rate across items judged by the annotator
    self_items: dict[str, int] = defaultdict(int)
    self_consistent: dict[str, int] = defaultdict(int)

    # Accumulate 2x2 cells for each pair (a < b)
    cell_counts: dict[tuple[str, str], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    # [both_first (+1,+1), both_second (-1,-1), a_first_b_second (+1,-1), a_second_b_first (-1,+1)]

    for votes_by_ann in item_votes.values():
        resolved: dict[str, int] = {}
        for ann, dirs in votes_by_ann.items():
            self_items[ann] += 1
            if len(set(dirs)) == 1:
                self_consistent[ann] += 1
            vote_sum = sum(dirs)
            if vote_sum > 0:
                resolved[ann] = 1
            elif vote_sum < 0:
                resolved[ann] = -1

        present = sorted(resolved)
        for i in range(len(present)):
            ann_a = present[i]
            dir_a = resolved[ann_a]
            for j in range(i + 1, len(present)):
                ann_b = present[j]
                dir_b = resolved[ann_b]
                counts = cell_counts[(ann_a, ann_b)]
                if dir_a == 1 and dir_b == 1:
                    counts[0] += 1
                elif dir_a == -1 and dir_b == -1:
                    counts[1] += 1
                elif dir_a == 1 and dir_b == -1:
                    counts[2] += 1
                else:
                    counts[3] += 1

    for ann in annotator_ids:
        total = self_items[ann]
        shared_counts[ann][ann] = total
        if total > 0:
            rate = round(self_consistent[ann] / total, 6)
            agreement_matrix[ann][ann] = rate
            cohen_kappa_matrix[ann][ann] = 1.0 if rate == 1.0 else rate

    pairwise_cells: list[AnnotatorPairConfusion] = []
    for (ann_a, ann_b), (both_first, both_second, a_first_b_second, a_second_b_first) in sorted(
        cell_counts.items()
    ):
        n = both_first + both_second + a_first_b_second + a_second_b_first
        if n == 0:
            continue
        p_obs = (both_first + both_second) / n
        p_a_first = (both_first + a_first_b_second) / n
        p_b_first = (both_first + a_second_b_first) / n
        p_exp = (p_a_first * p_b_first) + ((1.0 - p_a_first) * (1.0 - p_b_first))
        if abs(1.0 - p_exp) < 1e-12:
            kappa = 1.0 if p_obs == 1.0 else 0.0
        else:
            kappa = (p_obs - p_exp) / (1.0 - p_exp)

        agree_rounded = round(p_obs, 6)
        kappa_rounded = round(kappa, 6)

        agreement_matrix[ann_a][ann_b] = agree_rounded
        agreement_matrix[ann_b][ann_a] = agree_rounded
        cohen_kappa_matrix[ann_a][ann_b] = kappa_rounded
        cohen_kappa_matrix[ann_b][ann_a] = kappa_rounded
        shared_counts[ann_a][ann_b] = n
        shared_counts[ann_b][ann_a] = n

        pairwise_cells.append(
            AnnotatorPairConfusion(
                annotator_a=ann_a,
                annotator_b=ann_b,
                shared_items=n,
                both_first=both_first,
                both_second=both_second,
                a_first_b_second=a_first_b_second,
                a_second_b_first=a_second_b_first,
                agreement_rate=agree_rounded,
                cohen_kappa=kappa_rounded,
            )
        )

    most_disagreeing: tuple[str, str] | None = None
    if pairwise_cells:
        worst = min(
            pairwise_cells,
            key=lambda c: (c.agreement_rate, -c.shared_items, c.annotator_a, c.annotator_b),
        )
        if worst.agreement_rate < 1.0:
            most_disagreeing = (worst.annotator_a, worst.annotator_b)

    return AnnotatorConfusionMatrix(
        annotator_ids=annotator_ids,
        agreement_matrix=agreement_matrix,
        cohen_kappa_matrix=cohen_kappa_matrix,
        shared_counts=shared_counts,
        pairwise_cells=pairwise_cells,
        most_disagreeing_pair=most_disagreeing,
    )


@dataclass(frozen=True)
class DebiasedSubsetResult:
    """Result of automatic length-de-biased and cleaned subset sampling."""

    selected_pairs: list[PreferencePair]
    input_count: int
    dropped_ties: int
    dropped_flips: int
    dropped_duplicates: int
    dropped_cycles: int
    dropped_for_balance: int
    selected_count: int
    before_longer_chosen_rate: float
    after_longer_chosen_rate: float
    before_p_value: float
    after_p_value: float

    def to_summary_dict(self) -> dict[str, Any]:
        """Return JSON-serializable summary receipt without duplicating full pair texts."""
        return {
            "input_count": self.input_count,
            "dropped_ties": self.dropped_ties,
            "dropped_flips": self.dropped_flips,
            "dropped_duplicates": self.dropped_duplicates,
            "dropped_cycles": self.dropped_cycles,
            "dropped_for_balance": self.dropped_for_balance,
            "selected_count": self.selected_count,
            "selected_pair_ids": [p.pair_id for p in self.selected_pairs],
            "before_longer_chosen_rate": self.before_longer_chosen_rate,
            "after_longer_chosen_rate": self.after_longer_chosen_rate,
            "before_p_value": self.before_p_value,
            "after_p_value": self.after_p_value,
        }


def sample_debiased_subset(
    pairs: Iterable[PreferencePair],
    *,
    target_longer_rate: float = 0.5,
    max_pairs: int | None = None,
    drop_ties: bool = True,
    drop_flips: bool = True,
    deduplicate: bool = True,
    drop_cycles: bool = False,
    seed: int = 42,
) -> DebiasedSubsetResult:
    """Select a deterministic, length-balanced, cleaned subset of preference pairs."""
    if not 0.0 < target_longer_rate < 1.0:
        raise ValueError("target_longer_rate must be strictly between 0.0 and 1.0.")
    if max_pairs is not None and max_pairs < 0:
        raise ValueError("max_pairs must be non-negative or None.")

    pair_list = list(pairs)
    input_count = len(pair_list)
    cfg = AuditConfig()

    non_tie_input = [p for p in pair_list if not any(_is_effective_tie(p))]
    before_lb = _compute_length_bias(non_tie_input, cfg)

    # Step 1: filter ties/degenerate pairs
    dropped_ties = 0
    if drop_ties:
        candidates = non_tie_input
        dropped_ties = input_count - len(candidates)
    else:
        candidates = list(pair_list)

    # Step 2: drop contradictory label-flip groups and/or deduplicate consistent groups
    dropped_flips = 0
    dropped_duplicates = 0
    if drop_flips or deduplicate:
        grouped: dict[tuple[str, str, str], list[tuple[PreferencePair, int]]] = defaultdict(list)
        for pair in candidates:
            p_key, resp_a, resp_b, direction = _canonical_item_key(pair)
            grouped[(p_key, resp_a, resp_b)].append((pair, direction))

        filtered: list[PreferencePair] = []
        for entries in grouped.values():
            dirs = {d for _, d in entries}
            if drop_flips and len(dirs) > 1:
                dropped_flips += len(entries)
                continue
            if deduplicate and len(entries) > 1:
                # Deterministic preference: human source first, then smallest pair_id
                ordered = sorted(
                    (p for p, _ in entries),
                    key=lambda p: (0 if p.source == "human" else 1, p.pair_id),
                )
                filtered.append(ordered[0])
                dropped_duplicates += len(ordered) - 1
            else:
                filtered.extend(p for p, _ in entries)
        candidates = filtered

    # Step 3: optionally drop pairs participating in 3-cycles
    dropped_cycles = 0
    if drop_cycles and candidates:
        trans = detect_transitivity_violations(candidates)
        if trans.cycles:
            cycle_edges: set[tuple[str, str, str]] = set()
            for cyc in trans.cycles:
                a, b, c = cyc.cycle
                # Match against normalized prompt preview or full prompt via re-checking
                cycle_edges.add((a, b, cyc.prompt_preview))
                cycle_edges.add((b, c, cyc.prompt_preview))
                cycle_edges.add((c, a, cyc.prompt_preview))

            kept: list[PreferencePair] = []
            for pair in candidates:
                p_key = _prompt_key(pair)
                preview = p_key if len(p_key) <= 80 else p_key[:77] + "..."
                edge = (_normalize_text(pair.chosen), _normalize_text(pair.rejected), preview)
                if edge in cycle_edges:
                    dropped_cycles += 1
                else:
                    kept.append(pair)
            candidates = kept

    # Step 4: stratified length-balancing
    longer_pool: list[PreferencePair] = []
    shorter_pool: list[PreferencePair] = []
    equal_pool: list[PreferencePair] = []

    for pair in sorted(candidates, key=lambda p: p.pair_id):
        cw = _word_count(pair.chosen)
        rw = _word_count(pair.rejected)
        if cw > rw:
            longer_pool.append(pair)
        elif cw < rw:
            shorter_pool.append(pair)
        else:
            equal_pool.append(pair)

    rng = random.Random(seed)
    rng.shuffle(longer_pool)
    rng.shuffle(shorter_pool)
    rng.shuffle(equal_pool)

    l_avail = len(longer_pool)
    s_avail = len(shorter_pool)
    if l_avail > 0 and s_avail > 0:
        max_decisive = min(
            int(math.floor(l_avail / target_longer_rate)),
            int(math.floor(s_avail / (1.0 - target_longer_rate))),
        )
        if max_pairs is not None:
            max_decisive = min(max_decisive, max_pairs)
        n_longer = min(l_avail, int(round(max_decisive * target_longer_rate)))
        n_shorter = min(s_avail, max_decisive - n_longer)
    else:
        n_longer = 0
        n_shorter = 0

    remaining_cap = (
        len(equal_pool)
        if max_pairs is None
        else max(0, max_pairs - (n_longer + n_shorter))
    )
    n_equal = min(len(equal_pool), remaining_cap)

    selected = sorted(
        longer_pool[:n_longer] + shorter_pool[:n_shorter] + equal_pool[:n_equal],
        key=lambda p: p.pair_id,
    )
    dropped_for_balance = len(candidates) - len(selected)

    after_lb = _compute_length_bias(
        [p for p in selected if not any(_is_effective_tie(p))],
        cfg,
    )

    return DebiasedSubsetResult(
        selected_pairs=selected,
        input_count=input_count,
        dropped_ties=dropped_ties,
        dropped_flips=dropped_flips,
        dropped_duplicates=dropped_duplicates,
        dropped_cycles=dropped_cycles,
        dropped_for_balance=dropped_for_balance,
        selected_count=len(selected),
        before_longer_chosen_rate=before_lb.longer_chosen_rate,
        after_longer_chosen_rate=after_lb.longer_chosen_rate,
        before_p_value=before_lb.p_value,
        after_p_value=after_lb.p_value,
    )


def build_benchmark_dataset(num_pairs: int = 1000, seed: int = 42) -> list[PreferencePair]:
    """Generate a deterministic stress dataset with length bias, 3-cycles, ties, and multi-annotator overlaps."""
    if num_pairs < 12:
        raise ValueError("num_pairs must be at least 12.")

    rng = random.Random(seed)
    annotators = ["ann_1", "ann_2", "ann_3", "judge_a", "judge_b"]
    pairs: list[PreferencePair] = []
    idx = 0

    # Inject 5 prompts with explicit A > B > C > A transitivity cycles (15 pairs)
    for c_idx in range(5):
        prompt = f"Benchmark cycle prompt {c_idx}"
        resp_a = f"Candidate alpha response for prompt {c_idx} with moderate detail."
        resp_b = f"Candidate beta response for prompt {c_idx}."
        resp_c = (
            f"Candidate gamma response for prompt {c_idx} providing extended explanation "
            f"and extra commentary."
        )
        triad_edges = [(resp_a, resp_b), (resp_b, resp_c), (resp_c, resp_a)]
        for chosen, rejected in triad_edges:
            if idx >= num_pairs:
                break
            pairs.append(
                PreferencePair(
                    pair_id=f"bench_{idx:05d}",
                    prompt=prompt,
                    chosen=chosen,
                    rejected=rejected,
                    source="human" if idx % 2 == 0 else "synthetic",
                    annotator_id=annotators[idx % len(annotators)],
                )
            )
            idx += 1

    # Generate remaining pairs across 200 prompts:
    # - 75% of prompts have longer ground-truth preference, 25% shorter
    # - 15% of prompts are contentious (annotators disagree), 85% are consistent
    num_prompts = 200
    prompt_prefers_long = [((p % 4) != 0) for p in range(num_prompts)]
    prompt_is_contentious = [(p % 7 == 0) for p in range(num_prompts)]

    short_tmpl = "Concise answer {k}."
    long_tmpl = (
        "Detailed explanation number {k} with thorough step by step reasoning and "
        "additional clarifying context for the prompt."
    )
    while idx < num_pairs:
        prompt_id = idx % num_prompts
        prompt = f"Benchmark prompt {prompt_id}"
        ann = annotators[rng.randrange(len(annotators))]
        source = "human" if ann.startswith("ann_") else "synthetic"
        short_resp = short_tmpl.format(k=prompt_id)
        long_resp = long_tmpl.format(k=prompt_id)

        is_tie = (idx % 25 == 0)
        choose_long = prompt_prefers_long[prompt_id]
        if prompt_is_contentious[prompt_id] and rng.random() < 0.35:
            choose_long = not choose_long
        chosen, rejected = (long_resp, short_resp) if choose_long else (short_resp, long_resp)

        pairs.append(
            PreferencePair(
                pair_id=f"bench_{idx:05d}",
                prompt=prompt,
                chosen=chosen,
                rejected=rejected,
                source=source,
                annotator_id=ann,
                is_tie=is_tie,
            )
        )
        idx += 1

    return pairs


def run_benchmark(num_pairs: int = 1000, seed: int = 42) -> dict[str, Any]:
    """Run a deterministic end-to-end scale benchmark and return JSON receipts."""
    pairs = build_benchmark_dataset(num_pairs=num_pairs, seed=seed)

    t0 = time.perf_counter()
    audit_report = audit_preference_pairs(pairs)
    t1 = time.perf_counter()
    transitivity_report = detect_transitivity_violations(pairs)
    t2 = time.perf_counter()
    confusion_matrix = compute_annotator_confusion_matrix(pairs)
    t3 = time.perf_counter()
    debiased = sample_debiased_subset(pairs, drop_cycles=True, seed=seed)
    t4 = time.perf_counter()

    audit_ms = (t1 - t0) * 1000.0
    trans_ms = (t2 - t1) * 1000.0
    cm_ms = (t3 - t2) * 1000.0
    sample_ms = (t4 - t3) * 1000.0
    total_ms = (t4 - t0) * 1000.0
    throughput = (num_pairs / (total_ms / 1000.0)) if total_ms > 0.0 else 0.0

    return {
        "benchmark": "pref_pair_auditor_stress",
        "num_pairs": num_pairs,
        "seed": seed,
        "timings_ms": {
            "audit": round(audit_ms, 3),
            "transitivity": round(trans_ms, 3),
            "confusion_matrix": round(cm_ms, 3),
            "debiased_sampler": round(sample_ms, 3),
            "total": round(total_ms, 3),
        },
        "throughput_pairs_per_sec": round(throughput, 1),
        "receipts": {
            "audit_warnings": len(audit_report.warnings),
            "cycles_detected": transitivity_report.cycle_count,
            "transitivity_violation_rate": transitivity_report.violation_rate,
            "bt_pair_accuracy": transitivity_report.bt_pair_accuracy,
            "annotators": len(confusion_matrix.annotator_ids),
            "annotator_pairs_compared": len(confusion_matrix.pairwise_cells),
            "before_longer_chosen_rate": debiased.before_longer_chosen_rate,
            "after_longer_chosen_rate": debiased.after_longer_chosen_rate,
            "selected_count": debiased.selected_count,
        },
    }
