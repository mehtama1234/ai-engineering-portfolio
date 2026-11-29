# LAB10 — Real-Time Voice Agent Breaks 800ms Turn-Taking Budget

- **Job Profile:** Domain AI Specialist & Career Portfolio Builder (Chapter 10)
- **Linked Packages:** `voice-turn-latency`, `ats-skill-mapper`, `portfolio-proof-cli`

## Production Incident

Stacked VAD (180ms) + ASR (420ms) + LLM TTFT (550ms) + TTS (350ms) = 1,500ms turn latency with no barge-in interruption handler.

## How to Grade

```bash
python3 labs/grade.py --lab lab10 --submission labs/lab10/broken.json
python3 labs/grade.py --lab lab10 --submission labs/lab10/solution.json
```
