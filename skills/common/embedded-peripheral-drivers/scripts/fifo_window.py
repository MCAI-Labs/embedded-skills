"""Check a FIFO first-release deadline and sustained service under bounded arrivals."""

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


def number(value, minimum=0):
    require(type(value) is int and value >= minimum, f"expected integer >= {minimum}")
    return value


def analyze(data):
    depth = number(data.get("depth"), 1)
    mark = number(data.get("watermark"), 1)
    guard = number(data.get("guard"))
    rate = number(data.get("rate_hz"), 1)
    latency = number(data.get("first_us"))
    batch = number(data.get("batch"), 1)
    period = number(data.get("period_us"), 1)
    require(mark + guard <= depth and batch <= depth, "watermark, guard or batch exceeds capacity")
    headroom = depth - guard - mark
    arrivals = (latency * rate + 999_999) // 1_000_000
    return {"deadline_us": headroom * 1_000_000 // rate, "new_samples": arrivals,
            "first_margin": headroom - arrivals, "first_within_budget": arrivals <= headroom,
            "sustained_headroom": batch * 1_000_000 > period * rate}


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
