"""Check a trusted candidate source or the final_source from a runner result."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["windowed", "singleton"])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--result", type=Path)
    source.add_argument("--source", type=Path)
    args = parser.parse_args()
    if args.result is not None:
        result = json.loads(args.result.read_text(encoding="utf-8"))
        content = result["final_source"]
    else:
        content = args.source.read_text(encoding="utf-8")
    with TemporaryDirectory(prefix="context-lab-grade-") as tmp:
        path = Path(tmp) / "candidate.py"
        path.write_text(content, encoding="utf-8")
        command = [sys.executable, "-I", "-B", "-S", str(Path(__file__).with_name("checks.py").resolve()), args.task, str(path)]
        try:
            return subprocess.run(command, cwd=tmp, env={}, timeout=10).returncode
        except subprocess.TimeoutExpired:
            print("Candidate exceeded the 10-second limit", file=sys.stderr)
            return 124


if __name__ == "__main__":
    sys.exit(main())
