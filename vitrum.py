"""Record a Python seed without requiring it to import Vitrum."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def _now():
    return datetime.now(timezone.utc)


def _write_status(directory, status):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=directory, delete=False
    ) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(status, stream, indent=2)
            stream.write("\n")
            stream.close()
            temporary.replace(directory / "status.json")
        finally:
            temporary.unlink(missing_ok=True)


def _check_tree(root):
    if root.is_symlink() or root.is_junction() or not root.is_dir():
        raise ValueError(f"Expected a regular directory: {root}")
    for directory, folders, files in os.walk(root):
        for name in folders + files:
            path = Path(directory) / name
            if path.is_symlink() or path.is_junction() or not (path.is_dir() or path.is_file()):
                raise ValueError(f"Expected a regular file or directory: {path}")


def record(lake, seed, arguments):
    seed = seed.absolute()
    resolved = seed.resolve()
    if seed.is_symlink() or not resolved.is_file() or not resolved.is_relative_to(lake):
        raise ValueError("Choose a Python seed inside a scope's src/ directory.")
    parts = resolved.relative_to(lake).parts
    if len(parts) < 3 or parts[1] != "src" or resolved.suffix != ".py":
        raise ValueError("Choose a Python seed inside a scope's src/ directory.")

    scope = lake / parts[0]
    source = scope / "src"
    runs = scope / "runs"
    if runs.resolve() != runs or runs.is_junction():
        raise ValueError("The scope's runs/ directory must not be a link.")
    _check_tree(source)

    entrypoint = resolved.relative_to(source)
    command = [sys.executable, "-u", str(entrypoint), *arguments]
    started = _now()
    timestamp = started.strftime("%Y-%m-%d_%H-%M-%SZ")
    name = f"{resolved.stem}-{timestamp}-{uuid4().hex[:8]}"
    directory = runs / name
    directory.mkdir(parents=True)
    status = {
        "state": "running",
        "started_at": started.isoformat(),
        "command": command,
        "python": sys.version.split()[0],
    }
    _write_status(directory, status)
    print(f"Run: {scope.name}/{name}", flush=True)

    try:
        archived = directory / "src"
        shutil.copytree(source, archived, ignore=shutil.ignore_patterns(
            "__pycache__", "*.pyc", ".git", ".env", ".env.*", "outputs",
        ))
        with tempfile.TemporaryDirectory() as temporary:
            work = Path(temporary) / "src"
            shutil.copytree(archived, work)
            outputs = work / "outputs"
            outputs.mkdir()
            try:
                with (directory / "run.log").open("wb") as log, subprocess.Popen(
                    command, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                ) as child:
                    try:
                        for chunk in iter(lambda: child.stdout.read1(65536), b""):
                            log.write(chunk)
                            sys.stdout.buffer.write(chunk)
                            sys.stdout.buffer.flush()
                        code = child.wait()
                    finally:
                        if child.poll() is None:
                            child.kill()
                            child.wait()
                    status["exit_code"] = code
            finally:
                if outputs.exists() or outputs.is_symlink():
                    _check_tree(outputs)
                    shutil.copytree(outputs, directory / "outputs")
        status["state"] = "completed" if code == 0 else "failed"
        return code if code >= 0 else 128 - code
    except KeyboardInterrupt:
        status["state"] = "interrupted"
        return 130
    except (OSError, ValueError) as error:
        status.update(state="failed", error=str(error))
        raise
    finally:
        status["finished_at"] = _now().isoformat()
        _write_status(directory, status)
