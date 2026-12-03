"""Insert each reviewed candidate into its complete upstream base and run the upstream tests."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from urllib.request import urlopen

from calibrate import HERE, REVISIONS, extract


CLASSES = {"windowed": ["WindowedTests"], "singleton": ["OneTests", "OnlyTests"]}
RUN_SUITE = """
import json, os, sys, unittest
sys.path.insert(0, os.getcwd())
from tests import test_more
suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromTestCase(getattr(test_more, name)) for name in sys.argv[1:])
result = unittest.TestResult()
suite.run(result)
print(json.dumps({
    'tests': result.testsRun,
    'failed': [case.id() for case, _ in result.failures + result.errors],
    'skipped': [case.id() for case, _ in result.skipped],
}))
"""


def archive_for(revision, cache):
    archive = cache / (revision + ".tar.gz")
    if not archive.exists():
        url = f"https://codeload.github.com/more-itertools/more-itertools/tar.gz/{revision}"
        with urlopen(url, timeout=60) as response:
            content = response.read()
        archive.write_bytes(content)
    return archive


def empty_window_regression(cache):
    # The six methods at PR #645 also pass on the unpatched base. A later
    # upstream snapshot includes the regression case that distinguishes them.
    revision = REVISIONS["singleton"][1][0]
    with tarfile.open(archive_for(revision, cache)) as archive:
        source = archive.extractfile(f"more-itertools-{revision}/tests/test_more.py").read().decode()
    test_class = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "WindowedTests")
    method = next(n for n in test_class.body if isinstance(n, ast.FunctionDef) and n.name == "test_empty_seq")
    lines = source.splitlines(keepends=True)[method.lineno - 1:method.end_lineno]
    return revision, "\n\nclass LaterEmptyWindowTest(TestCase):\n" + "".join(lines)


def install_candidate(base, fixture, candidate):
    """Replace only known top-level function definitions; reject additional edits."""
    old_defs = {node.name: node for node in ast.parse(fixture).body if isinstance(node, ast.FunctionDef)}
    nodes = ast.parse(candidate).body
    new_defs = {node.name: node for node in nodes if isinstance(node, ast.FunctionDef)}
    other_candidate = [ast.dump(n) for n in nodes if not isinstance(n, ast.FunctionDef)]
    other_fixture = [ast.dump(n) for n in ast.parse(fixture).body if not isinstance(n, ast.FunctionDef)]
    if len(new_defs) != sum(isinstance(n, ast.FunctionDef) for n in nodes) or new_defs.keys() != old_defs.keys() or other_candidate != other_fixture:
        raise ValueError("Cannot map candidate changes unambiguously onto this upstream snapshot")
    for name, node in old_defs.items():
        old = ast.get_source_segment(fixture, node)
        if base.count(old) != 1:
            raise ValueError(f"Unrecognized base for {name}")
        base = base.replace(old, ast.get_source_segment(candidate, new_defs[name]), 1)
    return base


def compare(task, workspace, cache, runs):
    (base_ref, base_digest, base_archive), (fixed_ref, fixed_digest, fixed_archive) = [(rev, digest, archive_for(rev, cache)) for rev, digest in REVISIONS[task]]
    with tarfile.open(base_archive) as archive:
        # data filter validates path containment and special-file restrictions.
        archive.extractall(workspace, filter="data")
    repo = workspace / f"more-itertools-{base_ref}"
    module = repo / "more_itertools/more.py"
    base = module.read_text(encoding="utf-8")
    with tarfile.open(fixed_archive) as archive:
        fixed = archive.extractfile(f"more-itertools-{fixed_ref}/more_itertools/more.py").read()
        tests = archive.extractfile(f"more-itertools-{fixed_ref}/tests/test_more.py").read()
    if hashlib.sha256(base.encode()).hexdigest() != base_digest or hashlib.sha256(fixed).hexdigest() != fixed_digest:
        raise ValueError("Pinned source hash mismatch")
    classes = list(CLASSES[task])
    additions = {}
    if task == "windowed":
        revision, extra = empty_window_regression(cache)
        classes.append("LaterEmptyWindowTest")
        additions["tests.test_more.WindowedTests.test_empty_seq"] = revision
        tests += extra.encode()
    (repo / "tests/test_more.py").write_bytes(tests)
    fixture = (HERE / task / "task.py").read_text(encoding="utf-8")
    if extract(base, task) != fixture:
        raise ValueError("Fixture differs from the complete base")
    candidates = {"base": fixture, "upstream": extract(fixed.decode(), task)}
    for path in sorted((runs / task).glob("*.json")):
        run = json.loads(path.read_text(encoding="utf-8"))
        if run["source_sha256"] != hashlib.sha256(fixture.encode()).hexdigest():
            raise ValueError(f"{path.name} belongs to a different task")
        candidates[path.stem] = run["final_source"]
    results = {}
    for name, candidate in candidates.items():
        module.write_text(install_candidate(base, fixture, candidate), encoding="utf-8")
        process = subprocess.run([sys.executable, "-I", "-B", "-S", "-c", RUN_SUITE, *classes],
                                 cwd=repo, check=True, capture_output=True, text=True, timeout=20, env={})
        results[name] = json.loads(process.stdout)
        results[name]["source_sha256"] = hashlib.sha256(candidate.encode()).hexdigest()
    if not results["base"]["failed"] or results["upstream"]["failed"] or results["upstream"]["skipped"]:
        raise ValueError(f"Upstream control calibration failed for {task}")
    return {"base_revision": base_ref, "tests_revision": fixed_ref, "classes": CLASSES[task], "additional_methods": additions,
            "test_file_sha256": hashlib.sha256(tests).hexdigest(), "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-dir", type=Path, help="reuse git archives named <revision>.tar.gz")
    parser.add_argument("--runs", type=Path, default=HERE.parent / "experiments/live")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with TemporaryDirectory(prefix="context-upstream-") as temp:
        workspace = Path(temp)
        cache = args.archive_dir or workspace
        if not cache.is_dir():
            parser.error("--archive-dir must exist")
        results = {task: compare(task, workspace, cache, args.runs) for task in CLASSES}
    args.output.write_text(json.dumps({"python": platform.python_version(), "tasks": results},
                                      ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
