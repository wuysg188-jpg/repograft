"""Zero-dependency launcher for the RepoGraft Agent Skill.

Resolves a runnable ``repograft`` invocation in priority order:
1. ``repograft`` already installed on ``PATH``.
2. Editable ``.venv`` inside the RepoGraft source tree (when run from a clone).
3. ``uvx --from git+https://github.com/wuysg188-jpg/repograft.git repograft``.
4. ``python -m repograft`` in the current interpreter.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_REPO_URL = "git+https://github.com/wuysg188-jpg/repograft.git"


def _find_local_venv_cli() -> Path | None:
    """Locate .venv/Scripts/repograft.exe or .venv/bin/repograft in a source checkout."""
    start = Path(__file__).resolve().parent
    rel_candidates = (
        Path(".venv") / "Scripts" / "repograft.exe",
        Path(".venv") / "bin" / "repograft",
    )
    for parent in (start, *start.parents):
        if not (parent / "pyproject.toml").is_file():
            continue
        for rel in rel_candidates:
            candidate = parent / rel
            if candidate.is_file():
                return candidate
    return None


def resolve_command(
    args: list[str],
    *,
    repo_url: str = DEFAULT_REPO_URL,
) -> list[str]:
    """Return the argv list to execute RepoGraft with the given CLI args."""
    exe = shutil.which("repograft")
    if exe:
        return [exe, *args]

    venv_cli = _find_local_venv_cli()
    if venv_cli is not None:
        return [str(venv_cli), *args]

    uvx = shutil.which("uvx")
    if uvx:
        return [uvx, "--from", repo_url, "repograft", *args]

    if importlib.util.find_spec("repograft") is not None:
        return [sys.executable, "-m", "repograft", *args]

    raise RuntimeError(
        "RepoGraft CLI is not available on this machine. Install it once with:\n"
        f"  uv tool install {repo_url}\n"
        "or:\n"
        f"  pip install {repo_url}"
    )


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    try:
        cmd = resolve_command(args)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    proc = subprocess.run(cmd, env=env)
    return int(proc.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
