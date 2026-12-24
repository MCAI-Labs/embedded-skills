"""Audit exclusive buffer ownership until a drained request is completed."""

import argparse
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def label(value):
    require(isinstance(value, str) and value.strip(), "expected nonempty text")
    return value


def rows(value):
    require(isinstance(value, list) and all(isinstance(x, dict) for x in value),
            "expected a list of records")
    return value


def analyze(data):
    events = rows(data.get("events"))
    require(events, "empty trace")
    active, owners, closed, issues = {}, {}, set(), []
    for index, item in enumerate(events, 1):
        token = label(item.get("token"))
        event = item.get("event")
        require(event in ("submit", "cancel", "timeout", "drained", "complete"),
                f"unknown event at {index}")
        issue = None
        if event == "submit":
            buffer = label(item.get("buffer"))
            if token in active or token in closed:
                issue = "reused_token"
            elif buffer in owners:
                issue = "buffer_busy"
            else:
                owners[buffer] = token
                active[token] = {"buffer": buffer, "drained": False,
                                 "timeout": False, "cancel": False}
        elif token not in active:
            issue = "late_event" if token in closed else "unknown_request"
        elif "buffer" in item and item["buffer"] != active[token]["buffer"]:
            issue = "buffer_mismatch"
        elif event == "complete":
            if active[token]["drained"]:
                del owners[active.pop(token)["buffer"]]
                closed.add(token)
            else:
                issue = "premature_complete"
        elif active[token][event]:
            issue = "duplicate_event"
        else:
            active[token][event] = True
        if issue:
            issues.append({"index": index, "token": token, "reason": issue})
    return {"issues": issues, "active": active, "completed": sorted(closed)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    try:
        require(args.input.is_file() and not args.input.is_symlink(), "expected a regular input file")
        data = json.loads(args.input.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        require(isinstance(data, dict), "expected a JSON object")
        report = analyze(data)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
