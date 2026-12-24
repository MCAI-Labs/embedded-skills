"""Compare GNU nm BSD defined-symbol reports with hexadecimal addresses and sizes."""

import argparse
import re
import json
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def parse(text):
    symbols = {}
    for index, line in enumerate(text.splitlines(), 1):
        fields = line.split()
        if not fields:
            continue
        require(len(fields) in (3, 4), f"expected BSD nm output at line {index}")
        *values, kind, name = fields
        require(re.fullmatch("[A-Za-z?]", kind) and kind != "U", f"check type at line {index}")
        require(all(re.fullmatch("[0-9A-Fa-f]+", v) for v in values), f"bad hex at line {index}")
        size = int(values[1], 16) if len(values) == 2 else None
        symbols.setdefault(name, []).append((kind, size))
    require(symbols, "empty symbol table")
    return symbols


def analyze(before, text):
    require(before.is_file() and not before.is_symlink(), "expected regular baseline")
    a = parse(before.read_text(encoding="utf-8-sig"))
    b = parse(text)
    ambiguous, unmeasured, changed = {}, {}, {}
    added, removed, same = [], [], []
    for name in sorted(a.keys() | b.keys()):
        left, right = a.get(name, []), b.get(name, [])
        if any(size is None for _, size in left + right):
            unmeasured[name] = sum(size is None for _, size in left + right)
        if max(len(left), len(right)) > 1:
            ambiguous[name] = [len(left), len(right)]
        elif not left:
            added.append(name)
        elif not right:
            removed.append(name)
        elif name not in unmeasured:
            if left == right:
                same.append(name)
            else:
                changed[name] = {"before": left[0], "after": right[0],
                                 "delta": right[0][1] - left[0][1]}
    return {"added": added, "removed": removed, "changed": changed, "same": same,
            "ambiguous": ambiguous, "unmeasured": unmeasured}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--before", required=True, type=Path)
    args = parser.parse_args()
    try:
        require(args.input.is_file() and not args.input.is_symlink(), "expected a regular input file")
        data = args.input.read_text(encoding="utf-8-sig")
        report = analyze(args.before, data)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
