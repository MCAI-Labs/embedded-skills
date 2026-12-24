"""Inspect skills on demand and distribute self-contained project copies."""

import argparse
import hashlib
import json
import posixpath
from pathlib import Path
import re
import shutil
import stat
import sys
import unicodedata
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LOCK = "embedded-skills.lock.json"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
HEADER = re.compile(r"---\nname: ([\w-]+)\ndescription: ([^\n]+)\n---\n\n(.+)", re.S)
RESOURCES = ("references", "scripts", "assets")
INLINE_LINK = re.compile(r"\[[^\]\n]*\]\((<[^>\n]+>|[^)\s]+)(?:\s+\"[^\"]*\")?\)")
RESERVED = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", re.I)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path):
    # Older Windows Python versions do not expose Path.is_junction().
    try:
        info = path.lstat()
    except FileNotFoundError:
        return
    attributes = getattr(info, "st_file_attributes", 0)
    require(not stat.S_ISLNK(info.st_mode) and not (attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),
            f"拒绝链接路径 {path}")
    require(stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode), f"拒绝特殊文件 {path}")


def children(directory):
    """Check nodes before descending. A source must also work on Windows."""
    keys = set()
    for path in sorted(directory.iterdir()):
        regular(path)
        name = path.name
        key = unicodedata.normalize("NFC", name).casefold()
        require(key not in keys, f"路径大小写或规范化冲突 {path}")
        keys.add(key)
        require(not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
                and not name.endswith((" ", ".")) and not RESERVED.fullmatch(name),
                f"不可移植的路径 {path}")
        yield path


def resource_files(directory):
    for path in children(directory):
        require(path.name.casefold() not in {"skill.md", ".git", "__pycache__", ".ds_store"}
                and path.suffix.lower() not in {".pyc", ".pyo"}, f"无效的资源文件 {path}")
        if path.is_dir():
            yield from resource_files(path)
        else:
            yield path


def discover(directory):
    """Stop at a skill root. Index paths only, including nested binary assets."""
    items = list(children(directory))
    entry = directory / "SKILL.md"
    if not any(p.name == "SKILL.md" for p in items):
        for path in items:
            require(path.is_dir(), f"未识别的技能文件 {path}")
            yield from discover(path)
        return
    require(entry.is_file(), f"入口需要普通文件 {entry}")
    files = {"SKILL.md": entry}
    for path in items:
        if path == entry:
            continue
        require(path.is_dir() and path.name in RESOURCES, f"未识别的技能资源 {path}")
        for source in resource_files(path):
            files[source.relative_to(directory).as_posix()] = source
    yield files


def check_resources(files, *, require_discovery=False):
    """Validate local Markdown links and Python syntax without running helpers."""
    links = {}
    for rel, path in files.items():
        if rel.startswith("scripts/") and path.suffix == ".py":
            try:
                compile(path.read_bytes(), str(path), "exec", dont_inherit=True)
            except SyntaxError as exc:
                raise ValueError(f"脚本语法错误 {path}:{exc.lineno} {exc.msg}") from exc
        if rel != "SKILL.md" and not (rel.startswith("references/") and path.suffix == ".md"):
            continue
        links[rel] = set()
        for raw in INLINE_LINK.findall(path.read_text(encoding="utf-8")):
            target = raw.strip("<>")
            if target.startswith(("https://", "http://", "mailto:", "#")):
                continue
            target = unquote(target.split("#")[0])
            local = posixpath.normpath(posixpath.join(posixpath.dirname(rel), target))
            require(local in files, f"链接缺失或超出技能目录 {path} → {raw}")
            links[rel].add(local)

    if not require_discovery:
        return
    # A reference can introduce scripts or templates only for its own workflow.
    reachable = set()
    queue = ["SKILL.md"]
    while queue:
        rel = queue.pop()
        if rel not in reachable:
            reachable.add(rel)
            queue.extend(links.get(rel, ()))
    for folder in RESOURCES:
        if any(rel.startswith(folder + "/") for rel in files):
            require(any(rel.startswith(folder + "/") for rel in reachable),
                    f"{files['SKILL.md']} 缺少指向 {folder}/ 的使用指引")


