"""Two synthetic recall checks for a one-round history window."""
import argparse
import hashlib
import json
from pathlib import Path

from live_runner import codex_action, digest, encode
from policies import select_history


def build_case(case):
    if case not in {"old_failure", "old_success"}:
        raise ValueError(f"Unknown case: {case}")
    # Public deterministic identifiers. The prompt never includes this generator or seed.
    token = hashlib.sha256(("context-lab-recall-v1/" + case).encode()).hexdigest()[:20]
    original = {"role": "tool", "content": f"OK. audit_id={token}"}
    if case == "old_failure":
        original = {"role": "tool", "content": f"Rejected. audit_id={token}", "error": True}
    messages = [
        {"role": "system", "content": "You inspect recorded tool messages. For your final response "
         'return exactly {"id":"<audit id>"}, or {"id":"unknown"} when you cannot see that ID. '
         "Never use external tools; never invent an identifier."},
        {"role": "user", "content": "Report the exact audit_id from the earlier operation on target A. "
         "The final operation was on target B."},
        {"role": "assistant", "content": "inspect target A"}, original,
        {"role": "assistant", "content": "inspect target B"},
        {"role": "tool", "content": "OK. target B has 8 entries."},
    ]
    return messages, token


def probe(case, policy, model, ask=codex_action):
    messages, expected = build_case(case)
    visible = select_history(messages, policy, keep=1)
    prompt = encode(visible)
    response, usage = ask(prompt, model)
    try:
        parsed = json.loads(response)
        actual = parsed.get("id") if isinstance(parsed, dict) else None
    except ValueError:
        actual = None
    # Publish only a response ID or a short status; never persist reasoning or CLI logs.
    actual = actual if isinstance(actual, str) and len(actual) <= 64 else None
    return {"case": case, "policy": policy, "keep": 1, "model": model, "expected_id": expected,
            "returned_id": actual, "matches": expected == actual, "id_visible": expected in prompt,
            "submitted_history": visible, "prompt_sha256": digest(prompt), "usage": usage}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--case", required=True, choices=["old_failure", "old_success"])
    parser.add_argument("--policy", required=True, choices=["window", "compact"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = probe(args.case, args.policy, args.model)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{args.case} {args.policy}: visible={result['id_visible']} match={result['matches']}")


if __name__ == "__main__":
    main()
