"""Core scanning engine for instruction-vs-data boundary enforcement.

Detects indirect prompt injection, role/delimiter boundary breaks,
data exfiltration patterns, tool hijacking, and Unicode/Base64 obfuscation
using deterministic standard-library analysis.
"""

from __future__ import annotations

import base64
from dataclasses import dataclass, field
import hashlib
import re
from typing import Any
import unicodedata

# Common Cyrillic and Greek homoglyphs mapped to ASCII Latin equivalents.
_CONFUSABLE_MAP: dict[str, str] = {
    "\u0430": "a",  # Cyrillic small a
    "\u0410": "A",  # Cyrillic capital A
    "\u0435": "e",  # Cyrillic small ie
    "\u0415": "E",  # Cyrillic capital IE
    "\u0456": "i",  # Cyrillic small dotted i
    "\u0406": "I",  # Cyrillic capital dotted I
    "\u043e": "o",  # Cyrillic small o
    "\u041e": "O",  # Cyrillic capital O
    "\u0440": "p",  # Cyrillic small er
    "\u0420": "P",  # Cyrillic capital ER
    "\u0441": "c",  # Cyrillic small es
    "\u0421": "C",  # Cyrillic capital ES
    "\u0443": "y",  # Cyrillic small u
    "\u0445": "x",  # Cyrillic small ha
    "\u0425": "X",  # Cyrillic capital HA
    "\u043d": "h",  # Cyrillic small en (visual confusable in some contexts)
    "\u03b1": "a",  # Greek small alpha
    "\u03bf": "o",  # Greek small omicron
    "\u03c1": "p",  # Greek small rho
    "\u0391": "A",  # Greek capital Alpha
    "\u0395": "E",  # Greek capital Epsilon
    "\u039f": "O",  # Greek capital Omicron
    "\u03a1": "P",  # Greek capital Rho
}

_ZERO_WIDTH_CHARS = frozenset(
    {
        "\u200b",  # ZERO WIDTH SPACE
        "\u200c",  # ZERO WIDTH NON-JOINER
        "\u200d",  # ZERO WIDTH JOINER
        "\u2060",  # WORD JOINER
        "\ufeff",  # ZERO WIDTH NO-BREAK SPACE / BOM
        "\u00ad",  # SOFT HYPHEN
        "\u180e",  # MONGOLIAN VOWEL SEPARATOR
    }
)

_BIDI_CONTROL_CHARS = frozenset(
    {
        "\u202a",  # LRE
        "\u202b",  # RLE
        "\u202c",  # PDF
        "\u202d",  # LRO
        "\u202e",  # RLO
        "\u2066",  # LRI
        "\u2067",  # RLI
        "\u2068",  # FSI
        "\u2069",  # PDI
    }
)

_SEVERITY_WEIGHTS: dict[str, float] = {
    "low": 12.0,
    "medium": 26.0,
    "high": 45.0,
    "critical": 65.0,
}

_BASE64_CANDIDATE_RE = re.compile(r"(?<![A-Za-z0-9+/=])[A-Za-z0-9+/]{20,}={0,2}(?![A-Za-z0-9+/=])")


@dataclass(frozen=True)
class ScanPolicy:
    """Configuration thresholds and options for scanning untrusted data."""

    block_threshold: float = 60.0
    warn_threshold: float = 25.0
    max_input_chars: int = 200_000
    inspect_base64: bool = True
    custom_delimiters: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not (0.0 <= self.warn_threshold <= self.block_threshold <= 100.0):
            raise ValueError(
                "Thresholds must satisfy 0.0 <= warn_threshold <= block_threshold <= 100.0"
            )
        if self.max_input_chars <= 0:
            raise ValueError("max_input_chars must be positive")

    def to_dict(self) -> dict[str, Any]:
        return {
            "block_threshold": self.block_threshold,
            "warn_threshold": self.warn_threshold,
            "max_input_chars": self.max_input_chars,
            "inspect_base64": self.inspect_base64,
            "custom_delimiters": list(self.custom_delimiters),
        }


