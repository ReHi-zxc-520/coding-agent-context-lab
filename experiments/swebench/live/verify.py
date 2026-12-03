"""Rebuild saved requests and grade reviewed SymPy patches with the task's test list."""
import argparse
import hashlib
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from live_runner import encode, trial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, help="output directory of ../fetch.sh")
    args = parser.parse_args()
    with tarfile.open(args.inputs / "base.tar.gz") as files:
        original = files.extractfile(
            "sympy-5e17a90c19f7eecfa10c1ab872648ae7e2131323/sympy/core/mod.py"
        ).read().decode()
    issue = (HERE / "prompt.txt").read_text().strip()
    grades = {}
    for policy in ("full", "window", "dedup", "compact"):
        record = json.loads((HERE / f"{policy}.json").read_text())
        steps = iter(record["steps"])

        def recorded_action(prompt, model):
            step = next(steps)
            if hashlib.sha256(prompt.encode()).hexdigest() != step["prompt_sha256"]:
                raise ValueError(f"{policy}: prompt changed at step {step['step']}")
            return encode(step["action"]), step["usage"]

        built = trial(original, issue, policy, record["keep"], record["model"], record["step_limit"], recorded_action)
        for key in ("source_sha256", "task_sha256", "status", "steps", "final_source"):
            if record[key] != built[key]:
                raise ValueError(f"{policy}: mismatch in {key}")
        with TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "mod.py"
            candidate.write_text(built["final_source"])
            data = subprocess.check_output([sys.executable, str(HERE.parent / "check.py"),
                                            str(args.inputs), "--candidate-source", str(candidate)])
            grades[policy] = json.loads(data)
    print(json.dumps(grades, indent=2))


if __name__ == "__main__":
    main()
