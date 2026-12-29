"""Unit tests for deterministic SPDX license matrix and async GitHub collector."""

from __future__ import annotations

import base64

import httpx
import pytest

from repograft.collector import (
    API_VERSION,
    RateLimitError,
    collect_repos,
    parse_repo_ref,
    select_key_files,
)
from repograft.license_matrix import (
    audit_licenses,
    normalize_spdx,
    repo_license_status,
)


def test_spdx_aliases_and_canonical_casing():
    assert normalize_spdx("GPL-3.0-only") == "GPL-3.0"
    assert normalize_spdx("gpl-2.0-or-later") == "GPL-2.0"
    assert normalize_spdx("apache 2.0") == "Apache-2.0"
    assert normalize_spdx("bsd 3-clause") == "BSD-3-Clause"
    assert normalize_spdx("the unlicense") == "Unlicense"
    assert normalize_spdx("no assertion") == "NOASSERTION"
    assert normalize_spdx("not-a-license") == "UNKNOWN"
    assert normalize_spdx(None) == "UNKNOWN"


def test_protocol_matrix_pairs_and_directional_target():
    assert audit_licenses({"a": "MIT", "b": "MIT"})["pairs"][0]["status"] == "green"
    assert audit_licenses({"a": "MIT", "b": "GPL-3.0"})["pairs"][0]["rule"] == "clean_room_only"
    assert audit_licenses({"a": "Apache-2.0", "b": "GPL-2.0"})["pairs"][0]["status"] == "red"
    assert audit_licenses({"a": "Apache-2.0", "b": "GPL-3.0"})["pairs"][0]["status"] == "green"
    assert audit_licenses({"a": "MPL-2.0", "b": "MIT"})["pairs"][0]["status"] == "yellow"
    assert audit_licenses({"a": "UNKNOWN", "b": "MIT"})["pairs"][0]["rule"] == "unknown"

    # Directional target compatibility
    assert repo_license_status("MIT", "GPL-3.0")[0] == "green"
    assert repo_license_status("Apache-2.0", "GPL-3.0")[0] == "green"
    assert repo_license_status("Apache-2.0", "GPL-2.0")[:2] == ("red", "clean_room_only")
    assert repo_license_status("GPL-3.0", "MIT")[:2] == ("red", "clean_room_only")
    assert repo_license_status("GPL-3.0", "AGPL-3.0")[0] == "green"
    assert repo_license_status("AGPL-3.0", "GPL-3.0")[:2] == ("red", "clean_room_only")
    assert (
        audit_licenses({"a": "MIT", "b": "Apache-2.0"}, target_license="GPL-3.0")["overall_status"]
        == "green"
    )
    assert (
        audit_licenses({"a": "MIT", "b": "Apache-2.0"}, target_license="GPL-3.0")[
            "recommended_target_license"
        ]
        == "GPL-3.0"
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://github.com/owner/repo", ("owner", "repo")),
        ("https://github.com/owner/repo.git", ("owner", "repo")),
        ("https://github.com/owner/repo/tree/main/src", ("owner", "repo")),
        ("owner/repo", ("owner", "repo")),
        ("github.com/owner/repo", ("owner", "repo")),
    ],
)
def test_parse_repo_ref(value, expected):
    assert parse_repo_ref(value) == expected


@pytest.mark.parametrize(
    "value",
    ["", "owner", "owner/a/b", "https://gitlab.com/a/b", "a bad/repo"],
)
def test_parse_repo_ref_rejects_invalid(value):
    with pytest.raises(ValueError):
        parse_repo_ref(value)


def test_select_key_files_filters_and_prioritizes():
    paths = [
        "README.md",
        "package.json",
        "src/core/engine.py",
        "cli.py",
        "z.py",
        "node_modules/x.js",
        "dist/bundle.js",
        "foo.png",
        "uv.lock",
        "tests/data.snap",
    ]
    selected = select_key_files(paths, 4)
    assert selected[:2] == ["README.md", "package.json"]
    assert "node_modules/x.js" not in selected
    assert "foo.png" not in selected and "uv.lock" not in selected


