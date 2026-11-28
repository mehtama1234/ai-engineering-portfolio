"""Production extensions: numeric/entity contradiction detection, XSS-safe HTML diffing, and benchmarking."""

from __future__ import annotations

import difflib
import html
import random
import re
import time
from dataclasses import dataclass
from typing import Any, Sequence

from .core import (
    NEGATION_TOKENS,
    STOPWORDS,
    SourceSpan,
    VerificationConfig,
    VerificationReport,
    verify_answer,
)

# Structured numeric regex capturing optional sign, currency prefix, digits/commas/decimals, and optional unit suffix.
_STRUCTURED_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?P<sign>[+-])?"
    r"(?P<currency>[$€£])?"
    r"(?P<value>\d+(?:,\d{3})*(?:\.\d+)?)"
    r"(?P<unit>%|ms|us|ns|s|sec|secs|min|mins|hr|hrs|kb|mb|gb|tb|k|m|b|bn|x)?"
    r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)

_WORD_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*")
_DIFF_TOKEN_RE = re.compile(r"\s+|[A-Za-z0-9_]+(?:[.'%/:-][A-Za-z0-9_]+)*%?|[^\w\s]")
_CLAUSE_SPLIT_RE = re.compile(r"(?:[,;]+|\b(?:whereas|while|but|although|though|however)\b)", re.IGNORECASE)

# Multi-word or single-word capitalized entity spans (including acronyms and hyphenated identifiers).
_ENTITY_RE = re.compile(
    r"\b(?:[A-Z]{2,}(?:-[A-Z0-9]+)*|[A-Z][a-z]+(?:[A-Z][a-z0-9]*)*(?:\s+[A-Z][a-z]+(?:[A-Z][a-z0-9]*)*)*)\b"
)

# Common sentence-initial or generic capitalized nouns/words that should not be treated as named entities
# when they appear only at the start of a sentence.
_NON_ENTITY_STARTERS: frozenset[str] = frozenset(
    {
        "a",
        "after",
        "all",
        "although",
        "an",
        "and",
        "any",
        "as",
        "at",
        "average",
        "because",
        "before",
        "both",
        "but",
        "by",
        "cache",
        "checkpoints",
        "client",
        "cost",
        "costs",
        "count",
        "data",
        "database",
        "during",
        "each",
        "error",
        "errors",
        "every",
        "failure",
        "failures",
        "for",
        "from",
        "growth",
        "here",
        "however",
        "if",
        "in",
        "it",
        "its",
        "latency",
        "many",
        "maximum",
        "mean",
        "median",
        "memory",
        "minimum",
        "most",
        "neither",
        "never",
        "no",
        "none",
        "nor",
        "not",
        "number",
        "of",
        "on",
        "only",
        "or",
        "overall",
        "per",
        "profit",
        "rate",
        "result",
        "results",
        "retry",
        "revenue",
        "score",
        "scores",
        "server",
        "service",
        "several",
        "since",
        "size",
        "some",
        "speed",
        "such",
        "system",
        "that",
        "the",
        "their",
        "there",
        "therefore",
        "these",
        "they",
        "this",
        "those",
        "though",
        "throughput",
        "time",
        "to",
        "total",
        "unless",
        "until",
        "usage",
        "user",
        "users",
        "value",
        "values",
        "we",
        "when",
        "where",
        "whereas",
        "while",
        "with",
        "without",
    }
)

# Symmetric directional / polarity antonym pairs for contradiction detection.
_ANTONYM_PAIRS: tuple[tuple[str, str], ...] = (
    ("increased", "decreased"),
    ("increase", "decrease"),
    ("increases", "decreases"),
    ("increasing", "decreasing"),
    ("rose", "fell"),
    ("rise", "fall"),
    ("rises", "falls"),
    ("grew", "shrank"),
    ("grow", "shrink"),
    ("higher", "lower"),
    ("more", "less"),
    ("above", "below"),
    ("over", "under"),
    ("before", "after"),
    ("faster", "slower"),
    ("enabled", "disabled"),
    ("enable", "disable"),
    ("allowed", "denied"),
    ("allowed", "blocked"),
    ("allow", "deny"),
    ("passed", "failed"),
    ("pass", "fail"),
    ("gained", "lost"),
    ("gain", "loss"),
    ("exceeded", "missed"),
    ("up", "down"),
    ("true", "false"),
    ("yes", "no"),
    ("required", "optional"),
    ("added", "removed"),
    ("expanded", "reduced"),
    ("improved", "degraded"),
)

