# citation-verifier

Verify that every claim sentence in a generated answer is supported by an exact retrieved span.

## What It Checks

- **Sentence-level claim splitting**: Separates generated answers into claim sentences while preserving decimals, abbreviations, and inline bracket citations (`[s1]`, `[doc1, doc2]`).
- **Exact span alignment**: Locates the tightest exact substring in the cited source span covering the claim's content tokens.
- **Numeric exactness**: Flags claims whose numbers, percentages, or currency figures do not appear in the cited span.
- **Numeric & entity contradiction detection** (`detect_contradictions`): Catches swapped numbers/percentages across entities or ranges, unit mismatches (`42%` vs `42ms`), entity role swaps, entity substitutions, clause-level negation flips, and directional antonyms (`increased` vs `decreased`).
- **XSS-safe HTML diff highlighting** (`render_html_diff`, `render_report_html`): Produces escaped token-level HTML diffs with contradiction markers using Python's `html.escape(..., quote=True)` and `difflib.SequenceMatcher`.
- **Citation hygiene**: Distinguishes `supported`, `partially_supported`, `unsupported`, `contradicted`, `missing_citation`, and `invalid_citation`.

## Install

```bash
pip install -e packages/citation-verifier
```

## CLI Usage

Run the built-in demonstration:

```bash
citation-verifier --demo
```

Verify a JSON payload containing `answer` and `spans`:

```bash
citation-verifier --input payload.json --min-coverage 0.65
```

Run the deterministic scale benchmark (verification, contradiction detection, and HTML diff rendering):

```bash
citation-verifier --bench
```

## Example Output

```json
{
  "total_claims": 3,
  "supported_count": 1,
  "partially_supported_count": 0,
  "unsupported_count": 0,
  "contradicted_count": 1,
  "missing_citation_count": 1,
  "invalid_citation_count": 0,
  "grounded_ratio": 0.3333,
  "passed": false
}
```