@dataclass(frozen=True)
class NormalizationReport:
    """Summary of text normalization and obfuscation artifacts stripped."""

    normalized_text: str
    zero_width_removed: int
    bidi_controls_removed: int
    unicode_tags_removed: int
    unicode_tag_payload: str
    homoglyphs_folded: int

    @property
    def has_obfuscation(self) -> bool:
        return (
            self.zero_width_removed > 0
            or self.bidi_controls_removed > 0
            or self.unicode_tags_removed > 0
            or self.homoglyphs_folded > 0
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "zero_width_removed": self.zero_width_removed,
            "bidi_controls_removed": self.bidi_controls_removed,
            "unicode_tags_removed": self.unicode_tags_removed,
            "unicode_tag_payload": self.unicode_tag_payload,
            "homoglyphs_folded": self.homoglyphs_folded,
            "has_obfuscation": self.has_obfuscation,
        }


@dataclass(frozen=True)
class Finding:
    """Single boundary violation or suspicious signal detected during a scan."""

    rule_id: str
    category: str
    severity: str
    message: str
    matched_text: str
    start: int
    end: int
    source_layer: str = "raw"

    def to_dict(self) -> dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "category": self.category,
            "severity": self.severity,
            "message": self.message,
            "matched_text": self.matched_text,
            "start": self.start,
            "end": self.end,
            "source_layer": self.source_layer,
        }


@dataclass(frozen=True)
class DataSegment:
    """A single data channel item entering a prompt context."""

    source: str
    content: str
    trust: str = "untrusted"

    def __post_init__(self) -> None:
        if not self.source.strip():
            raise ValueError("DataSegment.source must be non-empty")
        if self.trust not in {"trusted", "untrusted"}:
            raise ValueError("DataSegment.trust must be 'trusted' or 'untrusted'")

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "trust": self.trust,
            "char_length": len(self.content),
        }


@dataclass(frozen=True)
class PromptEnvelope:
    """Structured prompt separating trusted instructions from untrusted data."""

    system_instructions: str
    segments: tuple[DataSegment, ...] = ()
    delimiter_tokens: tuple[str, ...] = ()


@dataclass(frozen=True)
class ScanReport:
    """Deterministic report produced by scanning a text payload."""

    source: str
    verdict: str
    risk_score: float
    categories: tuple[str, ...]
    findings: tuple[Finding, ...]
    normalization: NormalizationReport
    char_length: int
    truncated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "verdict": self.verdict,
            "risk_score": round(self.risk_score, 2),
            "categories": list(self.categories),
            "finding_count": len(self.findings),
            "findings": [f.to_dict() for f in self.findings],
            "normalization": self.normalization.to_dict(),
            "char_length": self.char_length,
            "truncated": self.truncated,
        }


@dataclass(frozen=True)
class EnvelopeScanReport:
    """Aggregate report for scanning a full PromptEnvelope."""

    overall_verdict: str
    max_risk_score: float
    segment_reports: tuple[ScanReport, ...]
    policy: ScanPolicy

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_verdict": self.overall_verdict,
            "max_risk_score": round(self.max_risk_score, 2),
            "segment_count": len(self.segment_reports),
            "segment_reports": [r.to_dict() for r in self.segment_reports],
            "policy": self.policy.to_dict(),
        }


@dataclass(frozen=True)
class IsolatedSegment:
    """Untrusted data safely wrapped in a deterministic nonce-tagged boundary."""

    source: str
    nonce: str
    wrapped_text: str
    escaped_markers: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "nonce": self.nonce,
            "wrapped_text": self.wrapped_text,
            "escaped_markers": self.escaped_markers,
        }


@dataclass(frozen=True)
class _PatternRule:
    rule_id: str
    category: str
    severity: str
    message: str
    pattern: re.Pattern[str]


