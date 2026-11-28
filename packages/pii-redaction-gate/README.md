# pii-redaction-gate

Deterministic PII detector and reversible pseudonymizer for emails, US SSNs, Luhn-validated payment cards, ISO 13616 IBANs, phone numbers, AWS/GitHub secrets, and RFC 7519 JWTs. Built with the Python 3.10+ standard library and zero external runtime dependencies.

## Features

- **Validated detectors**:
  - **Emails**: RFC-style address detection with boundary checks.
  - **SSNs**: Delimited 9-digit patterns validated against SSA area/group/serial rules.
  - **Credit cards**: 13–19 digit payment numbers verified with the Luhn checksum and known IIN prefixes (Visa, Mastercard, Amex, Discover, Diners, JCB, UnionPay).
  - **IBANs**: ISO 13616 country-length registry and Mod-97-10 checksum verification with space/hyphen canonicalization.
  - **Phone numbers**: Delimited US and international phone numbers (10–15 digits).
  - **API keys and secrets**: AWS IAM/STS access key IDs (`AKIA`/`ASIA`/etc.), entropy-checked `aws_secret_access_key`, GitHub classic (`gh[pousr]_`) and fine-grained (`github_pat_`) tokens, Slack, Google, prefixed `sk_`/`pk_`, and entropy-filtered labeled secrets.
  - **JWTs**: 3-segment base64url JSON Web Tokens validated for decodable JSON header (`alg`) and payload objects.
- **HMAC-keyed deterministic vault and safe re-hydration**:
  - `HmacPseudonymVault` binds deterministic HMAC-SHA256 tokens to a `key_id` and master secret, authenticating every entry and serialized vault with HMAC tags.
  - `safe_rehydrate` enforces type allowlists/denylists (`RehydrationPolicy`), verifies entry MACs and token-to-value bindings to prevent vault poisoning, blocks nested token smuggling, and performs single-pass non-recursive substitution.
- **Policy gating**: Supports `pseudonymize` or `mask` modes and configurable `block_on_types` for `ALLOW`, `REDACTED`, or `BLOCKED` gate decisions.

## Install

```bash
pip install -e packages/pii-redaction-gate
```

## CLI Usage

Run the built-in end-to-end demo:

```bash
pii-redaction-gate --demo
```

Run the deterministic stress benchmark (JSON receipts):

```bash
pii-redaction-gate --bench
```

Redact text and include the reversible vault:

```bash
pii-redaction-gate redact \
  --text "Contact alice@example.org or DE89 3704 0044 0532 0130 00" \
  --salt "my-project-salt" \
  --include-vault
```

Restore pseudonymized text:

```bash
pii-redaction-gate restore \
  --text "Contact <<PII:EMAIL:7c4f2a91b0>>" \
  --vault-json '{"<<PII:EMAIL:7c4f2a91b0>>": "alice@example.org"}' \
  --strict
```

## Safe Re-hydration API

```python
from pii_redaction_gate import HmacPseudonymVault, PiiType, RehydrationPolicy, safe_rehydrate

vault = HmacPseudonymVault("master-secret-key", key_id="v1")
report = vault.pseudonymize(
    "Email alice@example.org, IBAN DE89 3704 0044 0532 0130 00, Card 4532-0151-1283-0366"
)

# Restore only EMAIL while keeping IBAN and CREDIT_CARD redacted.
result = safe_rehydrate(
    report.redacted_text,
    vault,
    policy=RehydrationPolicy(allowed_types=(PiiType.EMAIL,), strict=True, verify_integrity=True),
)
```