_ANTONYM_MAP: dict[str, set[str]] = {}
for _a, _b in _ANTONYM_PAIRS:
    _ANTONYM_MAP.setdefault(_a, set()).add(_b)
    _ANTONYM_MAP.setdefault(_b, set()).add(_a)

_UNIT_NORMALIZATION: dict[str, str] = {
    "sec": "s",
    "secs": "s",
    "min": "min",
    "mins": "min",
    "hr": "hr",
    "hrs": "hr",
}


@dataclass(frozen=True)
class NumericMention:
    """A structured numeric mention extracted with its local lexical context."""

    raw: str
    value: float
    unit: str
    start: int
    end: int
    left_context: tuple[str, ...]
    right_context: tuple[str, ...]

    @property
    def context_tokens(self) -> tuple[str, ...]:
        return self.left_context + self.right_context

    def to_dict(self) -> dict[str, Any]:
        return {
            "raw": self.raw,
            "value": self.value,
            "unit": self.unit,
            "start": self.start,
            "end": self.end,
            "left_context": list(self.left_context),
            "right_context": list(self.right_context),
        }


@dataclass(frozen=True)
class EntityMention:
    """A named entity or technical identifier extracted with its local lexical context."""

    text: str
    normalized: str
    start: int
    end: int
    left_context: tuple[str, ...]
    right_context: tuple[str, ...]

    @property
    def context_tokens(self) -> tuple[str, ...]:
        return self.left_context + self.right_context

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "normalized": self.normalized,
            "start": self.start,
            "end": self.end,
            "left_context": list(self.left_context),
            "right_context": list(self.right_context),
        }


@dataclass(frozen=True)
class ContradictionFinding:
    """A single numeric, entity, or negation/polarity contradiction finding."""

    kind: str
    severity: str
    claim_fragment: str
    source_fragment: str
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "severity": self.severity,
            "claim_fragment": self.claim_fragment,
            "source_fragment": self.source_fragment,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class ContradictionReport:
    """Structured contradiction analysis between a claim sentence and a source span."""

    has_contradiction: bool
    contradiction_score: float
    findings: tuple[ContradictionFinding, ...]
    claim_numbers: tuple[NumericMention, ...]
    source_numbers: tuple[NumericMention, ...]
    claim_entities: tuple[EntityMention, ...]
    source_entities: tuple[EntityMention, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "has_contradiction": self.has_contradiction,
            "contradiction_score": round(self.contradiction_score, 4),
            "findings": [f.to_dict() for f in self.findings],
            "claim_numbers": [n.to_dict() for n in self.claim_numbers],
            "source_numbers": [n.to_dict() for n in self.source_numbers],
            "claim_entities": [e.to_dict() for e in self.claim_entities],
            "source_entities": [e.to_dict() for e in self.source_entities],
        }


def _norm_word(word: str) -> str:
    low = word.lower().strip(".,;:!?\"'()")
    if len(low) > 4 and low.endswith("ies"):
        return low[:-3] + "y"
    if len(low) > 4 and low.endswith("ing") and not low.endswith("thing"):
        return low[:-3]
    if len(low) > 4 and low.endswith("ed") and low not in {"failed", "exceed"}:
        return low[:-2]
    if len(low) > 3 and low.endswith("s") and not low.endswith(("ss", "us", "is")):
        return low[:-1]
    return low


