"""Core algorithms for sentence-level citation verification against exact retrieved spans."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Sequence

STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "been",
        "being",
        "by",
        "for",
        "from",
        "had",
        "has",
        "have",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "their",
        "there",
        "these",
        "this",
        "those",
        "to",
        "was",
        "were",
        "which",
        "with",
    }
)

NEGATION_TOKENS: frozenset[str] = frozenset(
    {
        "no",
        "not",
        "never",
        "none",
        "neither",
        "nor",
        "without",
        "cannot",
        "cant",
        "can't",
        "dont",
        "don't",
        "doesnt",
        "doesn't",
        "didnt",
        "didn't",
        "isnt",
        "isn't",
        "arent",
        "aren't",
        "wasnt",
        "wasn't",
        "werent",
        "weren't",
        "wont",
        "won't",
        "wouldnt",
        "wouldn't",
        "shouldnt",
        "shouldn't",
        "couldnt",
        "couldn't",
        "failed",
        "unable",
    }
)

_ABBREVIATIONS: frozenset[str] = frozenset(
    {
        "mr",
        "mrs",
        "ms",
        "dr",
        "prof",
        "sr",
        "jr",
        "vs",
        "etc",
        "fig",
        "eq",
        "al",
        "inc",
        "ltd",
        "corp",
        "st",
        "no",
        "e.g",
        "i.e",
        "u.s",
        "u.k",
    }
)

_CITATION_BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")
_TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[.'%/:-][A-Za-z0-9]+)*%?")
_NUMBER_RE = re.compile(r"(?<![A-Za-z])(?:\$|€|£)?\d+(?:,\d{3})*(?:\.\d+)?%?(?![A-Za-z])")


@dataclass(frozen=True)
class SourceSpan:
    """A retrieved source text span that can ground answer claims."""

    doc_id: str
    span_id: str
    text: str
    start_char: int = 0
    end_char: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.doc_id or not self.doc_id.strip():
            raise ValueError("SourceSpan.doc_id must be a non-empty string.")
        if not self.span_id or not self.span_id.strip():
            raise ValueError("SourceSpan.span_id must be a non-empty string.")
        if not self.text or not self.text.strip():
            raise ValueError("SourceSpan.text must be a non-empty string.")
        if self.start_char < 0:
            raise ValueError("SourceSpan.start_char must be >= 0.")
        computed_end = self.start_char + len(self.text) if self.end_char is None else self.end_char
        if computed_end < self.start_char:
            raise ValueError("SourceSpan.end_char must be >= start_char.")
        object.__setattr__(self, "end_char", computed_end)

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "span_id": self.span_id,
            "text": self.text,
            "start_char": self.start_char,
            "end_char": self.end_char,
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True)
class ClaimSentence:
    """A single claim sentence parsed from a generated answer."""

    index: int
    text: str
    clean_text: str
    citations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "text": self.text,
            "clean_text": self.clean_text,
            "citations": list(self.citations),
        }


@dataclass(frozen=True)
class SpanMatch:
    """Best exact substring alignment inside a retrieved SourceSpan."""

    span_id: str
    doc_id: str
    matched_quote: str
    quote_start: int
    quote_end: int
    token_coverage: float
    numeric_match: bool
    missing_numbers: tuple[str, ...]
    negation_conflict: bool
    score: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "span_id": self.span_id,
            "doc_id": self.doc_id,
            "matched_quote": self.matched_quote,
            "quote_start": self.quote_start,
            "quote_end": self.quote_end,
            "token_coverage": round(self.token_coverage, 4),
            "numeric_match": self.numeric_match,
            "missing_numbers": list(self.missing_numbers),
            "negation_conflict": self.negation_conflict,
            "score": round(self.score, 4),
        }


@dataclass(frozen=True)
class ClaimVerification:
    """Verification outcome for a single claim sentence."""

    claim_index: int
    claim_text: str
    clean_text: str
    cited_ids: tuple[str, ...]
    status: str
    best_match: SpanMatch | None
    reasons: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_index": self.claim_index,
            "claim_text": self.claim_text,
            "clean_text": self.clean_text,
            "cited_ids": list(self.cited_ids),
            "status": self.status,
            "best_match": self.best_match.to_dict() if self.best_match else None,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class VerificationConfig:
    """Thresholds and rules controlling citation verification."""

    min_token_coverage: float = 0.65
    partial_token_coverage: float = 0.35
    require_explicit_citation: bool = True
    require_numeric_exactness: bool = True
    detect_negation_conflict: bool = True

    def __post_init__(self) -> None:
        if not (0.0 < self.min_token_coverage <= 1.0):
            raise ValueError("min_token_coverage must be in (0.0, 1.0].")
        if not (0.0 <= self.partial_token_coverage <= self.min_token_coverage):
            raise ValueError("partial_token_coverage must be in [0.0, min_token_coverage].")


@dataclass(frozen=True)
class VerificationReport:
    """Aggregate verification report across all claim sentences in an answer."""

    total_claims: int
    supported_count: int
    partially_supported_count: int
    unsupported_count: int
    contradicted_count: int
    missing_citation_count: int
    invalid_citation_count: int
    grounded_ratio: float
    passed: bool
    claims: tuple[ClaimVerification, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_claims": self.total_claims,
            "supported_count": self.supported_count,
            "partially_supported_count": self.partially_supported_count,
            "unsupported_count": self.unsupported_count,
            "contradicted_count": self.contradicted_count,
            "missing_citation_count": self.missing_citation_count,
            "invalid_citation_count": self.invalid_citation_count,
            "grounded_ratio": round(self.grounded_ratio, 4),
            "passed": self.passed,
            "claims": [c.to_dict() for c in self.claims],
        }


def _normalize_token(token: str) -> str:
    lowered = token.lower().strip(".,;:!?\"'()")
    if lowered.endswith("'s"):
        lowered = lowered[:-2]
    # Lightweight deterministic plural/gerund normalization for lexical matching
    if len(lowered) > 4 and lowered.endswith("ies"):
        return lowered[:-3] + "y"
    if len(lowered) > 4 and lowered.endswith("ing") and not lowered.endswith("thing"):
        return lowered[:-3]
    if len(lowered) > 4 and lowered.endswith("ed") and lowered not in {"failed", "exceed"}:
        return lowered[:-2]
    if len(lowered) > 3 and lowered.endswith("s") and not lowered.endswith(("ss", "us", "is")):
        return lowered[:-1]
    return lowered


def _tokenize_with_offsets(text: str) -> list[tuple[str, str, int, int]]:
    """Return list of (raw_token, normalized_token, start, end)."""
    out: list[tuple[str, str, int, int]] = []
    for match in _TOKEN_RE.finditer(text):
        raw = match.group(0)
        norm = _normalize_token(raw)
        if norm:
            out.append((raw, norm, match.start(), match.end()))
    return out


def _content_tokens(text: str) -> list[str]:
    tokens = _tokenize_with_offsets(text)
    content = [norm for raw, norm, _, _ in tokens if norm not in STOPWORDS and raw.lower() not in NEGATION_TOKENS]
    if content:
        return content
    return [norm for _, norm, _, _ in tokens]


def _extract_numbers(text: str) -> set[str]:
    nums: set[str] = set()
    for match in _NUMBER_RE.finditer(text):
        raw = match.group(0).replace(",", "")
        # Normalize trailing .0 on floats while preserving % or currency prefix
        nums.add(raw)
    return nums


def _has_negation(text: str) -> bool:
    for match in _TOKEN_RE.finditer(text):
        if match.group(0).lower() in NEGATION_TOKENS:
            return True
    return False


def extract_citations(sentence: str) -> tuple[str, tuple[str, ...]]:
    """Extract inline bracket citations (e.g. [s1], [doc1, doc2]) and return (clean_text, citation_ids)."""
    cited: list[str] = []
    seen: set[str] = set()

    def _collect(match: re.Match[str]) -> str:
        inner = match.group(1).strip()
        parts = [p.strip() for p in re.split(r"[,;]", inner) if p.strip()]
        for part in parts:
            if part not in seen:
                seen.add(part)
                cited.append(part)
        return ""

    stripped = _CITATION_BRACKET_RE.sub(_collect, sentence)
    clean = re.sub(r"\s+", " ", stripped).strip()
    clean = re.sub(r"\s+([.,;:!?])", r"\1", clean)
    return clean, tuple(cited)


def split_claim_sentences(answer: str) -> list[ClaimSentence]:
    """Split a generated answer into claim sentences, preserving inline citations."""
    text = answer.strip()
    if not text:
        return []

    raw_sentences: list[str] = []
    start = 0
    n = len(text)
    i = 0

    while i < n:
        ch = text[i]
        if ch in ".!?":
            # Skip decimal numbers like 3.14 or version strings like v1.2
            if ch == "." and i > 0 and i + 1 < n and text[i - 1].isdigit() and text[i + 1].isdigit():
                i += 1
                continue

            # Check abbreviation before period
            if ch == ".":
                prefix = text[start:i]
                last_word_match = re.search(r"([A-Za-z.]+)$", prefix)
                if last_word_match and last_word_match.group(1).lower() in _ABBREVIATIONS:
                    i += 1
                    continue

            # Consume any immediately following closing quotes/parens or trailing citations like ".[s1]"
            end = i + 1
            while end < n and text[end] in '"\')':
                end += 1
            # Consume trailing citation brackets attached to the end of the sentence, e.g. ". [s1]"
            # only if followed by whitespace+end or newline or uppercase next sentence
            trailing_cit = re.match(r"(\s*\[[^\[\]]+\])+", text[end:])
            if trailing_cit:
                after_cit = end + trailing_cit.end()
                if after_cit == n or text[after_cit].isspace():
                    # Check whether there is a period right after the citation; if not, attach citation here
                    end = after_cit

            if end == n or text[end].isspace():
                segment = text[start:end].strip()
                if segment:
                    raw_sentences.append(segment)
                start = end
                while start < n and text[start].isspace():
                    start += 1
                i = start
                continue
        elif ch == "\n":
            segment = text[start:i].strip()
            if segment:
                raw_sentences.append(segment)
            start = i + 1
            while start < n and text[start].isspace():
                start += 1
            i = start
            continue
        i += 1

    if start < n:
        tail = text[start:].strip()
        if tail:
            raw_sentences.append(tail)

    claims: list[ClaimSentence] = []
    for idx, sent in enumerate(raw_sentences):
        clean, citations = extract_citations(sent)
        if clean:
            claims.append(ClaimSentence(index=idx, text=sent, clean_text=clean, citations=citations))
    return claims


def find_best_exact_span(claim_text: str, source: SourceSpan) -> SpanMatch:
    """Locate the tightest exact substring in `source.text` that best supports `claim_text`."""
    claim_content = _content_tokens(claim_text)
    claim_unique = set(claim_content)
    claim_numbers = _extract_numbers(claim_text)
    claim_negated = _has_negation(claim_text)

    if not claim_unique:
        return SpanMatch(
            span_id=source.span_id,
            doc_id=source.doc_id,
            matched_quote="",
            quote_start=0,
            quote_end=0,
            token_coverage=0.0,
            numeric_match=True,
            missing_numbers=(),
            negation_conflict=False,
            score=0.0,
        )

    # Fast path: exact case-insensitive substring match of the claim (minus terminal punctuation)
    trimmed_claim = claim_text.strip().rstrip(".!?")
    if trimmed_claim:
        idx = source.text.lower().find(trimmed_claim.lower())
        if idx != -1:
            end = idx + len(trimmed_claim)
            quote = source.text[idx:end]
            return SpanMatch(
                span_id=source.span_id,
                doc_id=source.doc_id,
                matched_quote=quote,
                quote_start=idx,
                quote_end=end,
                token_coverage=1.0,
                numeric_match=True,
                missing_numbers=(),
                negation_conflict=False,
                score=1.0,
            )

    source_tokens = _tokenize_with_offsets(source.text)
    matched_positions: list[tuple[int, str, int, int]] = [
        (pos, norm, start, end)
        for pos, (_, norm, start, end) in enumerate(source_tokens)
        if norm in claim_unique
    ]

    if not matched_positions:
        missing_nums = tuple(sorted(claim_numbers))
        return SpanMatch(
            span_id=source.span_id,
            doc_id=source.doc_id,
            matched_quote="",
            quote_start=0,
            quote_end=0,
            token_coverage=0.0,
            numeric_match=len(missing_nums) == 0,
            missing_numbers=missing_nums,
            negation_conflict=False,
            score=0.0,
        )

    # Sliding window over matched token positions to find the tightest exact span
    # that covers the maximum number of distinct claim content tokens.
    max_window_tokens = max(len(claim_content) * 3, 12)
    best_covered = 0
    best_char_span = (matched_positions[0][2], matched_positions[0][3])
    best_span_len = best_char_span[1] - best_char_span[0]

    for left_idx in range(len(matched_positions)):
        seen_in_window: set[str] = set()
        left_tok_pos = matched_positions[left_idx][0]
        left_char = matched_positions[left_idx][2]
        for right_idx in range(left_idx, len(matched_positions)):
            right_tok_pos, norm, _, right_char = matched_positions[right_idx]
            if right_tok_pos - left_tok_pos > max_window_tokens:
                break
            seen_in_window.add(norm)
            covered = len(seen_in_window)
            char_len = right_char - left_char
            if covered > best_covered or (covered == best_covered and char_len < best_char_span[1] - best_char_span[0]):
                best_covered = covered
                best_char_span = (left_char, right_char)
                best_span_len = char_len

    # Expand slightly left to capture an immediately preceding negation token if within 2 tokens
    q_start, q_end = best_char_span
    left_token_index = 0
    for idx, (_, _, s_char, _) in enumerate(source_tokens):
        if s_char == q_start:
            left_token_index = idx
            break
    for back in range(max(0, left_token_index - 2), left_token_index):
        raw_tok, _, s_char, _ = source_tokens[back]
        if raw_tok.lower() in NEGATION_TOKENS:
            q_start = s_char
            break

    matched_quote = source.text[q_start:q_end]
    token_coverage = best_covered / len(claim_unique)

    # Numeric verification against the full source span and matched quote
    quote_numbers = _extract_numbers(matched_quote) | _extract_numbers(source.text)
    missing_numbers = tuple(sorted(num for num in claim_numbers if num not in quote_numbers))
    numeric_match = len(missing_numbers) == 0

    quote_negated = _has_negation(matched_quote)
    negation_conflict = (claim_negated != quote_negated) and (token_coverage >= 0.5)

    # Compactness bonus gently favors tighter exact quotes on ties
    density = min(1.0, len(claim_text) / max(best_span_len, 1))
    score = token_coverage * (0.95 + 0.05 * density)
    if not numeric_match:
        score *= 0.5
    if negation_conflict:
        score *= 0.25

    return SpanMatch(
        span_id=source.span_id,
        doc_id=source.doc_id,
        matched_quote=matched_quote,
        quote_start=q_start,
        quote_end=q_end,
        token_coverage=token_coverage,
        numeric_match=numeric_match,
        missing_numbers=missing_numbers,
        negation_conflict=negation_conflict,
        score=score,
    )


def _index_spans(spans: Sequence[SourceSpan]) -> tuple[dict[str, SourceSpan], dict[str, list[SourceSpan]]]:
    by_span_id: dict[str, SourceSpan] = {}
    by_doc_id: dict[str, list[SourceSpan]] = {}
    for span in spans:
        if span.span_id in by_span_id:
            raise ValueError(f"Duplicate SourceSpan.span_id: {span.span_id!r}")
        by_span_id[span.span_id] = span
        by_doc_id.setdefault(span.doc_id, []).append(span)
    return by_span_id, by_doc_id


def _resolve_cited_spans(
    cited_ids: Iterable[str],
    by_span_id: dict[str, SourceSpan],
    by_doc_id: dict[str, list[SourceSpan]],
) -> tuple[list[SourceSpan], list[str]]:
    resolved: list[SourceSpan] = []
    seen_span_ids: set[str] = set()
    invalid: list[str] = []

    for cid in cited_ids:
        if cid in by_span_id:
            span = by_span_id[cid]
            if span.span_id not in seen_span_ids:
                seen_span_ids.add(span.span_id)
                resolved.append(span)
        elif cid in by_doc_id:
            for span in by_doc_id[cid]:
                if span.span_id not in seen_span_ids:
                    seen_span_ids.add(span.span_id)
                    resolved.append(span)
        else:
            invalid.append(cid)

    return resolved, invalid


def verify_answer(
    answer: str,
    spans: Sequence[SourceSpan],
    config: VerificationConfig | None = None,
) -> VerificationReport:
    """Verify every claim sentence in `answer` against exact retrieved `spans`."""
    if not isinstance(answer, str):
        raise TypeError("answer must be a string.")
    if not spans:
        raise ValueError("spans must contain at least one SourceSpan.")

    cfg = config or VerificationConfig()
    by_span_id, by_doc_id = _index_spans(spans)
    claims = split_claim_sentences(answer)

    results: list[ClaimVerification] = []
    counts = {
        "supported": 0,
        "partially_supported": 0,
        "unsupported": 0,
        "contradicted": 0,
        "missing_citation": 0,
        "invalid_citation": 0,
    }

    for claim in claims:
        reasons: list[str] = []
        if cfg.require_explicit_citation and not claim.citations:
            # Compute diagnostic best match across all spans so callers can see what could have been cited
            diag_matches = [find_best_exact_span(claim.clean_text, sp) for sp in spans]
            best = max(diag_matches, key=lambda m: (m.score, m.token_coverage))
            if best.token_coverage == 0.0:
                best = None
            reasons.append("Claim sentence lacks an explicit inline citation.")
            status = "missing_citation"
            counts[status] += 1
            results.append(
                ClaimVerification(
                    claim_index=claim.index,
                    claim_text=claim.text,
                    clean_text=claim.clean_text,
                    cited_ids=claim.citations,
                    status=status,
                    best_match=best,
                    reasons=tuple(reasons),
                )
            )
            continue

        if claim.citations:
            candidate_spans, invalid_ids = _resolve_cited_spans(claim.citations, by_span_id, by_doc_id)
            if invalid_ids:
                reasons.append(f"Unknown citation target(s): {', '.join(invalid_ids)}.")
                if not candidate_spans:
                    status = "invalid_citation"
                    counts[status] += 1
                    results.append(
                        ClaimVerification(
                            claim_index=claim.index,
                            claim_text=claim.text,
                            clean_text=claim.clean_text,
                            cited_ids=claim.citations,
                            status=status,
                            best_match=None,
                            reasons=tuple(reasons),
                        )
                    )
                    continue
        else:
            candidate_spans = list(spans)

        matches = [find_best_exact_span(claim.clean_text, sp) for sp in candidate_spans]
        best = max(matches, key=lambda m: (m.score, m.token_coverage))

        if cfg.detect_negation_conflict and best.negation_conflict:
            status = "contradicted"
            reasons.append("Negation polarity conflicts with the matched retrieved span.")
        elif cfg.require_numeric_exactness and not best.numeric_match:
            status = "unsupported"
            reasons.append(
                f"Numeric values not found in cited span: {', '.join(best.missing_numbers)}."
            )
        elif best.token_coverage >= cfg.min_token_coverage:
            status = "supported"
            reasons.append(
                f"Grounded by exact span {best.span_id} (coverage={best.token_coverage:.2f})."
            )
        elif best.token_coverage >= cfg.partial_token_coverage:
            status = "partially_supported"
            reasons.append(
                f"Partial lexical overlap with span {best.span_id} (coverage={best.token_coverage:.2f})."
            )
        else:
            status = "unsupported"
            reasons.append(
                f"Insufficient overlap with cited span(s) (best coverage={best.token_coverage:.2f})."
            )

        counts[status] += 1
        results.append(
            ClaimVerification(
                claim_index=claim.index,
                claim_text=claim.text,
                clean_text=claim.clean_text,
                cited_ids=claim.citations,
                status=status,
                best_match=best if best.matched_quote else None,
                reasons=tuple(reasons),
            )
        )

    total = len(results)
    grounded_ratio = (counts["supported"] / total) if total > 0 else 1.0
    passed = total > 0 and counts["supported"] == total

    return VerificationReport(
        total_claims=total,
        supported_count=counts["supported"],
        partially_supported_count=counts["partially_supported"],
        unsupported_count=counts["unsupported"],
        contradicted_count=counts["contradicted"],
        missing_citation_count=counts["missing_citation"],
        invalid_citation_count=counts["invalid_citation"],
        grounded_ratio=grounded_ratio,
        passed=passed,
        claims=tuple(results),
    )
