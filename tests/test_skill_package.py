"""Tests for the self-contained RepoGraft Agent Skill and plugin manifests."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
RUNNER_PATH = ROOT / "skills" / "repograft" / "scripts" / "repograft_run.py"


def _load_runner():
    spec = importlib.util.spec_from_file_location("repograft_run", RUNNER_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_skill_markdown_and_runner_exist():
    skill_md = ROOT / "skills" / "repograft" / "SKILL.md"
    assert skill_md.is_file()
    content = skill_md.read_text(encoding="utf-8")
    assert content.startswith("---\n")
    assert "name: repograft" in content
    assert "repograft_run.py" in content
    assert "--open" in content
    assert RUNNER_PATH.is_file()


def test_runner_resolution_priority(monkeypatch):
    runner = _load_runner()

    # 1) Installed CLI on PATH wins
    monkeypatch.setattr(runner.shutil, "which", lambda name: "/bin/repograft" if name == "repograft" else None)
    assert runner.resolve_command(["demo", "--open"]) == ["/bin/repograft", "demo", "--open"]

    # 2) No PATH binary and no local venv -> uvx fallback
    monkeypatch.setattr(runner, "_find_local_venv_cli", lambda: None)
    monkeypatch.setattr(runner.shutil, "which", lambda name: "/usr/bin/uvx" if name == "uvx" else None)
    cmd = runner.resolve_command(["providers"])
    assert cmd == [
        "/usr/bin/uvx",
        "--from",
        "git+https://github.com/wuysg188-jpg/repograft.git",
        "repograft",
        "providers",
    ]

    # 3) No PATH binary, no venv, no uvx -> python -m repograft when importable
    monkeypatch.setattr(runner.shutil, "which", lambda name: None)
    monkeypatch.setattr(runner.importlib.util, "find_spec", lambda name: object() if name == "repograft" else None)
    assert runner.resolve_command(["demo"]) == [runner.sys.executable, "-m", "repograft", "demo"]

    # 4) Nothing available -> clear actionable RuntimeError
    monkeypatch.setattr(runner.importlib.util, "find_spec", lambda name: None)
    with pytest.raises(RuntimeError, match="uv tool install"):
        runner.resolve_command(["demo"])


def test_plugin_manifests_are_valid_json():
    manifests = [
        ROOT / ".claude-plugin" / "plugin.json",
        ROOT / ".claude-plugin" / "marketplace.json",
        ROOT / ".codex-plugin" / "plugin.json",
        ROOT / ".agents" / "plugins" / "marketplace.json",
    ]
    for path in manifests:
        assert path.is_file(), f"Missing manifest: {path}"
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        assert data.get("name") == "repograft"
        assert "wuysg188-jpg" in raw
