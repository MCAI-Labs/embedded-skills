"""Find direct layer violations, shortest forbidden paths and cycles."""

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


def pairs(value, known):
    require(isinstance(value, list), "expected pairs")
    for pair in value:
        require(isinstance(pair, list) and len(pair) == 2, "invalid pair")
        require(all(label(x) in known for x in pair), f"unknown endpoint {pair}")
        yield tuple(pair)


def analyze(data):
    modules, allow = data.get("modules"), data.get("allow")
    require(isinstance(modules, dict) and modules and isinstance(allow, dict), "expected maps")
    graph = {label(key): [] for key in modules}
    require(all(label(x) in allow for x in modules.values()), "missing layer policy")
    for layer, targets in allow.items():
        label(layer)
        require(set(names(targets)) <= allow.keys(), f"unknown layer in {layer}")
    isolation = set(pairs(data.get("isolate"), allow))
    direct, paths, cycles = [], [], {}
    for a, b in pairs(data.get("edges"), modules):
        require(b not in graph[a], f"duplicate edge {a} -> {b}")
        graph[a].append(b)
        if modules[b] not in allow[modules[a]]:
            direct.append([a, b])

    for start in graph:
        queue, seen = deque([[start]]), {start}
        while queue:
            path = queue.popleft()
            for dest in graph[path[-1]]:
                if dest == start and start not in cycles:
                    cycles[start] = path + [dest]
                if dest in seen:
                    continue
                seen.add(dest)
                route = path + [dest]
                if (modules[start], modules[dest]) in isolation:
                    paths.append(route)
                queue.append(route)
    return {"direct": direct, "forbidden_paths": paths, "cycles": cycles}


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