def _mock_transport(captured_headers: list[dict[str, str]] | None = None, issues_status: int = 200):
    def handler(request: httpx.Request) -> httpx.Response:
        if captured_headers is not None:
            captured_headers.append(dict(request.headers))
        path = request.url.path
        if path == "/repos/acme/demo":
            return httpx.Response(
                200,
                json={
                    "full_name": "acme/demo",
                    "html_url": "https://github.com/acme/demo",
                    "description": "demo",
                    "stargazers_count": 3,
                    "forks_count": 1,
                    "default_branch": "main",
                    "language": "Python",
                    "license": {"spdx_id": "MIT"},
                    "pushed_at": "2026-01-01T00:00:00Z",
                    "topics": ["demo"],
                    "archived": True,
                },
            )
        if path == "/repos/acme/demo/git/trees/main":
            return httpx.Response(
                200,
                json={
                    "truncated": False,
                    "tree": [
                        {"path": "README.md", "type": "blob"},
                        {"path": "src/main.py", "type": "blob"},
                        {"path": "node_modules/pkg/index.js", "type": "blob"},
                        {"path": "assets/logo.png", "type": "blob"},
                    ],
                },
            )
        if path.startswith("/repos/acme/demo/contents/"):
            text = "R" * 2000 if path.endswith("README.md") else "print('x')" * 300
            return httpx.Response(
                200,
                json={"type": "file", "content": base64.b64encode(text.encode()).decode()},
            )
        if path == "/repos/acme/demo/issues":
            if issues_status == 410:
                return httpx.Response(410, json={"message": "Issues has been disabled"})
            return httpx.Response(
                200,
                json=[
                    {
                        "number": 1,
                        "title": "PR",
                        "state": "open",
                        "comments": 99,
                        "pull_request": {"url": "x"},
                        "labels": [],
                        "body": "pr",
                    },
                    {
                        "number": 2,
                        "title": "Bug",
                        "state": "open",
                        "comments": 4,
                        "reactions": {"+1": 2},
                        "labels": [{"name": "bug"}],
                        "html_url": "https://github.com/acme/demo/issues/2",
                        "body": "B" * 500,
                    },
                ],
            )
        return httpx.Response(404, json={"message": "not found"})

    return httpx.MockTransport(handler)


@pytest.mark.asyncio
async def test_collect_archived_pr_filter_tree_budget_and_headers(monkeypatch):
    real_client = httpx.AsyncClient
    captured_headers: list[dict[str, str]] = []
    transport = _mock_transport(captured_headers=captured_headers)
    monkeypatch.setattr(
        "repograft.collector.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    repos = await collect_repos(["acme/demo"], max_files=2, max_chars_per_repo=120)
    repo = repos[0]
    assert repo.archived is True
    assert repo.tree_paths == ["README.md", "src/main.py"]
    assert len(repo.issues) == 1 and repo.issues[0].number == 2
    assert len(repo.issues[0].body_excerpt) == 400
    assert sum(len(f.content) for f in repo.files) <= 120
    assert any(f.truncated for f in repo.files)
    assert captured_headers[0].get("x-github-api-version") == API_VERSION

    payload = repo.to_prompt_payload()
    assert payload["meta"]["archived"] is True
    assert payload["tree_paths"] == ["README.md", "src/main.py"]
    assert len(payload["files"]) == len(repo.files)
    assert len(payload["issues"]) == 1


@pytest.mark.asyncio
async def test_collect_tiny_budget_and_disabled_issues(monkeypatch):
    real_client = httpx.AsyncClient
    transport = _mock_transport(issues_status=410)
    monkeypatch.setattr(
        "repograft.collector.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=transport, **kwargs),
    )
    repos = await collect_repos(["acme/demo"], max_files=2, max_chars_per_repo=10)
    assert repos[0].issues == []
    assert sum(len(f.content) for f in repos[0].files) <= 10

    repos_zero = await collect_repos(["acme/demo"], max_files=2, max_chars_per_repo=0)
    assert repos_zero[0].files == []


@pytest.mark.asyncio
async def test_rate_limit_exception(monkeypatch):
    real_client = httpx.AsyncClient

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            403,
            headers={"x-ratelimit-reset": "1893456000"},
            json={"message": "rate limit"},
        )

    monkeypatch.setattr(
        "repograft.collector.httpx.AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    with pytest.raises(RateLimitError, match="GITHUB_TOKEN"):
        await collect_repos(["acme/demo"])
