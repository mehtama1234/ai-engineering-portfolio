"""Core PII detection, validation, and reversible pseudonymization engine."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Iterable, Literal


class PiiType(str, Enum):
    """Supported personally identifiable information and secret categories."""

    EMAIL = "EMAIL"
    SSN = "SSN"
    CREDIT_CARD = "CREDIT_CARD"
    PHONE = "PHONE"
    API_KEY = "API_KEY"
    IBAN = "IBAN"
    JWT = "JWT"


class GateDecision(str, Enum):
    """Outcome of passing text through the redaction gate."""

    ALLOW = "ALLOW"
    REDACTED = "REDACTED"
    BLOCKED = "BLOCKED"


_TYPE_PRIORITY: dict[PiiType, int] = {
    PiiType.JWT: 7,
    PiiType.API_KEY: 6,
    PiiType.IBAN: 5,
    PiiType.EMAIL: 4,
    PiiType.CREDIT_CARD: 3,
    PiiType.SSN: 2,
    PiiType.PHONE: 1,
}

# Compiled detection patterns.
_EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])"
    r"([A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9-]{1,63}\.)+[A-Za-z]{2,24})"
    r"(?![A-Za-z0-9._%+-])"
)

_SSN_RE = re.compile(
    r"(?<!\d)(\d{3})([-\s])(\d{2})\2(\d{4})(?!\d)"
)

_CARD_RE = re.compile(
    r"(?<!\d)((?:\d[ -]?){13,19})(?!\d)"
)

_PHONE_RE = re.compile(
    r"(?<![A-Za-z0-9+])"
    r"("
    r"(?:\+\d{1,3}[\s.-]?)?"
    r"(?:\(\d{2,4}\)|\d{2,4})"
    r"[\s.-]\d{3,4}[\s.-]\d{3,4}"
    r"(?:[\s.-]\d{1,4})?"
    r")"
    r"(?!\d)"
)

_IBAN_RE = re.compile(
    r"(?<![A-Za-z0-9])([A-Z]{2}\d{2}(?:[ -]?[A-Z0-9]){11,30})(?![A-Za-z0-9])"
)

_JWT_RE = re.compile(
    r"(?<![A-Za-z0-9_-])(eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})(?![A-Za-z0-9_-])"
)

_API_KEY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "aws_access_key",
        re.compile(r"\b((?:AKIA|ASIA|ABIA|ACCA|AGPA|AIDA|AIPA|ANPA|ANVA|AROA)[0-9A-Z]{16})\b"),
    ),
    (
        "aws_secret_access_key",
        re.compile(
            r"(?i)aws[_-]?secret(?:[_-]?access)?[_-]?key"
            r"[\s:=]+['\"]?([A-Za-z0-9/+=]{40})['\"]?"
        ),
    ),
    ("github_token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{20,})\b")),
    ("github_fine_grained_pat", re.compile(r"\b(github_pat_[A-Za-z0-9_]{22,255})\b")),
    ("slack_token", re.compile(r"\b(xox[baprs]-[0-9A-Za-z-]{10,})\b")),
    ("google_api_key", re.compile(r"\b(AIza[0-9A-Za-z_-]{35})\b")),
    ("prefixed_secret", re.compile(r"\b((?:sk|pk|rk)_(?:live|test|proj)_[A-Za-z0-9_-]{16,})\b")),
    ("openai_legacy_key", re.compile(r"\b(sk-[A-Za-z0-9]{20,})\b")),
    (
        "labeled_secret",
        re.compile(
            r"(?i)(?:api[_-]?key|secret[_-]?key|access[_-]?token|bearer)"
            r"[\s:=]+['\"]?([A-Za-z0-9_\-./+=]{20,})['\"]?"
        ),
    ),
)

_TOKEN_RE = re.compile(
    r"<<PII:(EMAIL|SSN|CREDIT_CARD|PHONE|API_KEY|IBAN|JWT):([0-9a-f]{6,32})>>"
)

# ISO 13616 IBAN lengths by ISO 3166-1 alpha-2 country code.
_IBAN_COUNTRY_LENGTHS: dict[str, int] = {
    "AD": 24, "AE": 23, "AL": 28, "AT": 20, "AZ": 28, "BA": 20, "BE": 16,
    "BG": 22, "BH": 22, "BR": 29, "BY": 28, "CH": 21, "CR": 22, "CY": 28,
    "CZ": 24, "DE": 22, "DK": 18, "DO": 28, "EE": 20, "ES": 24, "FI": 18,
    "FO": 18, "FR": 27, "GB": 22, "GE": 22, "GI": 23, "GL": 18, "GR": 27,
    "GT": 28, "HR": 21, "HU": 28, "IE": 22, "IL": 23, "IQ": 23, "IS": 26,
    "IT": 27, "JO": 30, "KW": 30, "KZ": 20, "LB": 28, "LC": 32, "LI": 21,
    "LT": 20, "LU": 20, "LV": 21, "MC": 27, "MD": 24, "ME": 22, "MK": 19,
    "MR": 27, "MT": 31, "MU": 30, "NL": 18, "NO": 15, "PK": 24, "PL": 28,
    "PS": 29, "PT": 25, "QA": 29, "RO": 24, "RS": 22, "SA": 24, "SC": 31,
    "SE": 24, "SI": 19, "SK": 24, "SM": 27, "ST": 25, "TL": 23, "TN": 24,
    "TR": 26, "UA": 29, "VA": 22, "VG": 24, "XK": 20,
}


def luhn_check(digits: str) -> bool:
    """Return True if a digit string satisfies the Luhn checksum."""
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    parity = len(digits) % 2
    for idx, ch in enumerate(digits):
        val = int(ch)
        if idx % 2 == parity:
            val *= 2
            if val > 9:
                val -= 9
        total += val
    return total % 10 == 0


def shannon_entropy(value: str) -> float:
    """Compute Shannon entropy in bits per character."""
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _is_valid_ssn_parts(area: str, group: str, serial: str) -> bool:
    """Validate US SSN parts against SSA allocation rules."""
    area_num = int(area)
    if area_num == 0 or area_num == 666 or area_num >= 900:
        return False
    if group == "00" or serial == "0000":
        return False
    return True


def iban_check(value: str) -> bool:
    """Return True if value is a valid ISO 13616 IBAN passing Mod-97-10."""
    compact = "".join(ch for ch in value if ch not in (" ", "-")).upper()
    if len(compact) < 15 or len(compact) > 34 or not compact.isalnum():
        return False
    country = compact[:2]
    expected_len = _IBAN_COUNTRY_LENGTHS.get(country)
    if expected_len is None or len(compact) != expected_len:
        return False
    if not compact[2:4].isdigit():
        return False
    rearranged = compact[4:] + compact[:4]
    remainder = 0
    for ch in rearranged:
        if ch.isdigit():
            remainder = (remainder * 10 + int(ch)) % 97
        else:
            num = ord(ch) - 55  # 'A' -> 10 .. 'Z' -> 35
            remainder = (remainder * 100 + num) % 97
    return remainder == 1


def is_valid_jwt(token: str) -> bool:
    """Return True if token is a structurally valid 3-segment JSON Web Token."""
    parts = token.split(".")
    if len(parts) != 3:
        return False
    header_b64, payload_b64, sig_b64 = parts
    if not (header_b64 and payload_b64 and len(sig_b64) >= 8):
        return False
    try:
        header_raw = base64.urlsafe_b64decode(header_b64 + "=" * (-len(header_b64) % 4))
        payload_raw = base64.urlsafe_b64decode(payload_b64 + "=" * (-len(payload_b64) % 4))
        header = json.loads(header_raw.decode("utf-8"))
        payload = json.loads(payload_raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return False
    return (
        isinstance(header, dict)
        and isinstance(payload, dict)
        and isinstance(header.get("alg"), str)
        and bool(header["alg"].strip())
    )


def card_network(digits: str) -> str | None:
    """Identify the payment card network for a digit string, or None if unknown."""
    if not digits.isdigit():
        return None
    if digits.startswith("4") and len(digits) in (13, 16, 19):
        return "visa"
    if len(digits) == 16:
        p2 = int(digits[:2])
        p4 = int(digits[:4])
        if 51 <= p2 <= 55 or 2221 <= p4 <= 2720:
            return "mastercard"
    if len(digits) == 15 and digits[:2] in ("34", "37"):
        return "amex"
    if len(digits) in (16, 19) and (
        digits.startswith("6011")
        or digits.startswith("65")
        or 644 <= int(digits[:3]) <= 649
    ):
        return "discover"
    if len(digits) == 14 and (
        digits[:2] in ("36", "38") or 300 <= int(digits[:3]) <= 305
    ):
        return "diners"
    if len(digits) == 16 and 3528 <= int(digits[:4]) <= 3589:
        return "jcb"
    if 16 <= len(digits) <= 19 and digits.startswith("62"):
        return "unionpay"
    return None


def _has_known_card_prefix(digits: str) -> bool:
    """Check whether card digits start with a standard payment network prefix."""
    return card_network(digits) is not None


def _canonicalize(pii_type: PiiType, raw_value: str) -> str:
    """Normalize a detected value for deterministic pseudonym derivation."""
    if pii_type == PiiType.EMAIL:
        return raw_value.strip().lower()
    if pii_type in (PiiType.SSN, PiiType.CREDIT_CARD, PiiType.PHONE):
        return "".join(ch for ch in raw_value if ch.isdigit())
    if pii_type == PiiType.IBAN:
        return "".join(ch for ch in raw_value if ch.isalnum()).upper()
    return raw_value.strip()


@dataclass(frozen=True)
class GatePolicy:
    """Configuration controlling detection, pseudonymization, and gate decisions."""

    secret_salt: str = "pii-redaction-gate-default-salt"
    enabled_types: tuple[PiiType, ...] = (
        PiiType.EMAIL,
        PiiType.SSN,
        PiiType.CREDIT_CARD,
        PiiType.PHONE,
        PiiType.API_KEY,
        PiiType.IBAN,
        PiiType.JWT,
    )
    mode: Literal["pseudonymize", "mask"] = "pseudonymize"
    block_on_types: tuple[PiiType, ...] = ()
    token_length: int = 10
    min_labeled_secret_entropy: float = 3.2

    def __post_init__(self) -> None:
        if not isinstance(self.secret_salt, str) or not self.secret_salt.strip():
            raise ValueError("secret_salt must be a non-empty string")
        if self.mode not in ("pseudonymize", "mask"):
            raise ValueError(f"unsupported mode: {self.mode!r}")
        if not (6 <= self.token_length <= 32):
            raise ValueError("token_length must be between 6 and 32")
        if not self.enabled_types:
            raise ValueError("enabled_types must contain at least one PiiType")
        if self.min_labeled_secret_entropy < 0:
            raise ValueError("min_labeled_secret_entropy must be non-negative")


@dataclass(frozen=True)
class PiiMatch:
    """A single detected PII span and its replacement token."""

    pii_type: PiiType
    start: int
    end: int
    value: str
    token: str
    rule: str
    confidence: float = 1.0

    def to_dict(self, *, include_raw: bool = False) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "pii_type": self.pii_type.value,
            "start": self.start,
            "end": self.end,
            "token": self.token,
            "rule": self.rule,
            "confidence": self.confidence,
        }
        if include_raw:
            payload["value"] = self.value
        return payload


@dataclass
class PseudonymVault:
    """Reversible mapping between deterministic pseudonym tokens and original values."""

    token_to_value: dict[str, str] = field(default_factory=dict)
    token_to_type: dict[str, str] = field(default_factory=dict)

    def register(self, token: str, pii_type: PiiType, original_value: str) -> None:
        """Record a token -> original value mapping (preserves first-seen value)."""
        self.token_to_value.setdefault(token, original_value)
        self.token_to_type.setdefault(token, pii_type.value)

    def lookup(self, token: str) -> str | None:
        """Return original value for a token if present."""
        return self.token_to_value.get(token)

    def to_dict(self) -> dict[str, Any]:
        """Serialize vault deterministically to a JSON-compatible dictionary."""
        return {
            "entries": {
                token: {
                    "pii_type": self.token_to_type.get(token, "UNKNOWN"),
                    "original": self.token_to_value[token],
                }
                for token in sorted(self.token_to_value)
            }
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PseudonymVault:
        """Reconstruct a PseudonymVault from serialized dict or flat token->value mapping."""
        vault = cls()
        if "entries" in data and isinstance(data["entries"], dict):
            for token, entry in data["entries"].items():
                if not isinstance(entry, dict) or "original" not in entry:
                    raise ValueError(f"invalid vault entry for token {token!r}")
                vault.token_to_value[token] = str(entry["original"])
                vault.token_to_type[token] = str(entry.get("pii_type", "UNKNOWN"))
            return vault
        for token, original in data.items():
            vault.token_to_value[str(token)] = str(original)
            match = _TOKEN_RE.fullmatch(str(token))
            vault.token_to_type[str(token)] = match.group(1) if match else "UNKNOWN"
        return vault


@dataclass(frozen=True)
class GateReport:
    """Structured result of running text through the PII redaction gate."""

    decision: GateDecision
    original_length: int
    redacted_text: str
    matches: tuple[PiiMatch, ...]
    counts_by_type: dict[str, int]
    blocked_types: tuple[str, ...]

    def to_dict(self, *, include_raw: bool = False) -> dict[str, Any]:
        return {
            "decision": self.decision.value,
            "original_length": self.original_length,
            "redacted_length": len(self.redacted_text),
            "redacted_text": self.redacted_text,
            "match_count": len(self.matches),
            "counts_by_type": dict(sorted(self.counts_by_type.items())),
            "blocked_types": list(self.blocked_types),
            "matches": [m.to_dict(include_raw=include_raw) for m in self.matches],
        }


class PiiRedactionGate:
    """Deterministic PII detector, redactor, and reversible pseudonymizer."""

    def __init__(self, policy: GatePolicy | None = None) -> None:
        self.policy = policy or GatePolicy()

    def make_token(self, pii_type: PiiType, raw_value: str) -> str:
        """Generate a deterministic replacement token or mask for a PII value."""
        if self.policy.mode == "mask":
            return f"[REDACTED:{pii_type.value}]"
        canonical = _canonicalize(pii_type, raw_value)
        digest = hmac.new(
            self.policy.secret_salt.encode("utf-8"),
            f"{pii_type.value}:{canonical}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[: self.policy.token_length]
        return f"<<PII:{pii_type.value}:{digest}>>"

    def detect(self, text: str) -> list[PiiMatch]:
        """Detect and disambiguate all enabled PII entities in text."""
        if not isinstance(text, str):
            raise TypeError("text must be a string")
        if not text:
            return []

        enabled = set(self.policy.enabled_types)
        candidates: list[PiiMatch] = []

        if PiiType.JWT in enabled:
            candidates.extend(self._scan_jwts(text))
        if PiiType.API_KEY in enabled:
            candidates.extend(self._scan_api_keys(text))
        if PiiType.IBAN in enabled:
            candidates.extend(self._scan_ibans(text))
        if PiiType.EMAIL in enabled:
            candidates.extend(self._scan_emails(text))
        if PiiType.CREDIT_CARD in enabled:
            candidates.extend(self._scan_credit_cards(text))
        if PiiType.SSN in enabled:
            candidates.extend(self._scan_ssns(text))
        if PiiType.PHONE in enabled:
            candidates.extend(self._scan_phones(text))

        return self._resolve_overlaps(candidates)

    def redact(
        self,
        text: str,
        vault: PseudonymVault | None = None,
    ) -> tuple[GateReport, PseudonymVault]:
        """Redact or pseudonymize detected PII and return a GateReport and vault."""
        active_vault = vault if vault is not None else PseudonymVault()
        matches = self.detect(text)

        pieces: list[str] = []
        cursor = 0
        counts: Counter[str] = Counter()
        for match in matches:
            pieces.append(text[cursor : match.start])
            pieces.append(match.token)
            cursor = match.end
            counts[match.pii_type.value] += 1
            if self.policy.mode == "pseudonymize":
                active_vault.register(match.token, match.pii_type, match.value)
        pieces.append(text[cursor:])
        redacted_text = "".join(pieces)

        blocked_set = set(self.policy.block_on_types)
        triggered_blocks = tuple(
            sorted({m.pii_type.value for m in matches if m.pii_type in blocked_set})
        )

        if triggered_blocks:
            decision = GateDecision.BLOCKED
        elif matches:
            decision = GateDecision.REDACTED
        else:
            decision = GateDecision.ALLOW

        report = GateReport(
            decision=decision,
            original_length=len(text),
            redacted_text=redacted_text,
            matches=tuple(matches),
            counts_by_type=dict(sorted(counts.items())),
            blocked_types=triggered_blocks,
        )
        return report, active_vault

    def restore(
        self,
        redacted_text: str,
        vault: PseudonymVault,
        *,
        strict: bool = False,
    ) -> str:
        """Restore pseudonym tokens in text back to original values using vault."""
        if not isinstance(redacted_text, str):
            raise TypeError("redacted_text must be a string")

        def _replace(match: re.Match[str]) -> str:
            token = match.group(0)
            original = vault.lookup(token)
            if original is None:
                if strict:
                    raise KeyError(f"unknown pseudonym token: {token}")
                return token
            return original

        return _TOKEN_RE.sub(_replace, redacted_text)

    def _scan_emails(self, text: str) -> list[PiiMatch]:
        results: list[PiiMatch] = []
        for m in _EMAIL_RE.finditer(text):
            val = m.group(1)
            results.append(
                PiiMatch(
                    pii_type=PiiType.EMAIL,
                    start=m.start(1),
                    end=m.end(1),
                    value=val,
                    token=self.make_token(PiiType.EMAIL, val),
                    rule="email_rfc_pattern",
                    confidence=0.98,
                )
            )
        return results

    def _scan_ssns(self, text: str) -> list[PiiMatch]:
        results: list[PiiMatch] = []
        for m in _SSN_RE.finditer(text):
            area, _, group, serial = m.group(1), m.group(2), m.group(3), m.group(4)
            if not _is_valid_ssn_parts(area, group, serial):
                continue
            val = m.group(0)
            results.append(
                PiiMatch(
                    pii_type=PiiType.SSN,
                    start=m.start(0),
                    end=m.end(0),
                    value=val,
                    token=self.make_token(PiiType.SSN, val),
                    rule="us_ssn_ssa_validated",
                    confidence=0.95,
                )
            )
        return results

    def _scan_credit_cards(self, text: str) -> list[PiiMatch]:
        results: list[PiiMatch] = []
        for m in _CARD_RE.finditer(text):
            raw = m.group(1).strip()
            start = m.start(1) + (len(m.group(1)) - len(m.group(1).lstrip()))
            end = start + len(raw)
            digits = "".join(ch for ch in raw if ch.isdigit())
            if not luhn_check(digits):
                continue
            if not _has_known_card_prefix(digits):
                continue
            results.append(
                PiiMatch(
                    pii_type=PiiType.CREDIT_CARD,
                    start=start,
                    end=end,
                    value=raw,
                    token=self.make_token(PiiType.CREDIT_CARD, raw),
                    rule="payment_card_luhn_iin",
                    confidence=0.99,
                )
            )
        return results

    def _scan_phones(self, text: str) -> list[PiiMatch]:
        results: list[PiiMatch] = []
        for m in _PHONE_RE.finditer(text):
            val = m.group(1)
            digits = "".join(ch for ch in val if ch.isdigit())
            if not (10 <= len(digits) <= 15):
                continue
            # Reject obvious ISO dates like 2026-11-28 or similar non-phone strings.
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
                continue
            results.append(
                PiiMatch(
                    pii_type=PiiType.PHONE,
                    start=m.start(1),
                    end=m.end(1),
                    value=val,
                    token=self.make_token(PiiType.PHONE, val),
                    rule="phone_delimited_pattern",
                    confidence=0.88,
                )
            )
        return results

    def _scan_ibans(self, text: str) -> list[PiiMatch]:
        results: list[PiiMatch] = []
        for m in _IBAN_RE.finditer(text):
            val = m.group(1)
            if not iban_check(val):
                continue
            results.append(
                PiiMatch(
                    pii_type=PiiType.IBAN,
                    start=m.start(1),
                    end=m.end(1),
                    value=val,
                    token=self.make_token(PiiType.IBAN, val),
                    rule="iban_iso13616_mod97",
                    confidence=0.99,
                )
            )
        return results

    def _scan_jwts(self, text: str) -> list[PiiMatch]:
        results: list[PiiMatch] = []
        for m in _JWT_RE.finditer(text):
            val = m.group(1)
            if not is_valid_jwt(val):
                continue
            results.append(
                PiiMatch(
                    pii_type=PiiType.JWT,
                    start=m.start(1),
                    end=m.end(1),
                    value=val,
                    token=self.make_token(PiiType.JWT, val),
                    rule="jwt_rfc7519_validated",
                    confidence=0.99,
                )
            )
        return results

    def _scan_api_keys(self, text: str) -> list[PiiMatch]:
        results: list[PiiMatch] = []
        for rule_name, pattern in _API_KEY_PATTERNS:
            for m in pattern.finditer(text):
                val = m.group(1)
                if rule_name in ("labeled_secret", "aws_secret_access_key"):
                    if shannon_entropy(val) < self.policy.min_labeled_secret_entropy:
                        continue
                results.append(
                    PiiMatch(
                        pii_type=PiiType.API_KEY,
                        start=m.start(1),
                        end=m.end(1),
                        value=val,
                        token=self.make_token(PiiType.API_KEY, val),
                        rule=rule_name,
                        confidence=0.97 if rule_name != "labeled_secret" else 0.90,
                    )
                )
        return results

    @staticmethod
    def _resolve_overlaps(candidates: Iterable[PiiMatch]) -> list[PiiMatch]:
        """Deterministically resolve overlapping matches by priority, span length, and position."""
        ranked = sorted(
            candidates,
            key=lambda m: (
                -_TYPE_PRIORITY[m.pii_type],
                -(m.end - m.start),
                m.start,
                m.end,
            ),
        )
        accepted: list[PiiMatch] = []
        for cand in ranked:
            overlaps = any(
                not (cand.end <= existing.start or cand.start >= existing.end)
                for existing in accepted
            )
            if not overlaps:
                accepted.append(cand)
        accepted.sort(key=lambda m: (m.start, m.end))
        return accepted