def _context_window(text: str, start: int, end: int, radius: int = 4) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Extract normalized non-stopword context tokens within `radius` words on each side."""
    # Bound context at clause punctuation so adjacent clauses do not bleed into each other.
    left_slice = text[:start]
    right_slice = text[end:]

    left_boundary = max(left_slice.rfind(","), left_slice.rfind(";"), left_slice.rfind("."))
    if left_boundary != -1:
        left_slice = left_slice[left_boundary + 1 :]

    right_boundaries = [idx for idx in (right_slice.find(","), right_slice.find(";"), right_slice.find(".")) if idx != -1]
    if right_boundaries:
        right_slice = right_slice[: min(right_boundaries)]

    left_raw = _WORD_TOKEN_RE.findall(left_slice)
    right_raw = _WORD_TOKEN_RE.findall(right_slice)

    left_tokens = tuple(
        _norm_word(tok)
        for tok in left_raw
        if tok.lower() not in STOPWORDS and tok.lower() not in NEGATION_TOKENS and not tok.isdigit()
    )[-radius:]
    right_tokens = tuple(
        _norm_word(tok)
        for tok in right_raw
        if tok.lower() not in STOPWORDS and tok.lower() not in NEGATION_TOKENS and not tok.isdigit()
    )[:radius]
    return left_tokens, right_tokens


def extract_numeric_mentions(text: str) -> tuple[NumericMention, ...]:
    """Extract structured numeric mentions with normalized values, units, and local context."""
    mentions: list[NumericMention] = []
    for match in _STRUCTURED_NUMBER_RE.finditer(text):
        raw = match.group(0)
        sign = match.group("sign") or ""
        currency = match.group("currency") or ""
        val_str = match.group("value").replace(",", "")
        unit_raw = (match.group("unit") or "").lower()
        unit = _UNIT_NORMALIZATION.get(unit_raw, unit_raw)
        if currency and not unit:
            unit = currency
        elif currency and unit:
            unit = f"{currency}{unit}"

        try:
            numeric_val = float(f"{sign}{val_str}")
        except ValueError:
            continue

        left_ctx, right_ctx = _context_window(text, match.start(), match.end(), radius=4)
        mentions.append(
            NumericMention(
                raw=raw,
                value=numeric_val,
                unit=unit,
                start=match.start(),
                end=match.end(),
                left_context=left_ctx,
                right_context=right_ctx,
            )
        )
    return tuple(mentions)


def extract_entity_mentions(text: str) -> tuple[EntityMention, ...]:
    """Extract proper nouns and technical identifiers with local lexical context."""
    mentions: list[EntityMention] = []
    for match in _ENTITY_RE.finditer(text):
        raw = match.group(0).strip()
        if not raw:
            continue
        start, end = match.start(), match.end()
        # Determine whether this match is at the very beginning of a sentence.
        prefix = text[:start].rstrip()
        at_sentence_start = (not prefix) or prefix.endswith((".", "!", "?", "\n"))

        words = raw.split()
        # Filter out generic sentence-initial words unless multi-word or ALL-CAPS acronym.
        if at_sentence_start and len(words) == 1:
            if not raw.isupper() and raw.lower() in _NON_ENTITY_STARTERS:
                continue
        if len(words) == 1 and raw.lower() in STOPWORDS:
            continue

        # Strip leading generic starter from a multi-word sentence-initial capture (e.g. "The Redis" -> "Redis").
        if at_sentence_start and len(words) > 1 and words[0].lower() in _NON_ENTITY_STARTERS:
            trimmed = " ".join(words[1:])
            offset = raw.find(trimmed)
            raw = trimmed
            start += offset

        normalized = raw.lower()
        left_ctx, right_ctx = _context_window(text, start, end, radius=4)
        mentions.append(
            EntityMention(
                text=raw,
                normalized=normalized,
                start=start,
                end=end,
                left_context=left_ctx,
                right_context=right_ctx,
            )
        )
    return tuple(mentions)


def _jaccard(a: Sequence[str], b: Sequence[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _overlap_score(a: Sequence[str], b: Sequence[str]) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def _same_numeric_value(a: NumericMention, b: NumericMention) -> bool:
    return abs(a.value - b.value) <= 1e-9 and a.unit == b.unit


def _detect_numeric_contradictions(
    claim_nums: Sequence[NumericMention],
    source_nums: Sequence[NumericMention],
) -> list[ContradictionFinding]:
    findings: list[ContradictionFinding] = []
    if not claim_nums or not source_nums:
        return findings

    # 1. Context-aligned comparison: for each claim number, find the source number whose
    #    local context best matches the claim number's local context.
    for cn in claim_nums:
        best_ctx_sn: NumericMention | None = None
        best_ctx_sim = 0.0
        for sn in source_nums:
            # Weight left context slightly higher because entity/metric typically precedes its number.
            left_sim = _overlap_score(cn.left_context, sn.left_context)
            full_sim = _overlap_score(cn.context_tokens, sn.context_tokens)
            sim = 0.6 * left_sim + 0.4 * full_sim
            if sim > best_ctx_sim:
                best_ctx_sim = sim
                best_ctx_sn = sn

        if best_ctx_sn is None or best_ctx_sim < 0.35:
            continue

        if _same_numeric_value(cn, best_ctx_sn):
            continue

        # Check whether the claim's numeric value appears elsewhere in the source (a swap/rebinding).
        appears_elsewhere = any(_same_numeric_value(cn, sn) for sn in source_nums)
        if appears_elsewhere:
            findings.append(
                ContradictionFinding(
                    kind="numeric_swap",
                    severity="high",
                    claim_fragment=cn.raw,
                    source_fragment=best_ctx_sn.raw,
                    detail=(
                        f"Numeric value {cn.raw!r} is bound to context {list(cn.left_context or cn.context_tokens)}, "
                        f"where source states {best_ctx_sn.raw!r} (value appears under a different context in source)."
                    ),
                )
            )
        elif abs(cn.value - best_ctx_sn.value) <= 1e-9 and cn.unit != best_ctx_sn.unit:
            findings.append(
                ContradictionFinding(
                    kind="numeric_mismatch",
                    severity="high",
                    claim_fragment=cn.raw,
                    source_fragment=best_ctx_sn.raw,
                    detail=(
                        f"Unit mismatch for value {cn.value:g}: claim uses {cn.unit or 'unitless'!r} "
                        f"({cn.raw!r}) vs source {best_ctx_sn.unit or 'unitless'!r} ({best_ctx_sn.raw!r})."
                    ),
                )
            )
        else:
            findings.append(
                ContradictionFinding(
                    kind="numeric_mismatch",
                    severity="high",
                    claim_fragment=cn.raw,
                    source_fragment=best_ctx_sn.raw,
                    detail=(
                        f"Numeric value mismatch: claim states {cn.raw!r} where source states {best_ctx_sn.raw!r} "
                        f"for matching context."
                    ),
                )
            )

    # 2. Explicit order-swap check for paired ranges (e.g. "from 10% to 25%" vs "from 25% to 10%")
    if not findings and len(claim_nums) >= 2 and len(source_nums) >= 2:
        for i in range(len(claim_nums) - 1):
            c1, c2 = claim_nums[i], claim_nums[i + 1]
            if _same_numeric_value(c1, c2):
                continue
            for j in range(len(source_nums) - 1):
                s1, s2 = source_nums[j], source_nums[j + 1]
                if _same_numeric_value(c1, s2) and _same_numeric_value(c2, s1):
                    # Verify shared directional/range context tokens around the pair.
                    pair_ctx_claim = set(c1.context_tokens) | set(c2.context_tokens)
                    pair_ctx_source = set(s1.context_tokens) | set(s2.context_tokens)
                    if pair_ctx_claim & pair_ctx_source:
                        findings.append(
                            ContradictionFinding(
                                kind="numeric_swap",
                                severity="high",
                                claim_fragment=f"{c1.raw} ... {c2.raw}",
                                source_fragment=f"{s1.raw} ... {s2.raw}",
                                detail=(
                                    f"Swapped numeric order: claim has ({c1.raw}, {c2.raw}) "
                                    f"while source has ({s1.raw}, {s2.raw})."
                                ),
                            )
                        )
                        break

    return findings


def _detect_entity_contradictions(
    claim_entities: Sequence[EntityMention],
    source_entities: Sequence[EntityMention],
) -> list[ContradictionFinding]:
    findings: list[ContradictionFinding] = []
    if not claim_entities or not source_entities:
        return findings

    source_by_norm: dict[str, list[EntityMention]] = {}
    for se in source_entities:
        source_by_norm.setdefault(se.normalized, []).append(se)

    claim_norms = {ce.normalized for ce in claim_entities}
    source_norms = set(source_by_norm.keys())

    # 1. Entity swap: both entities exist in source, but their surrounding predicate/object context is swapped.
    for ce in claim_entities:
        if ce.normalized not in source_norms:
            continue
        best_other_se: EntityMention | None = None
        best_other_sim = 0.0
        same_entity_best_sim = 0.0

        for se in source_entities:
            # Exclude entity names themselves from context comparison to isolate predicate/object roles.
            c_ctx = [t for t in ce.context_tokens if t not in claim_norms and t not in source_norms]
            s_ctx = [t for t in se.context_tokens if t not in claim_norms and t not in source_norms]
            sim = _overlap_score(c_ctx, s_ctx)
            if se.normalized == ce.normalized:
                same_entity_best_sim = max(same_entity_best_sim, sim)
            elif sim > best_other_sim:
                best_other_sim = sim
                best_other_se = se

        if best_other_se is not None and best_other_sim >= 0.5 and best_other_sim > same_entity_best_sim + 0.15:
            findings.append(
                ContradictionFinding(
                    kind="entity_swap",
                    severity="high",
                    claim_fragment=ce.text,
                    source_fragment=best_other_se.text,
                    detail=(
                        f"Entity {ce.text!r} in claim occupies the role of {best_other_se.text!r} in source."
                    ),
                )
            )

    # 2. Direct subject-object swap (e.g. "Alpha acquired Beta" vs "Beta acquired Alpha")
    if not findings and len(claim_entities) >= 2 and len(source_entities) >= 2:
        for i in range(len(claim_entities) - 1):
            ce1, ce2 = claim_entities[i], claim_entities[i + 1]
            if ce1.normalized == ce2.normalized:
                continue
            for j in range(len(source_entities) - 1):
                se1, se2 = source_entities[j], source_entities[j + 1]
                if ce1.normalized == se2.normalized and ce2.normalized == se1.normalized:
                    between_claim = set(ce1.right_context) & set(ce2.left_context)
                    between_source = set(se1.right_context) & set(se2.left_context)
                    if between_claim & between_source:
                        findings.append(
                            ContradictionFinding(
                                kind="entity_swap",
                                severity="high",
                                claim_fragment=f"{ce1.text} ... {ce2.text}",
                                source_fragment=f"{se1.text} ... {se2.text}",
                                detail=(
                                    f"Swapped entity roles: claim orders ({ce1.text}, {ce2.text}) "
                                    f"while source orders ({se1.text}, {se2.text})."
                                ),
                            )
                        )
                        break

    # 3. Entity substitution: claim introduces an entity absent from source in the same context as a source entity.
    unmatched_claim = [ce for ce in claim_entities if ce.normalized not in source_norms]
    unmatched_source = [se for se in source_entities if se.normalized not in claim_norms]
    for ce in unmatched_claim:
        best_se: EntityMention | None = None
        best_sim = 0.0
        for se in unmatched_source:
            sim = _overlap_score(ce.context_tokens, se.context_tokens)
            if sim > best_sim:
                best_sim = sim
                best_se = se
        if best_se is not None and best_sim >= 0.45:
            findings.append(
                ContradictionFinding(
                    kind="entity_mismatch",
                    severity="high",
                    claim_fragment=ce.text,
                    source_fragment=best_se.text,
                    detail=(
                        f"Entity substitution: claim names {ce.text!r} where source names {best_se.text!r}."
                    ),
                )
            )

    return findings


def _clause_tokens(clause: str) -> tuple[list[str], bool]:
    raw_words = _WORD_TOKEN_RE.findall(clause)
    negated = any(w.lower() in NEGATION_TOKENS for w in raw_words)
    content = [
        _norm_word(w)
        for w in raw_words
        if w.lower() not in STOPWORDS and w.lower() not in NEGATION_TOKENS
    ]
    return content, negated


def _detect_negation_and_antonym_contradictions(
    claim_text: str,
    source_text: str,
) -> list[ContradictionFinding]:
    findings: list[ContradictionFinding] = []
    claim_clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(claim_text) if c.strip()]
    source_clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(source_text) if c.strip()]
    if not claim_clauses or not source_clauses:
        return findings

    for c_clause in claim_clauses:
        c_tokens, c_neg = _clause_tokens(c_clause)
        if not c_tokens:
            continue
        best_s_clause = ""
        best_s_tokens: list[str] = []
        best_s_neg = False
        best_overlap = 0.0

        for s_clause in source_clauses:
            s_tokens, s_neg = _clause_tokens(s_clause)
            ov = _overlap_score(c_tokens, s_tokens)
            if ov > best_overlap:
                best_overlap = ov
                best_s_clause = s_clause
                best_s_tokens = s_tokens
                best_s_neg = s_neg

        if best_overlap >= 0.45 and c_neg != best_s_neg:
            findings.append(
                ContradictionFinding(
                    kind="negation_conflict",
                    severity="high",
                    claim_fragment=c_clause,
                    source_fragment=best_s_clause,
                    detail="Negation polarity in claim clause contradicts the aligned source clause.",
                )
            )
            continue

        # Check directional / polarity antonyms when the rest of the clause aligns.
        c_raw_lower = {w.lower() for w in _WORD_TOKEN_RE.findall(c_clause)}
        s_raw_lower = {w.lower() for w in _WORD_TOKEN_RE.findall(best_s_clause)}
        if best_overlap >= 0.35:
            found_antonym = False
            for cw in sorted(c_raw_lower):
                opposites = _ANTONYM_MAP.get(cw)
                if not opposites:
                    continue
                matched_opp = sorted(opposites & s_raw_lower)
                if matched_opp and cw not in s_raw_lower:
                    # Only flag if negation didn't cancel out the antonym flip (e.g. "did not increase" vs "decreased").
                    if c_neg == best_s_neg:
                        findings.append(
                            ContradictionFinding(
                                kind="negation_conflict",
                                severity="high",
                                claim_fragment=cw,
                                source_fragment=matched_opp[0],
                                detail=(
                                    f"Directional/polarity antonym conflict: claim uses {cw!r} "
                                    f"while source uses {matched_opp[0]!r}."
                                ),
                            )
                        )
                        found_antonym = True
                        break
            if found_antonym:
                continue

    return findings


def detect_contradictions(claim_text: str, source_text: str) -> ContradictionReport:
    """Detect numeric swaps/mismatches, entity swaps/substitutions, and negation/antonym conflicts."""
    claim_nums = extract_numeric_mentions(claim_text)
    source_nums = extract_numeric_mentions(source_text)
    claim_entities = extract_entity_mentions(claim_text)
    source_entities = extract_entity_mentions(source_text)

    findings: list[ContradictionFinding] = []
    findings.extend(_detect_numeric_contradictions(claim_nums, source_nums))
    findings.extend(_detect_entity_contradictions(claim_entities, source_entities))
    findings.extend(_detect_negation_and_antonym_contradictions(claim_text, source_text))

    # Deduplicate identical findings deterministically while preserving order.
    deduped: list[ContradictionFinding] = []
    seen_keys: set[tuple[str, str, str]] = set()
    for f in findings:
        key = (f.kind, f.claim_fragment, f.source_fragment)
        if key not in seen_keys:
            seen_keys.add(key)
            deduped.append(f)

    has_contradiction = len(deduped) > 0
    # Monotonic bounded score in [0.0, 1.0].
    contradiction_score = min(1.0, len(deduped) * 0.5) if has_contradiction else 0.0

    return ContradictionReport(
        has_contradiction=has_contradiction,
        contradiction_score=contradiction_score,
        findings=tuple(deduped),
        claim_numbers=claim_nums,
        source_numbers=source_nums,
        claim_entities=claim_entities,
        source_entities=source_entities,
    )


_DEFAULT_DIFF_STYLE = (
    "<style>"
    ".cv-diff{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;border:1px solid #d0d7de;"
    "border-radius:6px;padding:12px;margin:8px 0;background:#fff;color:#24292f;}"
    ".cv-panel{margin:4px 0;line-height:1.5;}"
    ".cv-label{font-weight:600;margin-right:6px;}"
    ".cv-claim-added{background:#ffdce0;color:#82071e;text-decoration:none;padding:1px 3px;border-radius:3px;}"
    ".cv-source-removed{background:#dafbe1;color:#116329;text-decoration:none;padding:1px 3px;border-radius:3px;}"
    ".cv-contradiction{background:#fff8c5;color:#9a6700;border-bottom:2px solid #d1242f;padding:1px 3px;border-radius:3px;}"
    ".cv-findings{margin:8px 0 0 18px;padding:0;font-size:0.9em;color:#57606a;}"
    "</style>"
)


def _escape_html(text: str) -> str:
    return html.escape(text, quote=True)


def render_html_diff(
    claim_text: str,
    source_text: str,
    *,
    findings: Sequence[ContradictionFinding] | None = None,
    include_style: bool = False,
) -> str:
    """Render an XSS-safe HTML diff highlighting claim vs source differences and contradictions.

    All untrusted text (claim, source, and finding fragments/details) is strictly escaped with
    ``html.escape(..., quote=True)`` before wrapping in allow-listed markup tags.
    """
    active_findings: tuple[ContradictionFinding, ...]
    if findings is None:
        active_findings = detect_contradictions(claim_text, source_text).findings
    else:
        active_findings = tuple(findings)

    contradiction_claim_tokens = {
        tok.lower()
        for f in active_findings
        for tok in _DIFF_TOKEN_RE.findall(f.claim_fragment)
        if tok.strip()
    }
    contradiction_source_tokens = {
        tok.lower()
        for f in active_findings
        for tok in _DIFF_TOKEN_RE.findall(f.source_fragment)
        if tok.strip()
    }

    claim_tokens = _DIFF_TOKEN_RE.findall(claim_text)
    source_tokens = _DIFF_TOKEN_RE.findall(source_text)

    matcher = difflib.SequenceMatcher(
        a=[t.lower() for t in source_tokens],
        b=[t.lower() for t in claim_tokens],
        autojunk=False,
    )

    claim_parts: list[str] = []
    source_parts: list[str] = []

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        s_chunk = "".join(source_tokens[i1:i2])
        c_chunk = "".join(claim_tokens[j1:j2])

        if tag == "equal":
            # Even when tokens match lexically, highlight if part of a detected swap contradiction.
            s_escaped = _escape_html(s_chunk)
            c_escaped = _escape_html(c_chunk)
            if any(t.lower() in contradiction_claim_tokens for t in claim_tokens[j1:j2] if t.strip()):
                claim_parts.append(f'<mark class="cv-contradiction">{c_escaped}</mark>')
            else:
                claim_parts.append(f'<span class="cv-equal">{c_escaped}</span>')
            if any(t.lower() in contradiction_source_tokens for t in source_tokens[i1:i2] if t.strip()):
                source_parts.append(f'<mark class="cv-contradiction">{s_escaped}</mark>')
            else:
                source_parts.append(f'<span class="cv-equal">{s_escaped}</span>')
        elif tag == "replace":
            c_escaped = _escape_html(c_chunk)
            s_escaped = _escape_html(s_chunk)
            c_cls = (
                "cv-contradiction"
                if any(t.lower() in contradiction_claim_tokens for t in claim_tokens[j1:j2] if t.strip())
                else "cv-claim-added"
            )
            claim_parts.append(f'<ins class="{c_cls}">{c_escaped}</ins>')
            source_parts.append(f'<del class="cv-source-removed">{s_escaped}</del>')
        elif tag == "insert":
            c_escaped = _escape_html(c_chunk)
            claim_parts.append(f'<ins class="cv-claim-added">{c_escaped}</ins>')
        elif tag == "delete":
            s_escaped = _escape_html(s_chunk)
            source_parts.append(f'<del class="cv-source-removed">{s_escaped}</del>')

    findings_html = ""
    if active_findings:
        items = "".join(
            f'<li data-kind="{_escape_html(f.kind)}" data-severity="{_escape_html(f.severity)}">'
            f'<strong>{_escape_html(f.kind)}</strong>: {_escape_html(f.detail)}'
            f"</li>"
            for f in active_findings
        )
        findings_html = f'<ul class="cv-findings">{items}</ul>'

    style_prefix = _DEFAULT_DIFF_STYLE if include_style else ""
    return (
        f'{style_prefix}<div class="cv-diff">'
        f'<div class="cv-panel cv-claim"><span class="cv-label">Claim:</span>{"".join(claim_parts)}</div>'
        f'<div class="cv-panel cv-source"><span class="cv-label">Source:</span>{"".join(source_parts)}</div>'
        f"{findings_html}"
        f"</div>"
    )


def render_report_html(
    report: VerificationReport,
    spans: Sequence[SourceSpan],
    *,
    include_style: bool = True,
) -> str:
    """Render a full VerificationReport as an XSS-safe HTML summary with per-claim diffs."""
    span_by_id = {sp.span_id: sp for sp in spans}
    sections: list[str] = []
    for claim in report.claims:
        source_text = ""
        if claim.best_match and claim.best_match.span_id in span_by_id:
            source_text = span_by_id[claim.best_match.span_id].text
        elif claim.best_match:
            source_text = claim.best_match.matched_quote

        c_report = detect_contradictions(claim.clean_text, source_text) if source_text else None
        diff_html = render_html_diff(
            claim.clean_text,
            source_text,
            findings=c_report.findings if c_report else (),
            include_style=False,
        )
        status_escaped = _escape_html(claim.status)
        sections.append(
            f'<section class="cv-claim-report" data-status="{status_escaped}" data-index="{claim.claim_index}">'
            f'<h3>Claim #{claim.claim_index} ({status_escaped})</h3>'
            f"{diff_html}"
            f"</section>"
        )

    style_prefix = _DEFAULT_DIFF_STYLE if include_style else ""
    return f'{style_prefix}<div class="cv-report">{"".join(sections)}</div>'


def run_benchmark(
    num_claims: int = 120,
    num_spans: int = 40,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark and return JSON receipts."""
    if num_claims < 1 or num_spans < 1:
        raise ValueError("num_claims and num_spans must be >= 1.")

    rng = random.Random(seed)
    entities_a = ["Atlas", "Boreal", "Cobalt", "Delta", "Helios", "Kestrel", "Nova", "Orion"]
    entities_b = ["Pulse", "Quartz", "Relay", "Stratos", "Titan", "Vector", "Vertex", "Zephyr"]
    metrics = ["latency", "throughput", "memory usage", "error rate", "cache hit ratio"]

    spans: list[SourceSpan] = []
    span_templates: list[tuple[str, str, str, int, int]] = []
    for idx in range(num_spans):
        e1 = entities_a[idx % len(entities_a)]
        e2 = entities_b[idx % len(entities_b)]
        metric = metrics[idx % len(metrics)]
        v1 = rng.randint(10, 45)
        v2 = rng.randint(50, 95)
        span_id = f"s{idx + 1}"
        text = (
            f"{e1} improved {metric} by {v1}% while {e2} improved {metric} by {v2}%, "
            f"and the rollout did not cause service downtime."
        )
        spans.append(SourceSpan(doc_id=f"doc-{(idx // 5) + 1}", span_id=span_id, text=text))
        span_templates.append((span_id, e1, e2, v1, v2))

    claim_sentences: list[str] = []
    claim_pairs: list[tuple[str, str]] = []
    for idx in range(num_claims):
        span_id, e1, e2, v1, v2 = span_templates[idx % num_spans]
        metric = metrics[(idx % num_spans) % len(metrics)]
        source_text = spans[idx % num_spans].text
        mode = idx % 5
        if mode == 0:
            # Exact supported claim
            claim = f"{e1} improved {metric} by {v1}% while {e2} improved {metric} by {v2}% [{span_id}]."
        elif mode == 1:
            # Swapped percentages
            claim = f"{e1} improved {metric} by {v2}% while {e2} improved {metric} by {v1}% [{span_id}]."
        elif mode == 2:
            # Swapped entities
            claim = f"{e2} improved {metric} by {v1}% while {e1} improved {metric} by {v2}% [{span_id}]."
        elif mode == 3:
            # Negation conflict
            claim = f"The rollout caused service downtime for {e1} [{span_id}]."
        else:
            # Entity substitution
            claim = f"Quantum improved {metric} by {v1}% [{span_id}]."
        claim_sentences.append(claim)
        claim_pairs.append((claim.replace(f" [{span_id}]", ""), source_text))

    answer = " ".join(claim_sentences)

    t0 = time.perf_counter()
    report = verify_answer(answer, spans, config=VerificationConfig())

    contradiction_breakdown: dict[str, int] = {
        "numeric_swap": 0,
        "numeric_mismatch": 0,
        "entity_swap": 0,
        "entity_mismatch": 0,
        "negation_conflict": 0,
    }
    contradictions_detected = 0
    total_html_bytes = 0

    for clean_claim, source_text in claim_pairs:
        c_report = detect_contradictions(clean_claim, source_text)
        if c_report.has_contradiction:
            contradictions_detected += 1
            for finding in c_report.findings:
                if finding.kind in contradiction_breakdown:
                    contradiction_breakdown[finding.kind] += 1
        diff_html = render_html_diff(clean_claim, source_text, findings=c_report.findings)
        total_html_bytes += len(diff_html.encode("utf-8"))

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    claims_per_sec = (num_claims / (elapsed_ms / 1000.0)) if elapsed_ms > 0 else 0.0

    return {
        "benchmark": "citation-verifier",
        "seed": seed,
        "num_spans": num_spans,
        "num_claims": num_claims,
        "elapsed_ms": round(elapsed_ms, 3),
        "claims_per_sec": round(claims_per_sec, 1),
        "verify_report": {
            "total_claims": report.total_claims,
            "supported_count": report.supported_count,
            "contradicted_count": report.contradicted_count,
            "unsupported_count": report.unsupported_count,
            "grounded_ratio": round(report.grounded_ratio, 4),
        },
        "contradictions_detected": contradictions_detected,
        "contradiction_breakdown": contradiction_breakdown,
        "html_diffs_rendered": len(claim_pairs),
        "total_html_bytes": total_html_bytes,
        "passed": contradictions_detected > 0 and total_html_bytes > 0,
    }
