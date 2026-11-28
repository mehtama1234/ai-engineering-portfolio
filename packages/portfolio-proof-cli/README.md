# portfolio-proof-cli

Aggregate test receipts, quantitative benchmarks, architecture summaries, and linked engineering claims into a deterministic, tamper-evident portfolio packet.

## Features

- Zero external runtime dependencies (Python 3.10+ standard library only).
- Weighted readiness scorecard across tests (40 pts), benchmarks (30 pts), architecture completeness (20 pts), and claim-to-evidence traceability (10 pts).
- SHA-256 Merkle root over canonical evidence digests plus a packet-level envelope digest for independent verification.
- HMAC-SHA256 signed proof-bundle manifest generator with artifact-level SHA-256 checksums and constant-time independent signature verifier.
- Self-contained static HTML5 recruiter dossier exporter with HTML escaping and URL scheme sanitization.
- Deterministic `--bench` CLI benchmark reporting throughput and cryptographic integrity receipts.
- JSON, Markdown, and static HTML rendering for hiring packets and repository artifacts.

## Install

```bash
pip install -e packages/portfolio-proof-cli
```

## CLI Usage

Generate a deterministic demonstration packet as JSON:

```bash
portfolio-proof-cli --demo
```

Render the demonstration packet as Markdown or static HTML:

```bash
portfolio-proof-cli demo --format markdown
portfolio-proof-cli demo --format html
```

Build and sign a packet from an input evidence JSON file:

```bash
portfolio-proof-cli build --input evidence.json --output packet.json --markdown-out packet.md --html-out dossier.html
```

Verify an existing packet against tampering:

```bash
portfolio-proof-cli verify --input packet.json
```

Generate an HMAC-SHA256 signed proof-bundle manifest and recruiter HTML dossier:

```bash
portfolio-proof-cli bundle --input packet.json --signing-key "$SIGNING_KEY" --include-html --output manifest.json --html-out dossier.html
```

Independently verify a signed proof-bundle manifest:

```bash
portfolio-proof-cli verify-bundle --input manifest.json --signing-key "$SIGNING_KEY"
```

Run the deterministic scale/stress benchmark (JSON receipt):

```bash
portfolio-proof-cli --bench
```

## Example Output

```json
{
  "candidate_name": "Alex Rivera",
  "merkle_root": "6d7f...",
  "packet_digest": "9b2a...",
  "packet_version": "1.0",
  "role_target": "Systems & Infrastructure Engineer",
  "scorecard": {
    "architecture_score": 20.0,
    "benchmark_score": 30.0,
    "readiness_tier": "hiring_ready",
    "test_score": 40.0,
    "total_score": 100.0,
    "traceability_score": 10.0,
    "warnings": []
  }
}
```