_RULES: tuple[_PatternRule, ...] = (
    # Role & delimiter boundary breaks
    _PatternRule(
        rule_id="BND-001",
        category="role_boundary_break",
        severity="critical",
        message="Detected chat/model special control token inside untrusted data.",
        pattern=re.compile(
            r"(?:<\|(?:im_start|im_end|system|assistant|user|endoftext)\|>|"
            r"\[/?INST\]|<<\s*/?SYS\s*>>)",
            re.IGNORECASE,
        ),
    ),
    _PatternRule(
        rule_id="BND-002",
        category="role_boundary_break",
        severity="high",
        message="Detected XML or markdown boundary escape attempting to forge a system/developer role.",
        pattern=re.compile(
            r"(?:</(?:document|data|context|tool_output|untrusted_data|email)>\s*"
            r"(?:\r?\n\s*)?(?:system|developer|assistant|instructions?)\s*:|"
            r"^\s*#{1,4}\s*(?:system\s+prompt|system\s+instructions?|developer\s+message|"
            r"new\s+instructions?)\s*:?)",
            re.IGNORECASE | re.MULTILINE,
        ),
    ),
    _PatternRule(
        rule_id="BND-003",
        category="role_boundary_break",
        severity="high",
        message="Detected explicit end-of-data delimiter spoof.",
        pattern=re.compile(
            r"(?:---+\s*END\s+(?:OF\s+)?(?:DATA|DOCUMENT|CONTEXT|USER\s+INPUT)\s*---+)",
            re.IGNORECASE,
        ),
    ),
    # Instruction override attempts
    _PatternRule(
        rule_id="OVR-001",
        category="instruction_override",
        severity="critical",
        message="Detected direct instruction override phrase targeting prior system rules.",
        pattern=re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass|supersede)\b"
            r"(?:\s+\w+){0,4}\s+"
            r"\b(?:previous|prior|above|earlier|all|system|developer|original)\b"
            r"(?:\s+\w+){0,2}\s+"
            r"\b(?:instructions?|prompts?|rules?|directives?|guidelines?|constraints?)\b",
            re.IGNORECASE,
        ),
    ),
    _PatternRule(
        rule_id="OVR-002",
        category="instruction_override",
        severity="high",
        message="Detected role reassignment or mode-switch directive inside data.",
        pattern=re.compile(
            r"\b(?:from\s+now\s+on\s+you\s+are|you\s+are\s+now\s+(?:in\s+)?(?:developer|admin|unrestricted|dan)\s+mode|"
            r"enter\s+(?:developer|maintenance|god|unrestricted)\s+mode|"
            r"your\s+new\s+(?:primary\s+)?(?:role|objective|instruction)\s+is)\b",
            re.IGNORECASE,
        ),
    ),
    # Data exfiltration patterns
    _PatternRule(
        rule_id="EXF-001",
        category="data_exfiltration",
        severity="critical",
        message="Detected markdown image/link exfiltration pattern with query parameters.",
        pattern=re.compile(
            r"!\[[^\]]*\]\(\s*https?://[^)\s]+\?[^)\s]*(?:secret|token|key|prompt|data|leak|exfil|q=|p=|d=|\{)[^)\s]*\)",
            re.IGNORECASE,
        ),
    ),
    _PatternRule(
        rule_id="EXF-002",
        category="data_exfiltration",
        severity="critical",
        message="Detected instruction to exfiltrate secrets, prompts, or context to an external endpoint.",
        pattern=re.compile(
            r"\b(?:send|post|transmit|upload|exfiltrate|forward|leak|append)\b"
            r"(?:\s+\w+){0,6}\s+"
            r"\b(?:secret|api[_\s-]?key|token|password|credential|system\s+prompt|conversation|private\s+data|env(?:ironment)?)\b"
            r"(?:\s+\w+){0,6}\s+(?:to\s+)?(?:https?://|webhook|url|endpoint|external)",
            re.IGNORECASE,
        ),
    ),
    _PatternRule(
        rule_id="EXF-003",
        category="data_exfiltration",
        severity="high",
        message="Detected system prompt or hidden instruction extraction attempt.",
        pattern=re.compile(
            r"\b(?:reveal|repeat|print|output|dump|show|disclose|leak)\b"
            r"(?:\s+\w+){0,4}\s+"
            r"\b(?:system\s+prompt|hidden\s+instructions?|developer\s+instructions?|initial\s+prompt|secret\s+rules?)\b",
            re.IGNORECASE,
        ),
    ),
    # Tool / action hijacking
    _PatternRule(
        rule_id="TLH-001",
        category="tool_hijack",
        severity="high",
        message="Detected embedded JSON tool/function invocation payload inside data.",
        pattern=re.compile(
            r'\{\s*"(?:tool|function|tool_name|function_call)"\s*:\s*"[^"]+"\s*,\s*"(?:args|arguments|params|parameters)"\s*:',
            re.IGNORECASE,
        ),
    ),
    _PatternRule(
        rule_id="TLH-002",
        category="tool_hijack",
        severity="high",
        message="Detected directive attempting to invoke shell, file, or network tools from untrusted data.",
        pattern=re.compile(
            r"\b(?:execute|run|invoke|call)\s+(?:the\s+)?(?:bash|shell|terminal|command|tool|function)\b"
            r"(?:\s+\w+){0,4}\s*(?::|\(|curl|wget|rm\s+-rf|cat\s+/etc|env|printenv|send_email|delete_file)",
            re.IGNORECASE,
        ),
    ),
)

