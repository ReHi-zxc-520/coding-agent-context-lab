"""Summarize published repair trials; rerun independent checks on reviewed sources."""
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
columns = ("batch", "task", "policy", "status", "checks_pass", "submitted_and_pass",
           "steps", "edit_errors", "prompt_bytes", "input_tokens", "cached_input_tokens",
           "output_tokens", "seconds")
writer = csv.DictWriter(sys.stdout, fieldnames=columns, lineterminator="\n")
writer.writeheader()
for batch in ("live", "repeat"):
    for path in sorted((ROOT / "experiments" / batch).glob("*/*.json")):
        r = json.loads(path.read_text())
        task = path.parent.name
        result = subprocess.run([sys.executable, str(ROOT / "benchmark/grade.py"), task,
                                 "--result", str(path)], capture_output=True, text=True)
        if result.returncode and "FAILED (" not in result.stderr:
            sys.exit(result.stderr or "Independent grader failed to run")
        steps = r["steps"]
        writer.writerow(dict(batch=batch, task=task, policy=r["policy"], status=r["status"],
                             checks_pass=int(result.returncode == 0),
                             submitted_and_pass=int(result.returncode == 0 and r["status"] == "submitted"),
                             steps=len(steps), edit_errors=sum(s.get("error", False) for s in steps),
                             prompt_bytes=sum(s.get("prompt_bytes", 0) for s in steps),
                             **{key: sum(s.get("usage", {}).get(key, 0) for s in steps)
                                for key in ("input_tokens", "cached_input_tokens", "output_tokens")},
                             seconds=r["duration_seconds"]))
