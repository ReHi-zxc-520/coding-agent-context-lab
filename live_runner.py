"""Run a single-file repair trial with a fresh Codex model call for every step."""
import argparse
import difflib
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

from policies import select_history


SYSTEM = (
    "You are fixing a single Python file in a simulated workspace. Return exactly one JSON "
    "object per turn. Available actions: {\"action\":\"read\"} returns the current source; "
    "{\"action\":\"replace\",\"old\":\"exact text\",\"new\":\"replacement\"} edits one unique "
    "nonempty substring; {\"action\":\"submit\"} finishes. Use only these actions. "
    "Your read and edit actions are carried out by the experiment, not by CLI tools. "
    "An independent grader runs after submission. No explanations or markdown."
)


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def codex_action(prompt, model):
    # No test files, repo metadata, or previous Codex session are in the model cwd.
    with tempfile.TemporaryDirectory(prefix="context-trial-") as empty:
        args = ["codex", "-a", "never", "exec", "--ephemeral", "--ignore-user-config",
                "--skip-git-repo-check", "--sandbox", "read-only", "--disable", "shell_tool",
                "--disable", "unified_exec", "--disable", "plugins", "--disable", "multi_agent",
                "-c", "web_search=disabled", "-c", "model_reasoning_effort=low",
                "--model", model, "-C", empty, "--json", "-"]
        proc = subprocess.run(args, input=prompt, text=True, capture_output=True,
                              timeout=100, cwd=empty)
    if proc.returncode:
        raise RuntimeError(f"Codex CLI exited with status {proc.returncode}")
    response = None
    usage = None
    for line in proc.stdout.splitlines():
        event = json.loads(line)
        if event["type"] == "item.completed":
            item = event["item"]
            if item["type"] == "agent_message":
                response = item["text"]
            elif item["type"] != "reasoning":
                raise RuntimeError("Unexpected native CLI tool use; trial invalid")
        if event["type"] == "turn.completed":
            usage = event.get("usage")
    if not response or usage is None:
        raise RuntimeError("Incomplete model turn")
    return response, usage


def apply_action(source, action):
    if not isinstance(action, dict):
        return source, "Error: action must be an object.", False
    kind = action.get("action")
    if kind == "read":
        return source, source, False
    if kind == "submit":
        return source, "Submitted.", True
    if kind != "replace":
        return source, "Error: expected read, replace, or submit.", False
    old, new = action.get("old"), action.get("new")
    if not isinstance(old, str) or not old or not isinstance(new, str) or source.count(old) != 1:
        return source, "Error: old text must match exactly one nonempty span.", False
    return source.replace(old, new, 1), "Applied.", False


def trial(source, issue, policy, keep, model, max_steps, ask=codex_action):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": issue}]
    initial = source
    steps = []
    status = "step_limit"
    start = time.monotonic()
    for step in range(1, max_steps + 1):
        visible = select_history(messages, policy, keep=keep)
        prompt = encode(visible)
        try:
            reply, usage = ask(prompt, model)
        except (RuntimeError, OSError, subprocess.TimeoutExpired, ValueError) as exc:
            status = "provider_error"
            steps.append({"step": step, "error_type": type(exc).__name__})
            break
        try:
            action = json.loads(reply)
        except ValueError:
            action = {}
        source, observation, done = apply_action(source, action)
        # Normalize logged commands to the experiment protocol, excluding free-form replies.
        record = {k: action[k] for k in ("action", "old", "new") if k in action} if isinstance(action, dict) else {}
        steps.append({"step": step, "visible_messages": len(visible), "prompt_bytes": len(prompt.encode()),
                      "prompt_sha256": digest(prompt), "action": record, "usage": usage,
                      "observation_sha256": digest(observation), "error": observation.startswith("Error:")})
        if done:
            status = "submitted"
            break
        tool_message = {"role": "tool", "content": observation}
        if observation.startswith("Error:"):
            tool_message["error"] = True
        messages.extend([{"role": "assistant", "content": encode(record)}, tool_message])
    return {"policy": policy, "keep": keep, "model": model, "step_limit": max_steps,
            "status": status, "reasoning_effort": "low", "source_sha256": digest(initial),
            "task_sha256": digest(issue), "steps": steps, "duration_seconds": round(time.monotonic()-start, 2),
            "final_source": source}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--target", default="task.py")
    parser.add_argument("--task-file", required=True, type=Path)
    parser.add_argument("--policy", choices=["full", "window", "dedup", "compact"], required=True)
    parser.add_argument("--keep", type=int, default=1)
    parser.add_argument("--model", required=True)
    parser.add_argument("--max-steps", type=int, default=6)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--write-patch", type=Path)
    args = parser.parse_args()
    if args.max_steps < 1 or args.keep < 1:
        parser.error("step limit and keep must be positive")
    if Path(args.target).name != args.target:
        parser.error("target must be a file name")
    source = (args.workspace / args.target).read_text(encoding="utf-8")
    issue = args.task_file.read_text(encoding="utf-8").strip()
    result = trial(source, issue, args.policy, args.keep, args.model, args.max_steps)
    result["codex_cli"] = subprocess.check_output(["codex", "--version"], text=True).strip()
    patch = difflib.unified_diff(source.splitlines(True), result["final_source"].splitlines(True),
                                 fromfile="a/" + args.target, tofile="b/" + args.target)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.write_patch:
        args.write_patch.write_text("".join(patch), encoding="utf-8")
    print(f"{args.policy}: {result['status']} ({len(result['steps'])} steps)")
    return 1 if result["status"] == "provider_error" else 0


if __name__ == "__main__":
    raise SystemExit(main())
