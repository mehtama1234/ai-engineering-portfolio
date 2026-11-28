"""HMAC-keyed deterministic vault pseudonymization, safe re-hydration, and benchmark."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import random
import time
from collections import Counter
from dataclasses import dataclass, replace
from typing import Any

from .core import (
    GatePolicy,
    GateReport,
    PiiRedactionGate,
    PiiType,
    _TOKEN_RE,
    _canonicalize,
)


class VaultIntegrityError(ValueError):
    """Raised when a vault payload or entry fails HMAC integrity verification."""


@dataclass(frozen=True)
class VaultEntry:
    """Authenticated mapping between a deterministic token and its original value."""

    token: str
    pii_type: PiiType
    original: str
    key_id: str
    entry_mac: str


@dataclass(frozen=True)
class RehydrationPolicy:
    """Policy controlling safe, selective re-hydration of pseudonymized text."""

    allowed_types: tuple[PiiType, ...] | None = None
    deny_types: tuple[PiiType, ...] = ()
    strict: bool = False
    verify_integrity: bool = True
    allow_nested_tokens: bool = False


@dataclass(frozen=True)
class RehydrationReport:
    """Structured audit report returned by safe re-hydration."""

    text: str
    restored_count: int
    skipped_by_policy_count: int
    unknown_tokens: tuple[str, ...]
    verified_tokens: int
    denied_types: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "restored_count": self.restored_count,
            "skipped_by_policy_count": self.skipped_by_policy_count,
            "unknown_tokens": list(self.unknown_tokens),
            "verified_tokens": self.verified_tokens,
            "denied_types": list(self.denied_types),
        }


class HmacPseudonymVault:
    """HMAC-keyed deterministic vault with integrity authentication and safe re-hydration."""

    def __init__(
        self,
        secret_key: str,
        *,
        key_id: str = "v1",
        token_length: int = 10,
    ) -> None:
        if not isinstance(secret_key, str) or not secret_key.strip():
            raise ValueError("secret_key must be a non-empty string")
        if not isinstance(key_id, str) or not key_id.strip():
            raise ValueError("key_id must be a non-empty string")
        if not (6 <= token_length <= 32):
            raise ValueError("token_length must be between 6 and 32")

        self._secret_key = secret_key
        self.key_id = key_id
        self.token_length = token_length
        self._derived_salt = f"{key_id}:{secret_key}"
        self._mac_key = hashlib.sha256(
            f"vault-mac:{key_id}:{secret_key}".encode("utf-8")
        ).digest()
        self._entries: dict[str, VaultEntry] = {}

    def __len__(self) -> int:
        return len(self._entries)

    def derive_token(self, pii_type: PiiType, raw_value: str) -> str:
        """Deterministically derive an HMAC-SHA256 pseudonym token."""
        canonical = _canonicalize(pii_type, raw_value)
        digest = hmac.new(
            self._derived_salt.encode("utf-8"),
            f"{pii_type.value}:{canonical}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()[: self.token_length]
        return f"<<PII:{pii_type.value}:{digest}>>"

    def _compute_entry_mac(
        self,
        token: str,
        pii_type: PiiType,
        original: str,
    ) -> str:
        payload = f"{self.key_id}|{token}|{pii_type.value}|{original}".encode("utf-8")
        return hmac.new(self._mac_key, payload, hashlib.sha256).hexdigest()

    def register(self, pii_type: PiiType, original_value: str) -> VaultEntry:
        """Register an original value and return its authenticated VaultEntry."""
        token = self.derive_token(pii_type, original_value)
        existing = self._entries.get(token)
        if existing is not None:
            return existing
        entry = VaultEntry(
            token=token,
            pii_type=pii_type,
            original=original_value,
            key_id=self.key_id,
            entry_mac=self._compute_entry_mac(token, pii_type, original_value),
        )
        self._entries[token] = entry
        return entry

    def get(self, token: str) -> VaultEntry | None:
        """Return the VaultEntry for a token, if present."""
        return self._entries.get(token)

    def verify_entry(self, entry: VaultEntry) -> bool:
        """Verify entry MAC and deterministic token-to-value HMAC binding."""
        if entry.key_id != self.key_id:
            raise VaultIntegrityError(
                f"key_id mismatch for token {entry.token}: expected {self.key_id!r}, got {entry.key_id!r}"
            )
        expected_mac = self._compute_entry_mac(entry.token, entry.pii_type, entry.original)
        if not hmac.compare_digest(entry.entry_mac, expected_mac):
            raise VaultIntegrityError(f"entry MAC verification failed for token {entry.token}")
        expected_token = self.derive_token(entry.pii_type, entry.original)
        if not hmac.compare_digest(entry.token, expected_token):
            raise VaultIntegrityError(f"token binding mismatch for token {entry.token}")
        return True

    def verify_all(self) -> bool:
        """Verify integrity of every entry stored in the vault."""
        for entry in self._entries.values():
            self.verify_entry(entry)
        return True

    def pseudonymize(
        self,
        text: str,
        *,
        policy: GatePolicy | None = None,
    ) -> GateReport:
        """Detect and pseudonymize PII in text, recording authenticated entries in this vault."""
        if policy is None:
            effective_policy = GatePolicy(
                secret_salt=self._derived_salt,
                mode="pseudonymize",
                token_length=self.token_length,
            )
        else:
            effective_policy = replace(
                policy,
                secret_salt=self._derived_salt,
                mode="pseudonymize",
                token_length=self.token_length,
            )

        gate = PiiRedactionGate(effective_policy)
        report, _ = gate.redact(text)
        for match in report.matches:
            self.register(match.pii_type, match.value)
        return report

    def rehydrate(
        self,
        redacted_text: str,
        policy: RehydrationPolicy | None = None,
    ) -> RehydrationReport:
        """Safely re-hydrate pseudonymized text with integrity checks and type filtering."""
        if not isinstance(redacted_text, str):
            raise TypeError("redacted_text must be a string")

        pol = policy or RehydrationPolicy()
        allowed_set = set(pol.allowed_types) if pol.allowed_types is not None else None
        deny_set = set(pol.deny_types)

        restored_count = 0
        skipped_by_policy_count = 0
        verified_tokens = 0
        unknown_tokens: list[str] = []
        denied_types: set[str] = set()

        def _replace(match: Any) -> str:
            nonlocal restored_count, skipped_by_policy_count, verified_tokens
            token = match.group(0)
            entry = self._entries.get(token)
            if entry is None:
                if pol.strict:
                    raise KeyError(f"unknown pseudonym token: {token}")
                unknown_tokens.append(token)
                return token

            if pol.verify_integrity:
                self.verify_entry(entry)
                verified_tokens += 1

            if not pol.allow_nested_tokens and _TOKEN_RE.search(entry.original):
                raise VaultIntegrityError(
                    f"nested token smuggling detected in vault entry for {token}"
                )

            if entry.pii_type in deny_set or (
                allowed_set is not None and entry.pii_type not in allowed_set
            ):
                skipped_by_policy_count += 1
                denied_types.add(entry.pii_type.value)
                return token

            restored_count += 1
            return entry.original

        # Single-pass regex substitution prevents recursive token expansion.
        restored_text = _TOKEN_RE.sub(_replace, redacted_text)
        return RehydrationReport(
            text=restored_text,
            restored_count=restored_count,
            skipped_by_policy_count=skipped_by_policy_count,
            unknown_tokens=tuple(unknown_tokens),
            verified_tokens=verified_tokens,
            denied_types=tuple(sorted(denied_types)),
        )

    def _compute_vault_mac(self, entries_payload: dict[str, dict[str, str]]) -> str:
        canonical = json.dumps(
            {
                "key_id": self.key_id,
                "token_length": self.token_length,
                "entries": entries_payload,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hmac.new(self._mac_key, canonical, hashlib.sha256).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        """Serialize the vault with per-entry and top-level HMAC authentication."""
        entries_payload = {
            token: {
                "pii_type": self._entries[token].pii_type.value,
                "original": self._entries[token].original,
                "entry_mac": self._entries[token].entry_mac,
            }
            for token in sorted(self._entries)
        }
        return {
            "key_id": self.key_id,
            "token_length": self.token_length,
            "entries": entries_payload,
            "vault_mac": self._compute_vault_mac(entries_payload),
        }

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        *,
        secret_key: str,
        verify: bool = True,
    ) -> HmacPseudonymVault:
        """Reconstruct and authenticate an HmacPseudonymVault from a serialized dict."""
        if not isinstance(data, dict) or "entries" not in data:
            raise VaultIntegrityError("serialized vault must be a dict containing 'entries'")
        key_id = str(data.get("key_id", "v1"))
        token_length = int(data.get("token_length", 10))
        vault = cls(secret_key, key_id=key_id, token_length=token_length)

        entries_data = data["entries"]
        if not isinstance(entries_data, dict):
            raise VaultIntegrityError("vault 'entries' must be a dict")

        if verify:
            provided_vault_mac = str(data.get("vault_mac", ""))
            expected_vault_mac = vault._compute_vault_mac(entries_data)
            if not provided_vault_mac or not hmac.compare_digest(
                provided_vault_mac, expected_vault_mac
            ):
                raise VaultIntegrityError("vault_mac verification failed")

        for token, raw_entry in entries_data.items():
            if not isinstance(raw_entry, dict):
                raise VaultIntegrityError(f"invalid entry for token {token!r}")
            try:
                pii_type = PiiType(str(raw_entry["pii_type"]))
                original = str(raw_entry["original"])
                entry_mac = str(raw_entry["entry_mac"])
            except (KeyError, ValueError) as exc:
                raise VaultIntegrityError(f"malformed vault entry for token {token!r}") from exc
            entry = VaultEntry(
                token=str(token),
                pii_type=pii_type,
                original=original,
                key_id=key_id,
                entry_mac=entry_mac,
            )
            if verify:
                vault.verify_entry(entry)
            vault._entries[entry.token] = entry
        return vault


def safe_rehydrate(
    redacted_text: str,
    vault: HmacPseudonymVault,
    policy: RehydrationPolicy | None = None,
) -> RehydrationReport:
    """Safely re-hydrate redacted text using an authenticated HmacPseudonymVault."""
    return vault.rehydrate(redacted_text, policy=policy)


def _make_luhn_card(prefix: str, total_len: int, rng: random.Random) -> str:
    body = [int(ch) for ch in prefix]
    while len(body) < total_len - 1:
        body.append(rng.randint(0, 9))
    # Compute Luhn check digit for final position.
    total = 0
    for idx, digit in enumerate(reversed(body)):
        val = digit * 2 if idx % 2 == 0 else digit
        if val > 9:
            val -= 9
        total += val
    check_digit = (10 - (total % 10)) % 10
    body.append(check_digit)
    return "".join(str(d) for d in body)


def _make_jwt(subject: str, sig_suffix: str) -> str:
    header = base64.urlsafe_b64encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8")
    ).decode("ascii").rstrip("=")
    payload = base64.urlsafe_b64encode(
        json.dumps({"sub": subject, "scope": "billing:read"}, separators=(",", ":")).encode("utf-8")
    ).decode("ascii").rstrip("=")
    return f"{header}.{payload}.sig{sig_suffix}abcdef1234"


_VALID_IBANS: tuple[str, ...] = (
    "DE89 3704 0044 0532 0130 00",
    "GB29 NWBK 6016 1331 9268 19",
    "FR14 2004 1010 0505 0001 3M02 606",
    "NL91 ABNA 0417 1643 00",
)

_DECOY_TEXT = (
    "Decoys: card 4532-0151-1283-0367, IBAN DE00 3704 0044 0532 0130 00, "
    "SSN 666-00-1234, JWT eyJub3RfanNvbg.eyJub3RfanNvbg.short, "
    "api_key=aaaaaaaaaaaaaaaaaaaaaaaa."
)


def run_benchmark(iterations: int = 100, seed: int = 42) -> dict[str, Any]:
    """Run a fast deterministic stress benchmark across all detectors and safe re-hydration."""
    if iterations < 1:
        raise ValueError("iterations must be >= 1")

    rng = random.Random(seed)
    docs: list[str] = []
    for idx in range(iterations):
        card_digits = _make_luhn_card("453201", 16, rng)
        card_fmt = f"{card_digits[:4]}-{card_digits[4:8]}-{card_digits[8:12]}-{card_digits[12:]}"
        iban = _VALID_IBANS[idx % len(_VALID_IBANS)]
        aws_key = f"ASIA{idx:04d}ABCDEFGH1234"
        gh_pat = f"github_pat_11A{idx:04d}XYZ9876543210abcdefgh"
        jwt_tok = _make_jwt(f"user-{idx}", f"{idx:04d}")
        doc = (
            f"Record {idx}: user{idx}@example.org | +1 (415) 555-{1000 + (idx % 8999):04d} | "
            f"SSN 123-45-{1000 + (idx % 8999):04d} | Card {card_fmt} | IBAN {iban} | "
            f"AWS {aws_key} | GH {gh_pat} | Auth {jwt_tok}."
        )
        docs.append(doc)

    vault = HmacPseudonymVault("bench-master-key-2026", key_id="bench-v1")
    selective_policy = RehydrationPolicy(
        allowed_types=(PiiType.EMAIL, PiiType.PHONE),
        deny_types=(PiiType.CREDIT_CARD, PiiType.IBAN, PiiType.JWT, PiiType.API_KEY, PiiType.SSN),
        strict=True,
        verify_integrity=True,
    )
    full_policy = RehydrationPolicy(strict=True, verify_integrity=True)

    counts_by_type: Counter[str] = Counter()
    total_chars = 0
    exact_round_trips = 0
    selective_verified = 0

    t0 = time.perf_counter()
    for doc in docs:
        total_chars += len(doc)
        report = vault.pseudonymize(doc)
        for pii_type, count in report.counts_by_type.items():
            counts_by_type[pii_type] += count

        full_res = safe_rehydrate(report.redacted_text, vault, policy=full_policy)
        if full_res.text == doc:
            exact_round_trips += 1

        sel_res = safe_rehydrate(report.redacted_text, vault, policy=selective_policy)
        if sel_res.restored_count == 2 and sel_res.skipped_by_policy_count == 6:
            selective_verified += 1

    # Verify adversarial decoy document yields zero false positives.
    decoy_report = vault.pseudonymize(_DECOY_TEXT)
    decoy_false_positives = len(decoy_report.matches)
    elapsed_sec = max(time.perf_counter() - t0, 1e-9)

    deterministic_summary = {
        "iterations": iterations,
        "seed": seed,
        "total_chars": total_chars,
        "total_matches": sum(counts_by_type.values()),
        "matches_by_type": dict(sorted(counts_by_type.items())),
        "vault_entries": len(vault),
        "decoy_false_positives": decoy_false_positives,
        "round_trip_exact_rate": round(exact_round_trips / iterations, 6),
        "selective_rehydration_exact_rate": round(selective_verified / iterations, 6),
    }
    receipt_sha256 = hashlib.sha256(
        json.dumps(deterministic_summary, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return {
        "mode": "bench",
        **deterministic_summary,
        "elapsed_ms": round(elapsed_sec * 1000.0, 3),
        "docs_per_sec": round(iterations / elapsed_sec, 1),
        "mb_per_sec": round((total_chars / (1024 * 1024)) / elapsed_sec, 3),
        "receipt_sha256": receipt_sha256,
    }
