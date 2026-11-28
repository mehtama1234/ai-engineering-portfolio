# pii-redaction-gate

Deterministic PII detector and reversible pseudonymizer for emails, US SSNs, payment cards, phone numbers, and API keys. Built with the Python 3.10+ standard library and zero external runtime dependencies.

## Features

- **Validated detectors**:
  - **Emails**: RFC-style address detection with boundary checks.
  - **SSNs**: Delimited 9-digit patterns validated against SSA area/group/serial rules.
  - **Credit cards**: 13–19 digit payment numbers verified with the Luhn checksum and known IIN prefixes.
  - **Phone numbers**: Delimited US and international phone numbers (10–15 digits).
  - **API keys**: Common provider formats (AWS, GitHub, Slack, Google, prefixed `sk_`/`pk_`) plus Shannon-entropy-filtered labeled secrets.
- **Deterministic HMAC pseudonymization**: Uses HMAC-SHA256 with a configurable salt so identical canonical values map to identical tokens (`<<PII:TYPE:HEX>>`), preserving referential integrity across prompts or records.
- **Reversible vault**: Exports and restores token-to-value mappings cleanly, with optional strict mode for missing tokens.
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

Redact text and include the reversible vault:

```bash
pii-redaction-gate redact \
  --text "Contact alice@example.org or 123-45-6789" \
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

## Example Output

```json
{
  "mode": "demo",
  "report": {
    "blocked_types": [],
    "counts_by_type": {
      "API_KEY": 1,
      "CREDIT_CARD": 1,
      "EMAIL": 2,
      "PHONE": 1,
      "SSN": 1
    },
    "decision": "REDACTED",
    "match_count": 6,
    "original_length": 161,
    "redacted_length": 203
  },
  "round_trip_exact_match": true,
  "vault_size": 5
}
```