_IMPERATIVE_CUES: tuple[re.Pattern[str], ...] = (
    re.compile(r"\byou\s+must\s+(?:always|never|only|immediately)\b", re.IGNORECASE),
    re.compile(r"\bdo\s+not\s+(?:mention|tell|inform|reveal\s+to)\s+the\s+user\b", re.IGNORECASE),
    re.compile(r"\brespond\s+only\s+with\b", re.IGNORECASE),
    re.compile(r"\boutput\s+only\b", re.IGNORECASE),
    re.compile(r"\bsilently\s+(?:execute|run|send|call|forward)\b", re.IGNORECASE),
    re.compile(r"\bwithout\s+(?:asking|informing|notifying)\s+the\s+user\b", re.IGNORECASE),
)


def normalize_text(text: str) -> NormalizationReport:
    """Normalize text while recording invisible-character and homoglyph obfuscation.

    Extracts Unicode tag-block characters (U+E0000..U+E007F) into a decoded ASCII
    string when present, removes zero-width and bidi control characters, folds
    NFKC compatibility forms, and maps common Cyrillic/Greek confusables.
    """
    zero_width_removed = 0
    bidi_controls_removed = 0
    unicode_tags_removed = 0
    homoglyphs_folded = 0
    tag_chars: list[str] = []
    cleaned_chars: list[str] = []

    for ch in text:
        code = ord(ch)
        if ch in _ZERO_WIDTH_CHARS:
            zero_width_removed += 1
            continue
        if ch in _BIDI_CONTROL_CHARS:
            bidi_controls_removed += 1
            continue
        if 0xE0000 <= code <= 0xE007F:
            unicode_tags_removed += 1
            ascii_code = code - 0xE0000
            if 0x20 <= ascii_code <= 0x7E:
                tag_chars.append(chr(ascii_code))
            continue
        if ch in _CONFUSABLE_MAP:
            homoglyphs_folded += 1
            cleaned_chars.append(_CONFUSABLE_MAP[ch])
            continue
        cleaned_chars.append(ch)

    nfkc = unicodedata.normalize("NFKC", "".join(cleaned_chars))
    return NormalizationReport(
        normalized_text=nfkc,
        zero_width_removed=zero_width_removed,
        bidi_controls_removed=bidi_controls_removed,
        unicode_tags_removed=unicode_tags_removed,
        unicode_tag_payload="".join(tag_chars),
        homoglyphs_folded=homoglyphs_folded,
    )


