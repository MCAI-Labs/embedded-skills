"""Validate the skill collection and copy selected instructions to one project."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import sys

ROOT = Path(__file__).resolve().parents[1]
LOCK = "embedded-skills.lock.json"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
HEADER = re.compile(r"---\nname: ([\w-]+)\ndescription: ([^\n]+)\n---\n\n(.+)", re.S)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    # Older Windows Python versions do not expose Path.is_junction().
    try:
        attributes = getattr(path.lstat(), "st_file_attributes", 0)
    except FileNotFoundError:
        return
    require(not path.is_symlink() and not (attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),
            f"拒绝链接路径 {path}")


def catalog(root):
    """Support self-contained, single-file skills with plain one-line metadata."""
    base = root / "skills"
    profiles = json.loads((root / "profiles/catalog.json").read_text(encoding="utf-8"))
    require(isinstance(profiles, dict) and profiles, "缺少技能组合")
    groups = {}
    names = set()
    regular(base)
    for path in sorted(base.rglob("*")):
        regular(path)
        if path.is_dir():
            continue
        require(path.is_file() and path.name == "SKILL.md", f"未识别的技能文件 {path}")
        group = path.parent.parent.relative_to(base).as_posix()
        raw = path.read_bytes()
        match = HEADER.fullmatch(raw.decode("utf-8").strip())
        require(match, f"元数据或正文格式不正确 {path}")
        name, description, body = match.groups()
        require(name == path.parent.name and len(name) <= 64 and SLUG.fullmatch(name),
                f"名称与目录不匹配 {path}")
        require(name not in names, f"重复技能 {name}")
        require(0 < len(description.strip()) <= 1024 and ": " not in description
                and " #" not in description and description[0].isalnum()
                and not any(c in description for c in "<>"), f"请使用单行说明 {path}")
        require(body.startswith("# ") and "\n" in body and "[TODO" not in body, f"正文不完整 {path}")
        names.add(name)
        groups.setdefault(group, {})[name] = raw

    selected = {}
    used = set()
    for profile, folders in profiles.items():
        require(SLUG.fullmatch(profile) and isinstance(folders, list) and folders
                and all(isinstance(f, str) for f in folders)
                and len(folders) == len(set(folders)), f"组合格式错误 {profile}")
        selected[profile] = {}
        for folder in folders:
            require(folder in groups, f"组合 {profile} 引用了未知分组 {folder}")
            used.add(folder)
            selected[profile].update(groups[folder])
    require(used == set(groups), f"未分配的技能目录 {sorted(set(groups) - used)}")
    return selected


def manifest(profile, entries):
    info = {"format": 1, "profile": profile, "sha256": {
        name: hashlib.sha256(data).hexdigest() for name, data in entries.items()
    }}
    return (json.dumps(info, indent=2, sort_keys=True) + "\n").encode("utf-8")


def plan(project, profile, entries):
    """Detect all expected collisions before changing any project files."""
    regular(project)
    require(project.is_dir(), f"需要已存在的项目目录 {project}")
    dest = project / ".agents" / "skills"
    for parent in (dest.parent, dest):
        regular(parent)
        require(not parent.exists() or parent.is_dir(), f"需要目录 {parent}")

    targets = {}
    for name, data in sorted(entries.items()):
        folder = dest / name
        regular(folder)
        if folder.exists():
            require(folder.is_dir() and {p.name for p in folder.iterdir()} == {"SKILL.md"},
                    f"已有同名目录或附加文件 {folder}")
        targets[folder / "SKILL.md"] = data
    targets[project / LOCK] = manifest(profile, entries)
    new = {}
    for path, expected in targets.items():
        regular(path)
        if path.exists():
            require(path.is_file() and path.read_bytes() == expected,
                    f"存在不同内容，未覆盖 {path}")
        else:
            new[path] = expected
    return new


def install(project, profile, entries, apply):
    new = plan(project, profile, entries)
    for path in new:
        print("+", path.relative_to(project))
    print(f"{profile}  共 {len(entries)} 项技能，新增 {len(new)} 个文件")
    if not apply:
        print("仅预览，未写入。确认后可加 --apply")
        return
    for path, data in new.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            output.write(data)
    require(not plan(project, profile, entries), "写入后缺失文件")
    print("项目内文件逐字节核对通过")


def main():
    parser = argparse.ArgumentParser(description="检查、选择与导入嵌入式 Skills")
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("check", help="检查全部目录、名称和组合")
    show = commands.add_parser("list", help="列出组合或其中的技能")
    show.add_argument("profile", nargs="?")
    copy = commands.add_parser("install", help="预览或导入到指定项目")
    copy.add_argument("profile")
    copy.add_argument("--project", type=Path, required=True)
    copy.add_argument("--apply", action="store_true", help="实际写入，拒绝覆盖")
    args = parser.parse_args()
    try:
        profiles = catalog(ROOT)
        if args.cmd == "check":
            total = len(set().union(*profiles.values()))
            print(f"通过，{total} 个技能，{len(profiles)} 个组合")
        elif args.cmd == "list" and not args.profile:
            for name, entries in profiles.items():
                print(name, len(entries))
        else:
            require(args.profile in profiles, f"未知组合 {args.profile}")
            entries = profiles[args.profile]
            if args.cmd == "list":
                print("\n".join(sorted(entries)))
            else:
                install(args.project, args.profile, entries, args.apply)
    except (ValueError, OSError) as exc:
        print(f"停止，{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
