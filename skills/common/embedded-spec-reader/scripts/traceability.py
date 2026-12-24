"""Classify coverage of a single revisioned requirements matrix."""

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
    revisions = {}
    for item in rows(data.get("requirements")):
        key = label(item.get("id"))
        require(key not in revisions, f"duplicate requirement {key}")
        label(item.get("criterion"))
        revisions[key] = label(item.get("revision"))
    require(revisions, "no requirements")
    seen, orphan, stale = set(), [], []
    current = {key: {} for key in revisions}
    for case in rows(data.get("cases")):
        name = label(case.get("id"))
        require(name not in seen, f"duplicate case {name}")
        seen.add(name)
        key = label(case.get("requirement"))
        rev = label(case.get("revision"))
        status = case.get("result")
        require(status in ("pass", "fail", "pending"), f"bad result for {name}")
        if status != "pending":
            label(case.get("evidence"))
        if key not in revisions:
            orphan.append(name)
        elif rev != revisions[key]:
            stale.append(name)
        else:
            current[key][name] = status

    coverage = {}
    for key, results in current.items():
        coverage[key] = next((x for x in ("fail", "pending", "pass")
                              if x in results.values()), "uncovered")
    return {"coverage": coverage, "current": current, "orphan": orphan, "stale": stale}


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
