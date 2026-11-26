"""Record and browse local experiment runs."""

import argparse
import difflib
import json
import subprocess
import sys
import tomllib
from pathlib import Path

from vitrum import record


MARKER = "vitrum.toml"
FORMAT_VERSION = 1


def _check_marker(marker):
    with marker.open("rb") as stream:
        settings = tomllib.load(stream)
    if settings.get("format_version") != FORMAT_VERSION:
        raise ValueError(f"Unsupported scope lake format: {marker}")


def _init(root):
    root = root.resolve()
    if not root.is_dir():
        raise ValueError(f"Create the directory first: {root}")
    marker = root / MARKER
    try:
        with marker.open("x", encoding="utf-8") as stream:
            stream.write(f"format_version = {FORMAT_VERSION}\n")
    except FileExistsError:
        _check_marker(marker)
        print(f"Scope lake already initialized: {root}")
    else:
        print(f"Initialized scope lake: {root}")


def _find_lake(start):
    for directory in (start, *start.parents):
        marker = directory / MARKER
        if marker.exists():
            _check_marker(marker)
            return directory
    raise ValueError("No scope lake found. Run vit init in its root directory.")


def _runs(lake):
    runs = []
    for scope in sorted(lake.iterdir()):
        directory = scope / "runs"
        if not directory.is_dir() or not directory.resolve().is_relative_to(lake):
            continue
        for run in sorted(directory.iterdir(), reverse=True):
            if run.is_dir() and run.resolve().is_relative_to(directory.resolve()):
                runs.append(run)
    return runs


def _run_id(run):
    return f"{run.parent.parent.name}/{run.name}"


def _find_run(runs, identifier):
    matches = [run for run in runs if identifier in (run.name, _run_id(run))]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise ValueError(f"Run not found: {identifier}")
    names = ", ".join(_run_id(run) for run in matches)
    raise ValueError(f"Ambiguous run ID. Use one of: {names}")


def _description(run):
    path = run / "experiment.md"
    if path.is_file():
        return path.read_text(encoding="utf-8").strip() or "Unknown"
    return "Unknown"


def _json_file(run, name):
    path = run / name
    if name == "results.json" and not path.is_file():
        path = run / "outputs" / name
    if name == "config.json" and not path.is_file():
        path = run / "src" / "config.toml"
        if path.is_file():
            return path.read_text(encoding="utf-8").rstrip()
    if not path.is_file():
        return None
    return json.dumps(json.loads(path.read_text(encoding="utf-8")), indent=2, sort_keys=True)


def _list(runs, scope):
    if scope is not None:
        runs = [run for run in runs if run.parent.parent.name == scope]
    if not runs:
        print("No runs found.")
        return
    print("RUN\tSTATE\tDESCRIPTION")
    for run in runs:
        status = run / "status.json"
        state = "unknown"
        if status.is_file():
            state = json.loads(status.read_text(encoding="utf-8")).get("state", "unknown")
        print(f"{_run_id(run)}\t{state}\t{_description(run).splitlines()[0]}")


def _show(run):
    print(f"Run: {_run_id(run)}")
    print(f"Path: {run}")
    print(f"Description: {_description(run)}")
    for label, name in (("Status", "status.json"), ("Configuration", "config.json"), ("Results", "results.json")):
        print(f"\n{label}:")
        document = _json_file(run, name)
        print("Unknown" if document is None else document)
    print("\nFiles:")
    for path in sorted(run.iterdir()):
        print(f"  {path.name}{'/' if path.is_dir() else ''}")


def _diff(lake, left, right, results):
    if results:
        before = _json_file(left, "results.json")
        after = _json_file(right, "results.json")
        if before is None and after is None:
            print("No results recorded in either run.")
            return 0
        changes = list(difflib.unified_diff(
            (before or "").splitlines(), (after or "").splitlines(),
            fromfile=_run_id(left), tofile=_run_id(right), lineterm="",
        ))
        if changes:
            print("\n".join(changes))
        return int(bool(changes))

    sources = [run / "src" for run in (left, right)]
    for run, source in zip((left, right), sources):
        if not source.is_dir():
            raise ValueError(f"No source snapshot in {_run_id(run)}.")
    try:
        return subprocess.run(
            ["git", "--no-pager", "diff", "--no-index", "--no-ext-diff", "--no-textconv", "--",
             *(str(source.relative_to(lake)) for source in sources)],
            cwd=lake,
        ).returncode
    except FileNotFoundError as error:
        raise ValueError("Install Git to compare source snapshots.") from error


def main(argv=None):
    parser = argparse.ArgumentParser(prog="vit", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Mark an existing directory as a scope lake.").add_argument(
        "directory", nargs="?", type=Path, default=Path.cwd()
    )
    launch = commands.add_parser("run", help="Record a Python seed from a source snapshot.")
    launch.add_argument("seed", type=Path)
    launch.add_argument("arguments", nargs=argparse.REMAINDER)
    commands.add_parser("list", help="List recorded runs.").add_argument("--scope")
    commands.add_parser("show", help="Show one run's metadata and files.").add_argument("run")
    compare = commands.add_parser("diff", help="Compare archived source trees.")
    compare.add_argument("--results", action="store_true", help="Compare JSON results instead.")
    compare.add_argument("left")
    compare.add_argument("right")
    args = parser.parse_args(argv)
    try:
        if args.command == "init":
            _init(args.directory)
            return 0
        lake = _find_lake(Path.cwd().resolve())
        if args.command == "run":
            return record(lake, args.seed, args.arguments)
        runs = _runs(lake)
        if args.command == "list":
            _list(runs, args.scope)
        elif args.command == "show":
            _show(_find_run(runs, args.run))
        else:
            return _diff(lake, _find_run(runs, args.left), _find_run(runs, args.right), args.results)
    except (OSError, ValueError) as error:
        print(f"vit: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