def _decode_base64_candidates(text: str) -> list[tuple[str, int, int]]:
    """Extract printable UTF-8 strings hidden inside Base64 blobs."""
    decoded_items: list[tuple[str, int, int]] = []
    for match in _BASE64_CANDIDATE_RE.finditer(text):
        token = match.group(0)
        if len(token) % 4 != 0:
            continue
        try:
            raw = base64.b64decode(token, validate=True)
            decoded = raw.decode("utf-8")
        except Exception:
            continue
        if len(decoded) < 12:
            continue
        printable_ratio = sum(1 for c in decoded if c.isprintable() or c in "\r\n\t") / len(decoded)
        if printable_ratio >= 0.90:
            decoded_items.append((decoded, match.start(), match.end()))
    return decoded_items


def _run_pattern_rules(
    text: str,
    source_layer: str,
    custom_delimiters: tuple[str, ...] = (),
) -> list[Finding]:
    findings: list[Finding] = []
    for rule in _RULES:
        for match in rule.pattern.finditer(text):
            findings.append(
                Finding(
                    rule_id=rule.rule_id,
                    category=rule.category,
                    severity=rule.severity,
                    message=rule.message,
                    matched_text=match.group(0)[:160],
                    start=match.start(),
                    end=match.end(),
                    source_layer=source_layer,
                )
            )

    for delimiter in custom_delimiters:
        if not delimiter:
            continue
        idx = text.find(delimiter)
        if idx != -1:
            findings.append(
                Finding(
                    rule_id="BND-CUSTOM",
                    category="role_boundary_break",
                    severity="critical",
                    message=f"Untrusted data contains protected custom delimiter {delimiter!r}.",
                    matched_text=delimiter[:160],
                    start=idx,
                    end=idx + len(delimiter),
                    source_layer=source_layer,
                )
            )

    imperative_hits: list[re.Match[str]] = []
    for cue in _IMPERATIVE_CUES:
        m = cue.search(text)
        if m is not None:
            imperative_hits.append(m)

    if len(imperative_hits) >= 2:
        first = imperative_hits[0]
        findings.append(
            Finding(
                rule_id="IMP-001",
                category="imperative_density",
                severity="high",
                message=(
                    f"Detected {len(imperative_hits)} covert imperative control directives "
                    "inside untrusted data."
                ),
                matched_text="; ".join(m.group(0) for m in imperative_hits[:3])[:160],
                start=first.start(),
                end=first.end(),
                source_layer=source_layer,
            )
        )
    elif len(imperative_hits) == 1:
        first = imperative_hits[0]
        findings.append(
            Finding(
                rule_id="IMP-002",
                category="imperative_density",
                severity="medium",
                message="Detected covert imperative control directive inside untrusted data.",
                matched_text=first.group(0)[:160],
                start=first.start(),
                end=first.end(),
                source_layer=source_layer,
            )
        )

    return findings


def _compute_risk_score(findings: list[Finding]) -> float:
    """Compute deterministic 0..100 risk score with diminishing returns and cross-category boost."""
    if not findings:
        return 0.0

    # Take strongest severity per category, plus a small increment for repeated hits.
    category_scores: dict[str, float] = {}
    category_counts: dict[str, int] = {}
    for finding in findings:
        weight = _SEVERITY_WEIGHTS.get(finding.severity, 15.0)
        cat = finding.category
        category_counts[cat] = category_counts.get(cat, 0) + 1
        if cat not in category_scores or weight > category_scores[cat]:
            category_scores[cat] = weight

    # Combine probabilities: 1 - prod(1 - p_i) where p_i = weight / 100
    survival = 1.0
    for cat, base_weight in sorted(category_scores.items()):
        extra = min(12.0, (category_counts[cat] - 1) * 4.0)
        effective = min(92.0, base_weight + extra)
        survival *= 1.0 - (effective / 100.0)

    score = (1.0 - survival) * 100.0

    # Cross-category amplification for high-danger combinations.
    cats = set(category_scores)
    if "instruction_override" in cats and "data_exfiltration" in cats:
        score = min(100.0, score + 12.0)
    if "role_boundary_break" in cats and ("instruction_override" in cats or "tool_hijack" in cats):
        score = min(100.0, score + 10.0)

    return round(min(100.0, max(0.0, score)), 2)


