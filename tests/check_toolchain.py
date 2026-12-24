"""Integration check with local host tools and installed scripts. No device or SDK."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def run(work, *args):
    return subprocess.check_output(args, cwd=work, timeout=30)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check(work, cc, nm):
    cli = Path(__file__).resolve().parents[1] / "tools/skills.py"
    for profile in ("jieli-br33", "rust"):
        (work / profile).mkdir()
        run(work, sys.executable, "-I", "-B", cli, "install", profile, "--project", profile, "--apply")
    skills = work / "jieli-br33/.agents/skills"
    rust = work / "rust/.agents/skills"
    python = [sys.executable, "-I", "-B"]

    (work / "fixture.h").write_bytes(b"#define TCFG_HRSENSOR_CONFIG_ENABLE 0\n"
                                    b"#define TCFG_SPORT_HEALTH_HEART_RATE (1)\n")
    (work / "macros.txt").write_bytes(run(work, cc, "-E", "-dM", "-x", "c", "fixture.h"))
    macro = skills / "jieli-sdk-analysis/scripts/watch_macros.py"
    states = json.loads(run(work, *python, macro, "macros.txt"))
    require(states["TCFG_HRSENSOR_CONFIG_ENABLE"]["state"] == "zero", "missing zero switch")
    require(states["TCFG_SPORT_HEALTH_HEART_RATE"]["state"] == "one", "missing one switch")

    for version in ("before", "after"):
        source = b"int keep(int x) {return 2*x;}\n"
        if version == "before":
            source += b"int gone(int x) {return x+1;}\n"
        (work / "fixture.c").write_bytes(source)
        run(work, cc, "-c", "fixture.c", "-o", "fixture.o")
        table = run(work, nm, "-S", "--defined-only", "--format=bsd", "--radix=x", "fixture.o")
        (work / (version + ".txt")).write_bytes(table)
    symbols = skills / "embedded-c-build/scripts/symbol_diff.py"
    diff = json.loads(run(work, *python, symbols, "after.txt", "--before", "before.txt"))
    require("gone" in diff["removed"] and "keep" not in diff["removed"], "incorrect symbol diff")

    # Cargo reads two local manifests. No build.rs, proc macro or registry dependency.
    (work / "src").mkdir()
    (work / "src/main.rs").write_bytes(b"fn main() {}\n")
    (work / "lib/src").mkdir(parents=True)
    (work / "lib/src/lib.rs").write_bytes(b"#![no_std]\n")
    (work / "lib/Cargo.toml").write_bytes(
        b'[package]\nname="display"\nversion="0.1.0"\nedition="2021"\n[features]\nalloc=[]\n')
    (work / "Cargo.toml").write_bytes(
        b'[package]\nname="watch"\nversion="0.1.0"\nedition="2021"\n'
        b'[dependencies]\ndisplay={path="lib",features=["alloc"]}\n')
    metadata = run(work, "cargo", "metadata", "--offline", "--format-version", "1")
    (work / "meta.json").write_bytes(metadata)
    paths = rust / "embedded-rust-runtime/scripts/feature_paths.py"
    result = json.loads(run(work, *python, paths, "meta.json"))
    ids = {p["name"]: p["id"] for p in json.loads(metadata)["packages"]}
    hit, = result["candidates"]
    require(hit["scope"] == "normal" and hit["features"] == ["alloc"] and
            hit["path"] == [ids["watch"], ids["display"]], "incorrect feature path")
    for profile in ("jieli-br33", "rust"):
        run(work, *python, cli, "verify", profile, "--project", profile)
    print("Preprocessor, GNU nm and Cargo metadata checks passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default="gcc", help="GCC-compatible compiler")
    parser.add_argument("--nm", default="nm", help="GNU nm for the matching object format")
    options = parser.parse_args()
    with TemporaryDirectory(prefix="embedded-toolchain-") as tmp:
        check(Path(tmp), options.cc, options.nm)
