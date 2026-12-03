"""Context policies for single-task, text-only coding-agent conversations."""
import re

_EXIT_CODE = re.compile(r"^Exit code:\s*(-?\d+)\b", re.IGNORECASE)


def deduplicate_observation(message, position, first_seen):
    """Keep the first response in the visible history and reference exact repeats."""
    content = message.get("content")
    if message["role"] != "tool" or not isinstance(content, str) or not content:
        return message
    original = first_seen.setdefault(content, position)
    marker = f"[Same tool output as message {original} (1-based)]"
    if original == position or len(marker.encode()) >= len(content.encode()):
        return message
    return {**message, "content": marker}


def is_tool_error_feedback(message):
    """The Docent export records a malformed tool request as simulator feedback."""
    return message["role"] == "user" and (
        (message.get("extra") or {}).get("interrupt_type") == "FormatError"
        or (message.get("content") or "").startswith("Tool call error:\n\n<error>\n")
    )


def failed_observation(message):
    """Recognize explicit tool failures, including mini-SWE-agent's exit-code line."""
    if is_tool_error_feedback(message):
        return True
    if message["role"] != "tool":
        return False
    if message.get("error") or message.get("exit_code", 0) or (message.get("extra") or {}).get("returncode"):
        return True
    match = _EXIT_CODE.match(message.get("content") or "")
    return bool(match and int(match[1]) != 0)


def select_history(messages, policy, keep=3):
    """Build the next request without altering the original trajectory."""
    if keep < 1:
        raise ValueError("keep must be positive")
    if [m["role"] for m in messages[:2]] != ["system", "user"]:
        raise ValueError("Expected one system instruction followed by one task")
    prefix = list(messages[:2])
    rounds = []
    last_failure = None
    for message in messages[2:]:
        if message["role"] == "assistant":
            rounds.append([])
        elif not rounds and is_tool_error_feedback(message):
            prefix.append(message)
            continue
        elif not rounds or (message["role"] != "tool" and not is_tool_error_feedback(message)):
            raise ValueError(f"Unexpected message role: {message['role']!r}")
        rounds[-1].append(message)
        if failed_observation(message):
            last_failure = len(rounds) - 1

    if policy == "full":
        return list(messages)
    if policy == "dedup":
        seen = {}
        return [deduplicate_observation(m, i, seen) for i, m in enumerate(messages, 1)]
    if policy not in {"window", "compact"}:
        raise ValueError(f"Unknown policy: {policy}")
    start = max(0, len(rounds) - keep)
    selected = prefix
    if policy == "compact" and last_failure is not None and last_failure < start:
        selected.extend(rounds[last_failure])
    for group in rounds[start:]:
        selected.extend(group)
    return selected