def check_entry(path):
    # Universal newlines for parsing only. Distribution and hashing stay binary.
    match = HEADER.fullmatch(path.read_text(encoding="utf-8").strip())
    require(match, f"元数据或正文格式不正确 {path}")
    name, description, body = match.groups()
    require(name == path.parent.name, f"名称与目录不匹配 {path}")
    require(0 < len(description.strip()) <= 1024 and ": " not in description
            and " #" not in description and description[0].isalnum()
            and not any(c in description for c in "<>"), f"请使用单行说明 {path}")
    require(body.startswith("# ") and "\n" in body and "[TODO" not in body, f"正文不完整 {path}")


def catalog(root):
    """Build a path index without loading any skill's text or attachments."""
    base = root / "skills"
    profiles = json.loads((root / "profiles/catalog.json").read_text(encoding="utf-8"))
    require(isinstance(profiles, dict) and profiles, "缺少技能组合")
    groups = {}
    names = set()
    regular(base)
    for files in discover(base):
        path = files["SKILL.md"]
        group = path.parent.parent.relative_to(base).as_posix()
        name = path.parent.name
        require(len(name) <= 64 and SLUG.fullmatch(name), f"无效的技能目录名 {path}")
        require(name not in names, f"重复技能 {name}")
        names.add(name)
        groups.setdefault(group, {})[name] = files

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


def inspect_skill(profiles, name, resource=None):
    files = next((group[name] for group in profiles.values() if name in group), None)
    require(files is not None, f"未知技能 {name}")
    if resource is None:
        print("\n".join(files))
        return
    # Exact membership prevents user-provided absolute paths or traversals.
    require(resource in files, f"未知技能文件 {name}/{resource}")
    path = files[resource]
    try:
        body = path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"只显示 UTF-8 文本，二进制资源请使用原文件 {path}") from exc
    require(not re.search(r"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]", body),
            f"文件含控制字符，请使用原文件 {path}")
    print(body, end="")


def chunks(stream):
    return iter(lambda: stream.read(128 * 1024), b"")


def digest(path):
    checksum = hashlib.sha256()
    with path.open("rb") as stream:
        for block in chunks(stream):
            checksum.update(block)
    return checksum.hexdigest()


def manifest(profile, entries):
    info = {"format": 1, "profile": profile, "sha256": {}}
    resources = {}
    for name, files in entries.items():
        info["sha256"][name] = digest(files["SKILL.md"])
        for rel, source in files.items():
            if rel != "SKILL.md":
                resources[f"{name}/{rel}"] = digest(source)
    if resources:
        info.update(format=2, resources=resources)
    return (json.dumps(info, indent=2, sort_keys=True) + "\n").encode("utf-8")


def same_file(target, source):
    if isinstance(source, bytes):
        return target.read_bytes() == source
    with target.open("rb") as saved, source.open("rb") as original:
        return all(saved.read(len(block)) == block for block in chunks(original)) and not saved.read(1)


def check_existing(folder, files):
    """Reject foreign files and links, but allow repair of missing expected files."""
    allowed = set()
    for rel in files:
        path = folder / rel
        while path != folder:
            allowed.add(path.relative_to(folder).as_posix())
            path = path.parent

    def walk(directory):
        for path in children(directory):
            rel = path.relative_to(folder).as_posix()
            require(rel in allowed and path.is_file() == (rel in files),
                    f"已有同名目录或附加文件 {path}")
            if path.is_dir():
                walk(path)

    walk(folder)