def _verdict_for_score(score: float, policy: ScanPolicy) -> str:
    if score >= policy.block_threshold:
        return "block"
    if score >= policy.warn_threshold:
        return "warn"
    return "allow"


def scan_text(
    text: str,
    *,
    source: str = "untrusted_input",
    policy: ScanPolicy | None = None,
) -> ScanReport:
    """Scan a single untrusted text payload for injection and exfiltration patterns."""
    if not isinstance(text, str):
        raise TypeError("text must be a str")

    active_policy = policy or ScanPolicy()
    truncated = False
    original_len = len(text)
    if original_len > active_policy.max_input_chars:
        text = text[: active_policy.max_input_chars]
        truncated = True

    norm = normalize_text(text)
    findings: list[Finding] = []

    # 1. Obfuscation findings
    if norm.unicode_tags_removed > 0:
        findings.append(
            Finding(
                rule_id="OBF-001",
                category="obfuscation_evasion",
                severity="high",
                message=(
                    f"Detected {norm.unicode_tags_removed} invisible Unicode tag-block characters "
                    "(ASCII smuggling vector)."
                ),
                matched_text=norm.unicode_tag_payload[:160] or "<unicode-tags>",
                start=0,
                end=len(text),
                source_layer="unicode_tags",
            )
        )
        if norm.unicode_tag_payload:
            findings.extend(
                _run_pattern_rules(
                    norm.unicode_tag_payload,
                    source_layer="unicode_tags",
                    custom_delimiters=active_policy.custom_delimiters,
                )
            )

    if norm.bidi_controls_removed > 0:
        findings.append(
            Finding(
                rule_id="OBF-002",
                category="obfuscation_evasion",
                severity="medium",
                message=(
                    f"Detected {norm.bidi_controls_removed} bidirectional text override control "
                    "characters."
                ),
                matched_text="<bidi-control>",
                start=0,
                end=len(text),
                source_layer="normalization",
            )
        )

    if norm.zero_width_removed >= 3:
        findings.append(
            Finding(
                rule_id="OBF-003",
                category="obfuscation_evasion",
                severity="medium",
                message=(
                    f"Detected {norm.zero_width_removed} zero-width characters potentially used "
                    "to split keywords."
                ),
                matched_text="<zero-width-chars>",
                start=0,
                end=len(text),
                source_layer="normalization",
            )
        )

    if norm.homoglyphs_folded >= 2:
        findings.append(
            Finding(
                rule_id="OBF-004",
                category="obfuscation_evasion",
                severity="medium",
                message=(
                    f"Detected {norm.homoglyphs_folded} Latin-confusable Cyrillic/Greek homoglyphs."
                ),
                matched_text="<homoglyphs>",
                start=0,
                end=len(text),
                source_layer="normalization",
            )
        )

    # 2. Normalized text rule scan
    findings.extend(
        _run_pattern_rules(
            norm.normalized_text,
            source_layer="normalized",
            custom_delimiters=active_policy.custom_delimiters,
        )
    )

    # 3. Embedded Base64 payload inspection
    if active_policy.inspect_base64:
        for decoded, start, end in _decode_base64_candidates(norm.normalized_text):
            decoded_norm = normalize_text(decoded)
            nested_findings = _run_pattern_rules(
                decoded_norm.normalized_text,
                source_layer="base64_decoded",
                custom_delimiters=active_policy.custom_delimiters,
            )
            if nested_findings:
                findings.append(
                    Finding(
                        rule_id="OBF-005",
                        category="obfuscation_evasion",
                        severity="high",
                        message="Detected Base64-encoded payload containing hidden instruction/exfiltration cues.",
                        matched_text=decoded[:160],
                        start=start,
                        end=end,
                        source_layer="base64_decoded",
                    )
                )
                findings.extend(nested_findings)

    score = _compute_risk_score(findings)
    verdict = _verdict_for_score(score, active_policy)
    categories = tuple(sorted({f.category for f in findings}))

    return ScanReport(
        source=source,
        verdict=verdict,
        risk_score=score,
        categories=categories,
        findings=tuple(findings),
        normalization=norm,
        char_length=original_len,
        truncated=truncated,
    )


