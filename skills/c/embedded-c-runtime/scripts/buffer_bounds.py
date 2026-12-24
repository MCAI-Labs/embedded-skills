"""Audit byte slices under an explicit unsigned length and alignment contract."""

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


def rows(value):
    require(isinstance(value, list) and all(isinstance(x, dict) for x in value),
            "expected a list of records")
    return value


def number(value, minimum=0):
    require(type(value) is int and value >= minimum, f"expected integer >= {minimum}")
    return value


def analyze(data):
    bits = number(data.get("bits"), 1)
    require(bits <= 64, "length types up to 64 bits only")
    limit = (1 << bits) - 1
    capacity = number(data.get("capacity"))
    align = number(data.get("alignment"), 1)
    base = number(data.get("base_mod"))
    require(capacity <= limit and base < align, "invalid capacity or base residue")
    results = []
    for request in rows(data.get("requests")):
        offset = number(request.get("offset"))
        count = number(request.get("count"))
        width = number(request.get("width"), 1)
        if max(offset, count, width) > limit:
            result = "unrepresentable"
        elif offset > capacity:
            result = "offset_outside"
        elif count > limit // width:
            result = "multiply_overflow"
        elif count > (capacity - offset) // width:
            result = "exceeds_buffer"
        elif count and (base + offset) % align:
            result = "misaligned"
        else:
            results.append({"result": "fits", "span": [offset, offset + count * width]})
            continue
        results.append({"result": result})
    require(results, "no requests")
    return results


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
