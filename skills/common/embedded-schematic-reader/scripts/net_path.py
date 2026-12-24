"""Trace populated and conditional routes in a normalized passive netlist."""

import argparse
from collections import deque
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


def names(value):
    require(isinstance(value, list), "expected a list of names")
    require(len({label(x) for x in value}) == len(value), "duplicate name")
    return value


def rows(value):
    require(isinstance(value, list) and all(isinstance(x, dict) for x in value),
            "expected a list of records")
    return value


def trace(graph, start, conditional):
    paths = {start: ([start], [])}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        path, missing = paths[node]
        for dest, ref, state in graph[node]:
            if dest in paths or state == "dnp" or (state == "unknown" and not conditional):
                continue
            paths[dest] = (path + [ref, dest], missing + ([ref] if state == "unknown" else []))
            queue.append(dest)
    return paths


def analyze(data):
    graph = {net: [] for net in names(data.get("nets"))}
    start = label(data.get("start"))
    targets = names(data.get("targets"))
    require(start in graph and targets and set(targets) <= graph.keys(), "check endpoint names")
    refs = set()
    for item in rows(data.get("bridges")):
        ref = label(item.get("ref"))
        a, b = label(item.get("a")), label(item.get("b"))
        state = item.get("state")
        require(ref not in refs and a in graph and b in graph and a != b, f"invalid bridge {ref}")
        require(state in ("fitted", "dnp", "unknown"), f"invalid state for {ref}")
        refs.add(ref)
        graph[a].append((b, ref, state))
        graph[b].append((a, ref, state))

    certain = trace(graph, start, False)
    possible = trace(graph, start, True)
    result = {}
    for net in targets:
        path, missing = certain.get(net, possible.get(net, ([], [])))
        state = "conditional" if missing else "connected" if path else "unreached"
        result[net] = {"state": state, "path": path, "unknown": missing}
    return result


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