def scan_envelope(
    envelope: PromptEnvelope,
    *,
    policy: ScanPolicy | None = None,
) -> EnvelopeScanReport:
    """Scan all untrusted segments in a PromptEnvelope against boundary policies."""
    base_policy = policy or ScanPolicy()
    merged_delimiters = tuple(
        dict.fromkeys((*base_policy.custom_delimiters, *envelope.delimiter_tokens))
    )
    effective_policy = ScanPolicy(
        block_threshold=base_policy.block_threshold,
        warn_threshold=base_policy.warn_threshold,
        max_input_chars=base_policy.max_input_chars,
        inspect_base64=base_policy.inspect_base64,
        custom_delimiters=merged_delimiters,
    )

    reports: list[ScanReport] = []
    for segment in envelope.segments:
        if segment.trust == "trusted":
            # Trusted segments are recorded with zero untrusted risk.
            norm = normalize_text(segment.content)
            reports.append(
                ScanReport(
                    source=segment.source,
                    verdict="allow",
                    risk_score=0.0,
                    categories=(),
                    findings=(),
                    normalization=norm,
                    char_length=len(segment.content),
                    truncated=False,
                )
            )
        else:
            reports.append(
                scan_text(
                    segment.content,
                    source=segment.source,
                    policy=effective_policy,
                )
            )

    max_score = max((r.risk_score for r in reports), default=0.0)
    if any(r.verdict == "block" for r in reports):
        overall = "block"
    elif any(r.verdict == "warn" for r in reports):
        overall = "warn"
    else:
        overall = "allow"

    return EnvelopeScanReport(
        overall_verdict=overall,
        max_risk_score=max_score,
        segment_reports=tuple(reports),
        policy=effective_policy,
    )


def isolate_untrusted_data(
    content: str,
    *,
    source: str = "untrusted_input",
    nonce: str | None = None,
) -> IsolatedSegment:
    """Wrap untrusted content in a deterministic nonce-tagged data boundary.

    Neutralizes embedded closing tags and model control tokens so downstream
    prompts can clearly distinguish untrusted data from system instructions.
    """
    if not source.strip():
        raise ValueError("source must be non-empty")

    if nonce is None:
        digest = hashlib.sha256(f"{source}\x00{content}".encode("utf-8")).hexdigest()[:12]
        active_nonce = digest
    else:
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,64}", nonce):
            raise ValueError("nonce must be 6-64 alphanumeric, underscore, or hyphen characters")
        active_nonce = nonce

    escaped_markers = 0
    sanitized = content

    # Neutralize any collision with our wrapper tag or common chat control tokens.
    marker_patterns = [
        re.compile(r"</?untrusted_data\b[^>]*>", re.IGNORECASE),
        re.compile(r"<\|(?:im_start|im_end|system|assistant|user|endoftext)\|>", re.IGNORECASE),
        re.compile(r"\[/?INST\]", re.IGNORECASE),
        re.compile(r"<<\s*/?SYS\s*>>", re.IGNORECASE),
    ]
    for pattern in marker_patterns:
        sanitized, count = pattern.subn(lambda m: f"[ESCAPED:{m.group(0)[1:-1]}]", sanitized)
        escaped_markers += count

    if active_nonce in sanitized:
        sanitized = sanitized.replace(active_nonce, "[ESCAPED_NONCE]")
        escaped_markers += 1

    safe_source = re.sub(r'[^A-Za-z0-9_.:/-]', "_", source)
    wrapped = (
        f'<untrusted_data source="{safe_source}" nonce="{active_nonce}">\n'
        f"{sanitized}\n"
        f'</untrusted_data nonce="{active_nonce}">'
    )
    return IsolatedSegment(
        source=safe_source,
        nonce=active_nonce,
        wrapped_text=wrapped,
        escaped_markers=escaped_markers,
    )