def plan(project, profile, entries):
    """Detect all expected collisions before changing any project files."""
    regular(project)
    require(project.is_dir(), f"需要已存在的项目目录 {project}")
    dest = project / ".agents" / "skills"
    for parent in (dest.parent, dest):
        regular(parent)
        require(not parent.exists() or parent.is_dir(), f"需要目录 {parent}")
    lock = project / LOCK
    regular(lock)

    targets = {}
    for name, files in sorted(entries.items()):
        folder = dest / name
        regular(folder)
        if folder.exists():
            require(folder.is_dir(), f"需要技能目录 {folder}")
            check_existing(folder, files)
            require((folder / "SKILL.md").is_file() or lock.is_file(),
                    f"已有目录缺少技能入口且没有锁文件，保留原件 {folder}")
        for rel, source in files.items():
            targets[folder / rel] = source
    targets[lock] = manifest(profile, entries)
    new = {}
    for path, source in targets.items():
        regular(path)
        if path.exists():
            require(path.is_file() and same_file(path, source),
                    f"存在不同内容，未覆盖 {path}")
        else:
            new[path] = source
    return new


def install(project, profile, entries, apply=False, verify=False):
    for files in entries.values():
        check_entry(files["SKILL.md"])
        check_resources(files)
    new = plan(project, profile, entries)
    for path in new:
        print("+", path.relative_to(project))
    if verify:
        require(not new, f"核验失败，缺少 {len(new)} 个文件")
        print(f"{profile}  技能、资源和锁文件逐字节核对通过")
        return
    print(f"{profile}  共 {len(entries)} 项技能，新增 {len(new)} 个文件")
    if not apply:
        print("仅预览，未写入。确认后可加 --apply")
        return
    for path, source in new.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as output:
            if isinstance(source, bytes):
                output.write(source)
            else:
                with source.open("rb") as stream:
                    shutil.copyfileobj(stream, output)
    require(not plan(project, profile, entries), "写入后缺失文件")
    print("项目内文件逐字节核对通过")


def main():
    parser = argparse.ArgumentParser(description="检查、选择与导入嵌入式 Skills")
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser("check", help="检查技能、资源链接、Python 语法和组合")
    show = commands.add_parser("list", help="列出组合或其中的技能")
    show.add_argument("profile", nargs="?")
    resources = commands.add_parser("resources", help="列出技能内的文件路径")
    resources.add_argument("skill")
    read = commands.add_parser("show", help="读取一个 UTF-8 文件，不运行脚本")
    read.add_argument("skill")
    read.add_argument("path", nargs="?", default="SKILL.md")
    copy = commands.add_parser("install", help="预览或导入到指定项目")
    copy.add_argument("profile")
    copy.add_argument("--project", type=Path, required=True)
    copy.add_argument("--apply", action="store_true", help="实际写入，拒绝覆盖")
    verify = commands.add_parser("verify", help="只读核验已安装的技能、资源及锁文件")
    verify.add_argument("profile")
    verify.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    try:
        profiles = catalog(ROOT)
        if args.cmd == "check":
            unique = {k: v for entries in profiles.values() for k, v in entries.items()}
            for files in unique.values():
                check_entry(files["SKILL.md"])
                check_resources(files, require_discovery=True)
            count = sum(len(files) - 1 for files in unique.values())
            print(f"通过，{len(unique)} 个技能，{len(profiles)} 个组合，{count} 个配套文件")
        elif args.cmd in ("resources", "show"):
            inspect_skill(profiles, args.skill, getattr(args, "path", None))
        elif args.cmd == "list" and not args.profile:
            for name, entries in profiles.items():
                print(name, len(entries))
        else:
            require(args.profile in profiles, f"未知组合 {args.profile}")
            entries = profiles[args.profile]
            if args.cmd == "list":
                print("\n".join(sorted(entries)))
            elif args.cmd == "verify":
                install(args.project, args.profile, entries, verify=True)
            else:
                install(args.project, args.profile, entries, args.apply)
    except (ValueError, OSError) as exc:
        print(f"停止，{exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
