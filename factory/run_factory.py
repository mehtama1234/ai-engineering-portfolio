"""Antigravity run_workflow entrypoint for the 56-project llm-training-inference factory.

Implements all 6 guardrails:
  1. Bounded concurrency (BATCH_SIZE = 8)
  2. Worktree isolation per worker (workspace="share", 1 branch per project)
  3. Durable checkpointing to factory/state.json after every wave
  4. Per-project try/except failure isolation (1 failure never cancels siblings)
  5. Strict JSON worker output (factory/worker_schema.json)
  6. Lighter model tier ("flash") for leaf workers + retry cap (max_attempts = 2)

Run inside Antigravity run_workflow from the repository root workspace.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

MANIFEST_FILE = Path("factory/manifest.json")
STATE_FILE = Path("factory/state.json")
SCHEMA_FILE = Path("factory/worker_schema.json")

manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8"))
state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
WORKER_SCHEMA = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))

BATCH_SIZE = manifest.get("batch_size", 8)
MAX_ATTEMPTS = manifest.get("max_attempts", 2)


async def run_one(proj: dict) -> dict:
    rec = state["by_id"][proj["id"]]
    rec["attempts"] = rec.get("attempts", 0) + 1
    rec["status"] = "running"
    prompt = (
        f"Project ID: {proj['id']} (Track: {proj['track']}, Wave: {proj['wave']})\n"
        f"Owned Path (ONLY write here): {proj['owned_path']}\n"
        f"Branch: {proj['branch']}\n"
        f"Task: {proj['task']}\n"
        f"Acceptance Check: {proj['acceptance_cmd']}\n"
        "Instructions:\n"
        f"1. Create and switch to branch `{proj['branch']}`.\n"
        f"2. Implement ONLY inside `{proj['owned_path']}`. Do not touch `site/` or shared registries.\n"
        f"3. Run `{proj['acceptance_cmd']}` and verify it exits 0.\n"
        "4. Commit your changes and return the strict JSON result."
    )
    try:
        res = await agent(
            prompt,
            schema=WORKER_SCHEMA,
            role=f"Worker: {proj['id']}",
            workspace="share",
            model="flash",
        )
        return res
    except Exception as exc:
        return {
            "project": proj["id"],
            "track": proj["track"],
            "status": "failed",
            "branch": proj["branch"],
            "artifact_path": proj["owned_path"],
            "tests_passed": False,
            "summary": "",
            "error": str(exc)[:380],
        }


for wave_num in sorted({p["wave"] for p in manifest["projects"]}):
    wave_projects = [
        p
        for p in manifest["projects"]
        if p["wave"] == wave_num
        and state["by_id"][p["id"]]["status"] in ("pending", "failed")
        and state["by_id"][p["id"]].get("attempts", 0) < MAX_ATTEMPTS
    ]
    if not wave_projects:
        log(f"Wave {wave_num}: no pending/retryable projects.")
        continue

    for idx in range(0, len(wave_projects), BATCH_SIZE):
        batch = wave_projects[idx : idx + BATCH_SIZE]
        phase(f"Wave {wave_num} · Batch {idx // BATCH_SIZE + 1} ({len(batch)} projects)")
        results = await parallel(batch, run_one)

        for r in results:
            pid = r["project"]
            entry = state["by_id"][pid]
            entry.update(r)
            log(f"[{r['status']}] {pid}: {r.get('summary') or r.get('error', '')}")

        state["updated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")

phase("Orchestrator 2 · Verify & Integrate")
log("Run `python3 factory/integrate.py --verify-only` (or `--merge`) to validate and rebuild site/.")
