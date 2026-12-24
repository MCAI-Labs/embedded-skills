"""Diff two normalized SDK contracts and retain explicit unknowns."""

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


FIELDS = ("abi", "unit", "completion", "context", "lifetime", "errors")


def read_version(version):
    require(isinstance(version, dict), "expected a version record")
    label(version.get("version"))
    operations = version.get("operations")
    require(isinstance(operations, dict), "expected operations")
    for name, spec in operations.items():
        label(name)
        require(isinstance(spec, dict) and spec.keys() <= set(FIELDS), f"check fields in {name}")
        for value in spec.values():
            if value is not None:
                label(value)
    return operations


def analyze(data):
    old = read_version(data.get("before"))
    new = read_version(data.get("after"))
    require(old or new, "no operations to compare")
    changed, unknown, equal = {}, {}, []
    for name in sorted(old.keys() & new.keys()):
        for field in FIELDS:
            a, b = old[name].get(field), new[name].get(field)
            if a is None or b is None:
                unknown.setdefault(name, []).append(field)
            elif a != b:
                changed.setdefault(name, {})[field] = {"before": a, "after": b}
        if name not in changed and name not in unknown:
            equal.append(name)
    return {"before": data["before"]["version"], "after": data["after"]["version"],
            "removed": sorted(old.keys() - new.keys()), "added": sorted(new.keys() - old.keys()),
            "changed": changed, "unknown": unknown, "same_fields": equal}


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
