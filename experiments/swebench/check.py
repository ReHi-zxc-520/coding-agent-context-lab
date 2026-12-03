"""Run the official selected tests on three fixed SymPy source variants."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

INSTANCE = "sympy__sympy-15599"
BASE = "5e17a90c19f7eecfa10c1ab872648ae7e2131323"
ROW_SHA = "ac39503bf8deed44980c537a6bffb3b0871a7977156f635c3a383d3cf4b7d4c8"
TAR_SHA = "9bc23dbf6f81b80fbdbe0f893b63acb4b73c92e70e85a659a125e92538302e8d"
TRACE_SHA = "d060bea90a5ecb1e33214cbf458e43d93810f2b455fa9e714e039af4f7ac1a28"


def verify(data, expected, label):
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Unexpected checksum for {label}")


def evaluate(source, groups, report):
    targets = [f"sympy/core/tests/test_arit.py::{name}" for names in groups.values() for name in names]
    env = {**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONHASHSEED": "0"}
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "--disable-warnings",
                           f"--junitxml={report}", *targets], cwd=source, env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    if proc.returncode not in (0, 1) or not report.exists():
        raise RuntimeError(proc.stdout[-2500:])
    nodes = ET.parse(report).findall(".//testcase")
    cases = {n.attrib["name"]: n for n in nodes}
    expected = [n for names in groups.values() for n in names]
    if sorted(cases) != sorted(expected) or len(nodes) != len(expected):
        raise RuntimeError("Pytest did not execute every requested test exactly once")
    if any(n.find("skipped") is not None or n.find("error") is not None for n in nodes):
        raise RuntimeError("Skipped tests or infrastructure errors in the JUnit report")
    result = {}
    for name, names in groups.items():
        failures = [n for n in names if cases[n].find("failure") is not None]
        result[name] = {"passed": len(names) - len(failures), "failed": failures}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", type=Path, help="directory containing row.json, base.tar.gz and sample.traj.json")
    parser.add_argument("--candidate-source", type=Path, help="evaluate only this replacement sympy/core/mod.py")
    args = parser.parse_args()
    inputs = args.inputs.resolve()
    row = json.loads((inputs / "row.json").read_text())["rows"][0]["row"]
    fields = "instance_id base_commit repo test_patch patch FAIL_TO_PASS PASS_TO_PASS".split()
    verify(json.dumps({k: row[k] for k in fields}, sort_keys=True).encode(), ROW_SHA, "evaluation fields")
    tarball = inputs / "base.tar.gz"
    verify(tarball.read_bytes(), TAR_SHA, "base source")
    if args.candidate_source:
        source_bytes = args.candidate_source.read_bytes()
        variants = (("candidate", ""),)
    else:
        data = (inputs / "sample.traj.json").read_bytes()
        verify(data, TRACE_SHA, "historical trajectory")
        output = json.loads(data)["messages"][-2]["content"]
        diff = output[output.index("diff --git "):]
        variants = (("unmodified", ""), ("archived_candidate", diff), ("reference", row["patch"]))
    groups = {k: json.loads(row[k]) for k in ("FAIL_TO_PASS", "PASS_TO_PASS")}
    results = {}
    for label, patch in variants:
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "source"
            source.mkdir()
            subprocess.run(["tar", "-xzf", str(tarball), "--strip-components=1", "-C", str(source)], check=True)
            for change in (row["test_patch"], patch):
                if change:
                    # The Docent export strips the final newline from tool stdout.
                    subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=source,
                                   input=change.rstrip("\n") + "\n", text=True, check=True)
            if args.candidate_source:
                (source / "sympy/core/mod.py").write_bytes(source_bytes)
            results[label] = evaluate(source, groups, Path(tmp) / "report.xml")
    report = {"instance": INSTANCE, "base_commit": BASE, "variants": results}
    if args.candidate_source:
        report["candidate_source_sha256"] = hashlib.sha256(source_bytes).hexdigest()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
