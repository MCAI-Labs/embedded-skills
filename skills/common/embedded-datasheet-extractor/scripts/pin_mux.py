"""Match cited mux evidence against a specific part, package and revision."""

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


def names(value):
    require(isinstance(value, list), "expected a list of names")
    require(len({label(x) for x in value}) == len(value), "duplicate name")
    return value


def rows(value):
    require(isinstance(value, list) and all(isinstance(x, dict) for x in value),
            "expected a list of records")
    return value


def selector(item):
    return tuple(label(item.get(k)) for k in ("part", "package", "revision", "function"))


def analyze(data):
    target = selector(data)
    matches = {p: [] for p in names(data.get("pads"))}
    require(matches, "no pads selected")
    for row in rows(data.get("records")):
        pad = label(row.get("pad"))
        state = row.get("state")
        require(state in ("supported", "excluded", "conditional"), f"bad state for {pad}")
        require("pin" in row, f"missing pin for {pad}")
        pin = row["pin"]
        if pin is None:
            require(state == "excluded", f"unbonded {pad} must be excluded")
        else:
            label(pin)
        condition = label(row.get("condition")) if state == "conditional" else None
        source = label(row.get("source"))
        if selector(row) == target and pad in matches:
            matches[pad].append({"pin": pin, "state": state, "condition": condition,
                                 "source": source})
    result = {}
    for pad, evidence in matches.items():
        facts = {(r["pin"], r["state"], r["condition"]) for r in evidence}
        state = "unknown" if not facts else "conflict" if len(facts) > 1 else evidence[0]["state"]
        result[pad] = {"state": state, "evidence": evidence}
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
