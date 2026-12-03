"""Rebuild the extracted fixtures from pinned upstream sources, then grade both revisions."""
import argparse
import ast
import hashlib
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen


HERE = Path(__file__).resolve().parent
REVISIONS = {
    "windowed": [
        ("8a27da60d70fbfc348b124ce89733d8a7104977a", "76d3e2de96a0c61ac1a906477bbadee5f1b7be9a995f6d96eb748272595fba63"),
        ("9a1168a13e38e35396d1f4722f4a204f585cdda1", "536cac66bc7c0eb00d5d535b4e43c6143e24e69151ab85dc68b6d238847de36e"),
    ],
    "singleton": [
        ("9ed3dbb0ae527230cd156d91d0af305478558fba", "660aa64c4c42429b8b6f6f042f6abfdbfdbbadd47195535d8c9b384f6d40f301"),
        ("def2dabea858b6ecb84ee0c52e6e07929f2c409c", "9bdf4426958c92d1cd42c037df306641b3e5185d6edc4a6c3dc5e1feca2a331c"),
    ],
}


def extract(source, task):
    names = {"windowed"} if task == "windowed" else {"one", "only"}
    functions = [ast.get_source_segment(source, node) for node in ast.parse(source).body
                 if isinstance(node, ast.FunctionDef) and node.name in names]
    prefix = "from collections import deque\nfrom itertools import chain, repeat\n\n\n" if task == "windowed" else ""
    if len(functions) != len(names):
        raise ValueError(f"Missing expected functions for {task}")
    return prefix + "\n\n\n".join(functions) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, help="read <commit>.py from disk instead of downloading")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="context-lab-calibrate-") as temp:
        for task, revisions in REVISIONS.items():
            for stage, (revision, digest) in zip(("base", "fixed"), revisions):
                if args.source_dir:
                    raw = (args.source_dir / f"{revision}.py").read_bytes()
                else:
                    url = f"https://raw.githubusercontent.com/more-itertools/more-itertools/{revision}/more_itertools/more.py"
                    with urlopen(url, timeout=30) as response:
                        raw = response.read()
                if hashlib.sha256(raw).hexdigest() != digest:
                    raise ValueError(f"SHA-256 mismatch for {revision}")
                extracted = extract(raw.decode(), task)
                if stage == "base" and extracted != (HERE / task / "task.py").read_text():
                    raise ValueError(f"Bundled {task} fixture differs from upstream")
                source = Path(temp) / "candidate.py"
                source.write_text(extracted)
                check = subprocess.run([sys.executable, str(HERE / "grade.py"), task, "--source", str(source)],
                                       capture_output=True, text=True)
                lines = check.stderr.splitlines()
                outcome = lines[-1] if lines else "missing test report"
                print(f"{task:10} {stage:6} {revision[:8]} {outcome}")
                expected = (check.returncode == 1 and outcome.startswith("FAILED (")) if stage == "base" else (check.returncode == 0 and outcome == "OK")
                if not expected:
                    sys.exit(check.stderr or "Unexpected grader result")


if __name__ == "__main__":
    main()
