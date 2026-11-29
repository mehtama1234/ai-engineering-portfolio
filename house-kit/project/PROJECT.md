# Project inputs: Sense to Silicon site

Approved by the owner before design began (2026-11-28).

## Evidence labels

Every figure carries exactly one label, shown in an `hk-pill`.

| Label | Means |
|---|---|
| Measured | Produced by a CI run or a package `--bench` receipt that is checked into this repo and reruns deterministically. |
| Local reference | Measured against the loopback HTTP reference server (`local_http_reference_server`), not an external model. |
| Public-capture sample | Counts from the public ATS panel captures. A sample of public boards, not a census of the labour market. |
| Worked example | Arithmetic worked by hand from stated inputs, for teaching. |
| Illustrative | A drawing or diagram that shows a mechanism. It is not data. |

Unknown or unrun values use `hk-pill--notrun` ("Not run"), never 0 or a blank.

## Budget, reviewer, banned terms

- Page-length budget: 12 phone screens at 390 x 844.
- Claims and privacy review before launch: the repo owner.
- Banned terms: `house-kit/project/banned-terms.txt` (the six clichés).

## Fast checks while building

```
python house-kit/guards/run_all.py site --terms house-kit/project/banned-terms.txt
```
