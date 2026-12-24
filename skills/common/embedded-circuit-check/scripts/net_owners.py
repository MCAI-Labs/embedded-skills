"""Check a simultaneous snapshot of net drivers and voltage limits per mode."""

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


def number(value, minimum=0):
    require(type(value) is int and value >= minimum, f"expected integer >= {minimum}")
    return value


def analyze(data):
    seen, report = set(), []
    for row in rows(data.get("snapshots")):
        key = label(row.get("mode")), label(row.get("net"))
        require(key not in seen, f"duplicate snapshot {key}")
        seen.add(key)
        owners = row.get("owners")
        require(isinstance(owners, dict) and owners, "expected drivers")
        for name, kind in owners.items():
            label(name)
            require(kind in ("pp", "od", "in", "z", "unknown"), f"bad driver {name}")
        active = [k for k, v in owners.items() if v in ("pp", "od")]
        pull = row.get("pull")
        require(pull in ("present", "absent", "unknown"), "bad pull status")
        issues = []
        if "unknown" in owners.values():
            issues.append("unknown_driver")
        if "pp" in owners.values() and len(active) > 1:
            issues.append("possible_contention")
        if "od" in owners.values() and pull != "present":
            issues.append("pull_" + pull)
        high, limit = row.get("high_mv"), row.get("limit_mv")
        for value in (high, limit):
            if value is not None:
                number(value)
        if high is None or limit is None:
            issues.append("unknown_voltage")
        elif high > limit:
            issues.append("above_limit")
        report.append({"mode": key[0], "net": key[1], "active": active, "issues": issues})
    require(report, "no snapshots")
    return report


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
