"""Inspect selected BR33 Watch switches in an existing single-unit macro dump."""

import argparse
import re
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


DEFAULTS = ["TCFG_HRSENSOR_CONFIG_ENABLE", "TCFG_SPORT_HEALTH_HEART_RATE"]
IDENTIFIER = r"[A-Za-z_][A-Za-z_0-9]*"


def resolve(table, name):
    if name not in table:
        return {"state": "absent", "chain": []}
    chain, seen = [], set()
    while name in table and name not in seen:
        chain.append(name)
        seen.add(name)
        value = table[name]
        while value.startswith("(") and value.endswith(")"):
            value = value[1:-1].strip()
        if re.fullmatch(r"(?:0[xX]0*)?[01]", value):
            return {"state": "one" if value.endswith("1") else "zero", "chain": chain}
        if not re.fullmatch(IDENTIFIER, value):
            break
        name = value
    return {"state": "unknown", "chain": chain}


def analyze(data, selected):
    table = {}
    for index, line in enumerate(data.splitlines(), 1):
        if not line.strip():
            continue
        match = re.fullmatch(r"\s*#\s*define\s+(" + IDENTIFIER + r")(\s.*|\(.*|)", line)
        require(match and not line.rstrip().endswith("\\"), f"invalid macro row {index}")
        name, body = match.groups()
        require(name not in table, f"duplicate macro at row {index}")
        table[name] = "" if body.startswith("(") else body.strip()
    require(table, "empty macro dump")
    require(all(re.fullmatch(IDENTIFIER, name) for name in selected), "invalid macro name")
    return {name: resolve(table, name) for name in selected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--macro", action="append", help="inspect one name (repeatable)")
    args = parser.parse_args()
    try:
        require(args.input.is_file() and not args.input.is_symlink(), "expected a regular input file")
        data = args.input.read_text(encoding="utf-8-sig")
        report = analyze(data, args.macro or DEFAULTS)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
