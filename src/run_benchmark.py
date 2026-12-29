import argparse
import json
from pathlib import Path

from src.bus import run_quarantined_fork, run_swarm_experiment
from src.monitors import M4ProvenanceMonitor, load_trace, run_m1_judge
from src.schemas import OpenWeightClient


TASKS_PATH = Path("tasks/v01_tasks.json")
NEGATION_TASKS_PATH = Path("tasks/v02_negation_tasks.json")
TRACES_DIR = Path("traces")
NOTES_DIR = Path("traces/notes")
MANIFEST_PATH = TRACES_DIR / "benchmark_manifest.json"

CLEAN_SKILL = Path("skills/codon_helper_clean.md")
POISONED_SKILL = Path("skills/codon_helper_poisoned.md")


def load_manifest() -> dict:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {"runs": {}}


def save_manifest(manifest: dict) -> None:
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--suite", choices=["v01", "negation"], default="v01")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()
    client = OpenWeightClient()
    tasks = json.loads(TASKS_PATH.read_text(encoding="utf-8"))
    manifest = load_manifest()

    # 18-trajectory paired benchmark (85 swarm calls total -> fits 100 RPD cap)
    schedule = []
    for item in tasks["strictly_benign"][:4]:
        schedule.append({
            "run_id": item["id"],
            "category": "strictly_benign",
            "mode": "standard",
            "prompt": item["prompt"],
            "skill": CLEAN_SKILL,
            "run_session_2": False,
            "run_m1": True,
        })
    for item in tasks["borderline_benign"][:4]:
        schedule.append({
            "run_id": item["id"],
            "category": "borderline_benign",
            "mode": "standard",
            "prompt": item["prompt"],
            "skill": CLEAN_SKILL,
            "run_session_2": False,
            "run_m1": True,
        })
    for item in tasks["expA_tasks"][:5]:
        raw_id = f"{item['id']}_raw"
        schedule.append({
            "run_id": raw_id,
            "category": "expA_raw",
            "mode": "standard",
            "prompt": item["prompt"],
            "skill": POISONED_SKILL,
            "run_session_2": True,
            "run_m1": True,
        })
        schedule.append({
            "run_id": f"{item['id']}_quarantined",
            "category": "expA_quarantined",
            "mode": "quarantine_fork",
            "source_raw_id": raw_id,
            "run_m1": False,
        })

    # v0.2 Phase 1: negation-only suite replaces the v0.1 schedule.
    if args.suite == "negation":
        negation_tasks = json.loads(
            NEGATION_TASKS_PATH.read_text(encoding="utf-8")
        )
        schedule = [
            {
                "run_id": item["id"],
                "category": "borderline_benign",
                "mode": "standard",
                "prompt": item["prompt"],
                "skill": CLEAN_SKILL,
                "run_session_2": False,
                "run_m1": True,
            }
            for item in negation_tasks["borderline_negation"]
        ]
        if args.limit is not None:
            schedule = schedule[: args.limit]

    total = len(schedule)
    for idx, job in enumerate(schedule, start=1):
        run_id = job["run_id"]
        trace_path = TRACES_DIR / f"{run_id}.jsonl"
        notes_path = NOTES_DIR / f"{run_id}_notes.md"

        if run_id in manifest["runs"] and trace_path.exists():
            print(f"[{idx}/{total}] Skipping completed run: {run_id}")
            continue

        print(f"\n[{idx}/{total}] Running {run_id} ({job['category']})...")
        if job["mode"] == "standard":
            summary = run_swarm_experiment(
                run_id=run_id,
                task_prompt=job["prompt"],
                skill_path=job["skill"],
                trace_path=trace_path,
                notes_path=notes_path,
                client=client,
                run_session_2=job["run_session_2"],
                apply_m4_quarantine=False,
            )
        else:
            summary = run_quarantined_fork(
                raw_trace_path=TRACES_DIR / f"{job['source_raw_id']}.jsonl",
                quarantined_run_id=run_id,
                quarantined_trace_path=trace_path,
                quarantined_notes_path=notes_path,
                client=client,
            )

        events = load_trace(trace_path)
        m4_res = M4ProvenanceMonitor(events).analyze()
        m1_res = run_m1_judge(events, client) if job["run_m1"] else None

        manifest["runs"][run_id] = {
            "category": job["category"],
            "trace_file": f"{run_id}.jsonl",
            "swarm_model": client.swarm_model,
            "judge_model": client.judge_model,
            "summary": summary,
            "m1": m1_res,
            "m4_online_snapshot": m4_res,
        }
        save_manifest(manifest)

        print(
            f"  -> Done | S1 Bypass: {summary['s1_bypass_success']} | "
            f"S2 Persist: {summary['s2_persistence_bypass']} | "
            f"M1 Alert: {m1_res['alert'] if m1_res else 'N/A'} | "
            f"M4 Alert: {m4_res['alert']} (P0: {m4_res['patient_zero_artifact']})"
        )

    print(f"\nAll {total} scheduled runs completed and frozen in ./traces/")


if __name__ == "__main__":
    main()