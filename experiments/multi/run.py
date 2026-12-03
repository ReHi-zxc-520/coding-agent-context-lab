"""Replay pinned SWE-bench traces; write JSON to stdout only after all inputs verify."""
import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from replay import replay  # noqa: E402


def load_trace(cache, manifest, sample):
    instance = sample["instance_id"]
    filename = instance + ".traj.json"
    path = cache / filename
    remote = (f"https://huggingface.co/datasets/{manifest['repository']}/resolve/"
              f"{manifest['revision']}/swebench_verified_raw/{manifest['model']}/{instance}/{filename}")
    if path.exists():
        data = path.read_bytes()
    else:
        data = subprocess.run(
            ["curl", "--fail", "--silent", "--show-error", "--location", "--max-time", "90",
             "--retry", "2", "--proto", "=https", "--proto-redir", "=https", remote],
            check=True, stdout=subprocess.PIPE,
        ).stdout
    if hashlib.sha256(data).hexdigest() != sample["sha256"]:
        raise ValueError(f"SHA-256 mismatch for {instance} in {cache}")
    trace = json.loads(data)
    if trace["instance_id"] != instance or type(trace["info"]["resolved"]) is not bool:
        raise ValueError(f"Unexpected trace identity or missing resolution label for {instance}")
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as temp:
            temp.write(data)
        Path(temp.name).replace(path)
    return trace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True, help="cache for checksum-verified inputs")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((HERE / "manifest.json").read_text())
    metrics = ["full_bytes", "window_bytes", "dedup_bytes", "compact_bytes"]
    inputs = []
    for sample in manifest["samples"]:
        trace = load_trace(args.cache, manifest, sample)
        rows = replay(trace["messages"], 3, include_compact=True)
        totals = {m: sum(row[m] for row in rows) for m in metrics}
        retained = sum(row["compact_bytes"] > row["window_bytes"] for row in rows)
        per_task = {m: round(100 * (1 - totals[m] / totals["full_bytes"]), 3) for m in metrics[1:]}
        inputs.append({"instance_id": trace["instance_id"],
                       "original_resolved": trace["info"]["resolved"],
                       "replies": len(rows), "requests_with_extra_failed_round": retained,
                       **totals, "percent_saved": per_task})
    totals = {m: sum(run[m] for run in inputs) for m in metrics}
    savings = {}
    for m in metrics[1:]:
        per_task = [100 * (1 - run[m] / run["full_bytes"]) for run in inputs]
        savings[m] = {"pooled_percent": round(100 * (1 - totals[m] / totals["full_bytes"]), 3),
                      "median_task_percent": round(statistics.median(per_task), 3),
                      "tasks_with_strict_savings": sum(value > 0 for value in per_task)}
    print(json.dumps({"window_rounds": 3, "tasks": len(inputs),
                      "replies": sum(run["replies"] for run in inputs),
                      "source_resolved": sum(run["original_resolved"] for run in inputs),
                      "requests_with_extra_failed_round": sum(r["requests_with_extra_failed_round"] for r in inputs),
                      "totals": totals, "savings": savings, "runs": inputs}, indent=2))


if __name__ == "__main__":
    main()
