"""Trace candidate Cargo feature paths by dependency kind from format-version 1 metadata."""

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


def indexed(items):
    table = {}
    for item in rows(items):
        key = label(item.get("id"))
        require(key not in table, f"duplicate package {key}")
        table[key] = item
    return table


def analyze(data, root, features):
    require(type(data.get("version")) is int and data["version"] == 1, "expected format 1")
    resolve = data.get("resolve")
    require(isinstance(resolve, dict), "resolve missing, supply dependency metadata")
    nodes = indexed(resolve.get("nodes"))
    packages = indexed(data.get("packages"))
    root = root if root is not None else resolve.get("root")
    require(isinstance(root, str) and root in nodes, "specify --root with an exact package ID")
    wanted = set(names(features))
    macros = set()
    for key in nodes:
        require(key in packages, f"missing package {key}")
        targets = rows(packages[key].get("targets"))
        require(targets, f"no targets for {key}")
        for target in targets:
            if "proc-macro" in names(target.get("kind")):
                macros.add(key)

    queue = deque([("normal", [root], [])])
    seen, hits = {("normal", root)}, []
    while queue:
        scope, path, conditions = queue.popleft()
        node = nodes[path[-1]]
        found = sorted(wanted.intersection(names(node.get("features"))))
        if found:
            hits.append({"scope": scope, "path": path, "conditions": conditions, "features": found})
        for dep in rows(node.get("deps")):
            dest = label(dep.get("pkg"))
            kinds = rows(dep.get("dep_kinds"))
            require(dest in nodes and kinds, f"missing node or dependency kind for {dest}")
            for edge in kinds:
                kind, target = edge.get("kind"), edge.get("target")
                require("kind" in edge and kind in (None, "build", "dev"), "unknown edge kind")
                require("target" in edge and (target is None or isinstance(target, str)),
                        "missing or invalid target condition")
                next_scope = scope
                if scope == "normal":
                    next_scope = kind or ("proc-macro" if dest in macros else "normal")
                if (next_scope, dest) not in seen:
                    seen.add((next_scope, dest))
                    queue.append((next_scope, path + [dest], conditions + [target]))
    return {"root": root, "candidates": hits}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--root", help="exact package ID for a workspace")
    parser.add_argument("--feature", action="append", help="exact feature to find (repeatable)")
    args = parser.parse_args()
    try:
        require(args.input.is_file() and not args.input.is_symlink(), "expected a regular input file")
        data = json.loads(args.input.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        require(isinstance(data, dict), "expected a JSON object")
        report = analyze(data, args.root, args.feature or ["std", "alloc"])
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
