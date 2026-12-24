"""Resolve hard dependencies, selected providers and separate startup constraints."""

import argparse
from collections import deque
from graphlib import CycleError, TopologicalSorter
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


def analyze(data):
    modules = data.get("modules")
    require(isinstance(modules, dict) and modules, "expected modules")
    roots = names(data.get("roots"))
    disabled = names(data.get("disabled"))
    require(roots and set(roots + disabled) <= modules.keys(), "check roots and disabled names")
    for name, spec in modules.items():
        label(name)
        require(isinstance(spec, dict), f"invalid module {name}")
        fields = {"requires", "needs", "provides", "after", "excludes"}
        require(spec.keys() <= fields, f"unknown constraint in {name}")
        for field, values in spec.items():
            names(values)
            if field in ("requires", "after", "excludes"):
                require(set(values) <= modules.keys(), f"unknown dependency in {name}")

    paths = {root: [root] for root in roots}
    queue = deque(roots)
    while queue:
        node = queue.popleft()
        for target in modules[node].get("requires", []):
            if target not in paths:
                paths[target] = paths[node] + [target]
                queue.append(target)

    issues, providers, needs, startup = [], {}, set(), {}
    for name in sorted(paths):
        spec = modules[name]
        if name in disabled:
            issues.append({"disabled_path": paths[name]})
        for other in spec.get("excludes", []):
            if other in paths:
                issues.append({"conflict": [name, other]})
        for cap in spec.get("provides", []):
            providers.setdefault(cap, []).append(name)
        needs.update(spec.get("needs", []))
        startup[name] = [x for x in spec.get("after", []) if x in paths]
    for cap in sorted(needs):
        candidates = providers.get(cap, [])
        if len(candidates) != 1:
            issues.append({"capability": cap, "providers": candidates})
    try:
        order = list(TopologicalSorter(startup).static_order())
    except CycleError as exc:
        issues.append({"cycle": exc.args[1]})
        order = None
    return {"paths": paths, "issues": issues, "init_order": None if issues else order}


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
