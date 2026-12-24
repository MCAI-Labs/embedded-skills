"""Read a single region's byte ranges and report unoccupied space as JSON."""

import argparse
import json
from pathlib import Path


def number(obj, key, minimum):
    value = obj.get(key)
    if type(value) is not int or value < minimum:
        raise ValueError(f"{key} must be an integer >= {minimum}")
    return value


def label(obj, key):
    value = obj.get(key) if isinstance(obj, dict) else None
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"expected nonempty {key}")
    return value


def budget(spec):
    region = label(spec, "region")
    capacity = number(spec, "capacity", 1)
    segments = spec.get("segments")
    if not isinstance(segments, list) or not segments:
        raise ValueError("expected a nonempty segments array")
    spans = []
    seen = set()
    for item in segments:
        name = label(item, "name")
        if name in seen:
            raise ValueError(f"duplicate segment {name}")
        seen.add(name)
        start = number(item, "offset", 0)
        end = start + number(item, "size", 1)
        if end > capacity:
            raise ValueError(f"{name} exceeds capacity")
        spans.append((start, end, name))

    cursor = used = largest = 0
    for start, end, name in sorted(spans):
        if start < cursor:
            raise ValueError(f"{name} overlaps a previous segment")
        largest = max(largest, start - cursor)
        cursor = end
        used += end - start
    return {"region": region, "capacity": capacity, "used": used,
            "free": capacity - used, "largest_gap": max(largest, capacity - cursor)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="local region description in JSON")
    args = parser.parse_args()
    try:
        if not args.input.is_file() or args.input.is_symlink():
            raise ValueError("expected a regular input file")
        report = budget(json.loads(args.input.read_text(encoding="utf-8")))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
