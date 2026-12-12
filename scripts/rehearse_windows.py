"""Test installation from the exact preview built from this checkout, without launching the UI."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from package_preview import build, verify


def rehearse(archive):
    data = archive.read_bytes()
    if data != build()[0]:
        raise ValueError("Rebuild the preview from this checkout before running setup")
    verify(data)
    with tempfile.TemporaryDirectory(prefix="Guardian 首装 ") as temp:
        root = Path(temp)
        home = root / "profile"
        home.mkdir()
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(
            ("GUARDIAN_", "CLAUDE_", "CODEX_", "OPENCODE_", "XDG_", "PYTHONPATH", "VIRTUAL_ENV"))}
        env.update(HOME=str(home), USERPROFILE=str(home), PIP_NO_CACHE_DIR="1",
                   PATH=str(Path(sys.executable).parent) + os.pathsep + env["PATH"])
        project = root / "AI Guardian"
        with zipfile.ZipFile(io.BytesIO(data)) as bundle:
            bundle.extractall(project)
        setup = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "setup.ps1"]

        def run(*args, **extra):
            result = subprocess.run(args, cwd=project, env={**env, **extra}, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, timeout=300)
            sys.stdout.buffer.write(result.stdout)
            sys.stdout.flush()
            result.check_returncode()
            return result.stdout

        run(*setup, "-CheckOnly")
        if (project / ".venv").exists():
            raise RuntimeError("Prerequisite check unexpectedly created a virtual environment")
        # Reproduce legacy Windows encoding even on UTF-8 developer machines.
        run(*setup, "-NoOpen", PYTHONIOENCODING="cp1252", PYTHONUTF8="0")
        python = project / ".venv/Scripts/python.exe"
        run(python, "-c", f"import sys, webview, guardian.server; assert sys.version_info[:2] == {sys.version_info[:2]}")
        run(python, "-X", "utf8", "-m", "pip", "check")
        if b"no network installation needed" not in run(*setup, "-NoOpen", PIP_NO_INDEX="1"):
            raise RuntimeError("Second installation did not reuse the existing environment")
        for path in (project / ".local", home / ".claude", home / ".codex", home / ".config/opencode"):
            if path.exists():
                raise RuntimeError(f"Setup unexpectedly created {path.name}")
    print("Verified Windows installation", sys.version.split()[0], hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    rehearse(parser.parse_args().archive)
