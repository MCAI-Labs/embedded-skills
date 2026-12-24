"""Verify ordered segment lengths and hashes against an existing raw app image."""

import argparse
import hashlib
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


def analyze(data, app):
    variant = label(data.get("variant"))
    parts = rows(data.get("parts"))
    require(parts and app.is_file() and not app.is_symlink(), "expected parts and a regular image")
    seen, records = set(), []
    offset = 0
    with app.open("rb") as stream:
        for item in parts:
            name = label(item.get("name"))
            require(name not in seen, f"duplicate label {name}")
            seen.add(name)
            size = number(item.get("size"))
            expected = label(item.get("sha256")).lower()
            require(len(expected) == 64 and all(c in "0123456789abcdef" for c in expected),
                    f"invalid digest for {name}")
            actual = hashlib.sha256()
            remaining = size
            while remaining:
                chunk = stream.read(min(remaining, 65536))
                if not chunk:
                    break
                actual.update(chunk)
                remaining -= len(chunk)
            digest = actual.hexdigest()
            records.append({"name": name, "offset": offset, "size": size,
                            "read": size - remaining, "sha256": digest,
                            "match": remaining == 0 and digest == expected})
            offset += size
        actual_size = stream.seek(0, 2)
    require(offset > 0, "manifest describes an empty application")
    matches = actual_size == offset and all(item["match"] for item in records)
    return {"variant": variant, "parts": records, "expected_size": offset,
            "actual_size": actual_size, "matches": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--app", required=True, type=Path)
    args = parser.parse_args()
    try:
        require(args.input.is_file() and not args.input.is_symlink(), "expected a regular input file")
        data = json.loads(args.input.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
        require(isinstance(data, dict), "expected a JSON object")
        report = analyze(data, args.app)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
