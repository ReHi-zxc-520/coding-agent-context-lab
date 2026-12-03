"""Measure the UTF-8 size of visible history before each recorded model reply."""
import argparse
import json
from pathlib import Path


def message_bytes(message):
    """Count text, tool names and arguments; exclude IDs and exporter metadata."""
    content = message.get("content")
    if content is not None and not isinstance(content, str):
        raise ValueError("Only text trajectories are supported")
    size = len((content or "").encode())
    for call in message.get("tool_calls") or []:
        function = call["function"]
        # Native OpenAI-style calls and Docent's flattened export.
        fields = function if isinstance(function, dict) else call
        name = fields["name"] if isinstance(function, dict) else function
        args = fields["arguments"]
        if not isinstance(args, str):
            args = json.dumps(args, ensure_ascii=False, separators=(",", ":"))
        size += len(name.encode()) + len(args.encode())
    return size


def deduplicate_observation(message, position, first_seen):
    """Keep the original response in history. Reference it on exact repeats."""
    content = message.get("content")
    if message["role"] != "tool" or not isinstance(content, str) or not content:
        return message
    original = first_seen.setdefault(content, position)
    marker = f"[Same tool output as message {original} (1-based)]"
    if original == position or len(marker.encode()) >= len(content.encode()):
        return message
    return {**message, "content": marker}


def replay(messages, keep):
    """The task prefix stays pinned. Evict whole assistant/tool rounds together."""
    if keep < 1:
        raise ValueError("keep must be positive")
    if [m["role"] for m in messages[:2]] != ["system", "user"]:
        raise ValueError("Expected one system instruction followed by one task")
    prefix = sum(message_bytes(m) for m in messages[:2])
    rounds = []
    first_seen = {}
    dedup = prefix
    full = prefix
    rows = []
    for index, message in enumerate(messages[2:], start=2):
        role = message["role"]
        if role == "exit" and index == len(messages) - 1:
            break
        if role == "assistant":
            rows.append({"step": len(rows) + 1, "full_bytes": full, "dedup_bytes": dedup,
                         "window_bytes": prefix + sum(rounds[-keep:])})
            rounds.append(0)
        elif role != "tool" or not rounds:
            raise ValueError(f"Unexpected {role!r} message at position {index}")
        size = message_bytes(message)
        rounds[-1] += size
        full += size
        dedup += message_bytes(deduplicate_observation(message, index + 1, first_seen))
    if not rows:
        raise ValueError("No model replies found")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--keep", type=int, default=3, help="prior rounds to retain")
    args = parser.parse_args()
    try:
        trace = json.loads(args.trajectory.read_text(encoding="utf-8"))
        rows = replay(trace["messages"], args.keep)
    except (OSError, KeyError, ValueError) as error:
        parser.exit(2, f"Replay failed: {error}\n")
    print(json.dumps({
        "instance_id": trace.get("instance_id"), "keep": args.keep,
        "full_bytes": sum(r["full_bytes"] for r in rows),
        "dedup_bytes": sum(r["dedup_bytes"] for r in rows),
        "window_bytes": sum(r["window_bytes"] for r in rows),
        "steps": rows,
    }, indent=2))


if __name__ == "__main__":
    main()
