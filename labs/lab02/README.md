# LAB02 — Stale Revoked Policy Document Cited in Production RAG

- **Job Profile:** AI Data & Retrieval Engineer (Chapter 02)
- **Linked Packages:** `chunk-provenance`, `citation-verifier`, `hybrid-rag-eval`

## Production Incident

After a policy update, the retriever kept returning deleted v1 chunks because tombstones were ignored and citation verification was disabled.

## How to Grade

```bash
python3 labs/grade.py --lab lab02 --submission labs/lab02/broken.json
python3 labs/grade.py --lab lab02 --submission labs/lab02/solution.json
```
