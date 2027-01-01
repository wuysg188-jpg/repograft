"""Async GitHub REST collector used by RepoGraft."""

from __future__ import annotations

import asyncio
import base64
import binascii
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote

import httpx

API_VERSION = "2026-03-10"
API_ROOT = "https://api.github.com"
MAX_TREE_PATHS_EXPORT = 200
_EXCLUDED_PARTS = {"node_modules", ".git", "dist", "build", "__pycache__", ".venv", "venv", ".agents"}
_BINARY_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".bmp",
    ".tif",
    ".tiff",
    ".pdf",
    ".zip",
    ".gz",
    ".tar",
    ".7z",
    ".exe",
    ".dll",
    ".so",
    ".dylib",
    ".woff",
    ".woff2",
    ".ttf",
    ".mp3",
    ".mp4",
    ".mov",
}
_LOCK_NAMES = {
    "package-lock.json",
    "npm-shrinkwrap.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "poetry.lock",
    "uv.lock",
    "cargo.lock",
    "go.sum",
    "composer.lock",
    "gemfile.lock",
}


class CollectorError(RuntimeError):
    """Base class for collection failures."""


class RateLimitError(CollectorError):
    """GitHub rejected a request because of rate limiting."""


class NotFoundError(CollectorError):
    """Requested repository or endpoint was not found."""


class GoneError(CollectorError):
    """Requested GitHub feature or resource is disabled (HTTP 410)."""


@dataclass(slots=True)
class CollectedFile:
    path: str
    content: str
    truncated: bool = False


@dataclass(slots=True)
class CollectedIssue:
    number: int
    title: str
    state: str
    comments: int
    reactions_plus_one: int
    labels: list[str]
    url: str
    body_excerpt: str


@dataclass(slots=True)
class CollectedRepo:
    full_name: str
    url: str
    description: str | None
    stars: int
    forks: int
    default_branch: str
    language: str | None
    license_spdx: str
    last_pushed: str | None
    topics: list[str]
    archived: bool
    files: list[CollectedFile] = field(default_factory=list)
    issues: list[CollectedIssue] = field(default_factory=list)
    tree_truncated: bool = False
    tree_paths: list[str] = field(default_factory=list)

    def to_prompt_payload(self) -> dict[str, Any]:
        """Serialize collected repo data for Stage 1 LLM prompts."""
        return {
            "meta": {
                "full_name": self.full_name,
                "url": self.url,
                "description": self.description,
                "stars": self.stars,
                "forks": self.forks,
                "default_branch": self.default_branch,
                "language": self.language,
                "license_spdx": self.license_spdx,
                "last_pushed": self.last_pushed,
                "topics": self.topics,
                "archived": self.archived,
                "tree_truncated": self.tree_truncated,
            },
            "tree_paths": self.tree_paths,
            "files": [
                {
                    "path": f.path,
                    "truncated": f.truncated,
                    "content": f.content,
                }
                for f in self.files
            ],
            "issues": [
                {
                    "number": i.number,
                    "title": i.title,
                    "state": i.state,
                    "comments": i.comments,
                    "reactions_plus_one": i.reactions_plus_one,
                    "labels": i.labels,
                    "url": i.url,
                    "body_excerpt": i.body_excerpt,
                }
                for i in self.issues
            ],
        }


def parse_repo_ref(ref: str) -> tuple[str, str]:
    if not isinstance(ref, str) or not ref.strip():
        raise ValueError("仓库引用不能为空，格式应为 owner/repo 或 https://github.com/owner/repo")
    value = ref.strip()
    if value.startswith(("http://", "https://")):
        match = re.match(r"^https?://github\.com/([^/]+/[^/#?]+)(?:/.*)?$", value, re.I)
        if not match:
            raise ValueError(f"无法解析 GitHub 仓库引用: {ref!r}")
        value = match.group(1)
    elif value.lower().startswith("github.com/"):
        value = value.split("/", 1)[1]
    value = value.split("?", 1)[0].split("#", 1)[0].strip("/")
    parts = value.split("/")
    if len(parts) != 2 or not all(parts) or any(p in {".", ".."} for p in parts):
        raise ValueError(f"无法解析 GitHub 仓库引用: {ref!r}")
    owner, repo = parts
    if repo.lower().endswith(".git"):
        repo = repo[:-4]
    if repo in {".", ".."}:
        raise ValueError(f"无法解析 GitHub 仓库引用: {ref!r}")
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", repo):
        raise ValueError(f"GitHub owner/repo 含非法字符: {ref!r}")
    return owner, repo


def _is_excluded(path: str) -> bool:
    parts = [p for p in PurePosixPath(path).parts if p not in {".", ""}]
    name = parts[-1].lower() if parts else ""
    if (
        any(part in _EXCLUDED_PARTS for part in parts)
        or name in _LOCK_NAMES
        or name.endswith((".lock", ".snap", ".snapshot"))
    ):
        return True
    return PurePosixPath(path).suffix.lower() in _BINARY_EXTENSIONS


def select_key_files(tree_paths: list[str], max_files: int = 12) -> list[str]:
    if max_files <= 0:
        return []
    candidates = {p.replace("\\", "/").strip("/") for p in tree_paths if p and not _is_excluded(p)}

    def score(path: str) -> tuple[int, int, str]:
        lower, name = path.lower(), PurePosixPath(path).name.lower()
        points = 0
        if name in {"readme", "readme.md", "readme.rst", "readme.txt"}:
            points += 2400 if len(PurePosixPath(path).parts) == 1 else -500
        if name in {"pyproject.toml", "package.json", "cargo.toml", "go.mod"}:
            points += 1800
        if name in {"cli.py", "main.py", "__init__.py", "index.ts", "index.js", "app.py"}:
            points += 1500
        parts = PurePosixPath(path).parts
        if set(parts[:-1]) & {"src", "core", "engine", "agent", "lib"}:
            points += 700
        if any(part.lower() in {"tests", "test", "fixtures", "examples", "example", "website", "docs", "doc"} for part in parts[:-1]):
            points -= 1200
        if lower.endswith(
            (
                ".py",
                ".ts",
                ".tsx",
                ".js",
                ".jsx",
                ".rs",
                ".go",
                ".java",
                ".cs",
                ".cpp",
                ".c",
                ".h",
                ".md",
                ".toml",
                ".yaml",
                ".yml",
                ".json",
            )
        ):
            points += 100
        return (-points, len(PurePosixPath(path).parts), path)

    ordered = sorted(candidates, key=score)
    # Reserve slots for root documentation and manifests when present.
    required = [p for p in ordered if len(PurePosixPath(p).parts) == 1 and (
        PurePosixPath(p).name.lower() in {"readme", "readme.md", "readme.rst", "readme.txt"}
        or PurePosixPath(p).name.lower() in {"pyproject.toml", "package.json", "cargo.toml", "go.mod"}
    )]
    ordered = required + [p for p in ordered if p not in required]
    # Keep exactly one README (translations and subdirectory READMEs are noise).
    selected: list[str] = []
    for path in ordered:
        name = PurePosixPath(path).name.lower()
        if name.startswith("readme") and any(
            PurePosixPath(p).name.lower().startswith("readme") for p in selected
        ):
            continue
        selected.append(path)
        if len(selected) >= max_files:
            break
    return selected


def _headers(token: str | None) -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "User-Agent": "RepoGraft/0.1.3",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


class _GitHubClient:
    def __init__(self, client: httpx.AsyncClient, semaphore: asyncio.Semaphore):
        self.client, self.semaphore = client, semaphore

    async def get(self, path: str, **params: Any) -> Any:
        url = path if path.startswith("http") else f"{API_ROOT}{path}"
        for attempt in range(3):
            try:
                async with self.semaphore:
                    response = await self.client.get(url, params=params or None)
            except httpx.TimeoutException as exc:
                if attempt < 2:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                raise CollectorError(f"GitHub 请求超时: {url}") from exc
            except httpx.RequestError as exc:
                if attempt < 2:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                raise CollectorError(f"GitHub 网络请求失败: {exc}") from exc
            if response.status_code == 301:
                raise CollectorError(f"GitHub 资源已改名或转移（HTTP 301），请使用新仓库地址: {url}")
            if response.status_code in {429, 500, 502, 503, 504} or (
                response.status_code == 403 and "secondary rate limit" in response.text.lower()
            ):
                if attempt < 2:
                    retry_after = response.headers.get("retry-after")
                    delay = float(retry_after) if retry_after and retry_after.isdigit() else 0.5 * (2**attempt)
                    await asyncio.sleep(min(delay, 30))
                    continue
            break
        if response.status_code == 403:
            body = response.text.lower()
            if "rate limit" not in body and "abuse" not in body and "secondary" not in body:
                raise CollectorError(f"GitHub 拒绝访问（HTTP 403），可能是仓库权限或组织策略限制: {url}")
            reset = response.headers.get("x-ratelimit-reset")
            retry_after = response.headers.get("retry-after")
            detail = (
                datetime.fromtimestamp(int(reset), tz=timezone.utc).isoformat()
                if reset and reset.isdigit()
                else "未知"
            )
            wait = f"Retry-After={retry_after}s" if retry_after else f"重置时间: {detail}"
            raise RateLimitError(f"GitHub API 限流（HTTP 403），{wait}。请设置免费 GITHUB_TOKEN 或等待后重试。")
        if response.status_code == 429:
            raise RateLimitError("GitHub API 返回 429，已重试 3 次仍受限。请等待后重试，或设置免费 GITHUB_TOKEN。")
        if response.status_code == 404:
            raise NotFoundError(f"GitHub 资源不存在或无权限访问: {url}")
        if response.status_code == 410:
            raise GoneError(f"GitHub 资源已禁用或已移除（HTTP 410）: {url}")
        if response.is_error:
            raise CollectorError(
                f"GitHub API 返回 HTTP {response.status_code}: {response.text[:300]}"
            )
        try:
            return response.json()
        except ValueError as exc:
            raise CollectorError(f"GitHub 返回了无效 JSON: {url}") from exc


async def _content(client: _GitHubClient, full_name: str, path: str, branch: str) -> str | None:
    try:
        data = await client.get(f"/repos/{full_name}/contents/{quote(path, safe='/')}", ref=branch)
    except NotFoundError:
        return None
    if isinstance(data, list) or data.get("type") != "file":
        return None
    try:
        return base64.b64decode(
            data.get("content", "").replace("\n", ""), validate=False
        ).decode("utf-8", errors="replace")
    except (binascii.Error, ValueError):
        return None


async def _collect_one(
    github: _GitHubClient, owner: str, repo: str, max_files: int, budget: int
) -> CollectedRepo:
    meta = await github.get(f"/repos/{owner}/{repo}")
    full_name = meta.get("full_name") or f"{owner}/{repo}"
    lic = meta.get("license") or {}
    result = CollectedRepo(
        full_name,
        meta.get("html_url", f"https://github.com/{full_name}"),
        meta.get("description"),
        int(meta.get("stargazers_count", 0)),
        int(meta.get("forks_count", 0)),
        meta.get("default_branch") or "main",
        meta.get("language"),
        lic.get("spdx_id") or "UNKNOWN",
        meta.get("pushed_at"),
        list(meta.get("topics") or []),
        bool(meta.get("archived", False)),
    )
    tree = await github.get(
        f"/repos/{full_name}/git/trees/{quote(result.default_branch, safe='')}",
        recursive="1",
    )
    result.tree_truncated = bool(tree.get("truncated", False))
    paths = [x.get("path", "") for x in tree.get("tree", []) if x.get("type") == "blob"]
    clean_paths = sorted(
        {p.replace("\\", "/").strip("/") for p in paths if p and not _is_excluded(p)}
    )
    result.tree_paths = sorted(
        clean_paths, key=lambda p: (len(PurePosixPath(p).parts), p)
    )[:MAX_TREE_PATHS_EXPORT]

    selected = select_key_files(clean_paths, max_files)
    readme = next(
        (
            p
            for p in clean_paths
            if len(PurePosixPath(p).parts) == 1
            and PurePosixPath(p).name.lower() in {"readme", "readme.md", "readme.rst", "readme.txt"}
        ),
        None,
    )
    if readme and readme not in selected and max_files:
        selected = [readme] + selected[: max_files - 1]
    selected = list(dict.fromkeys(selected))[:max_files]

    fetched = await asyncio.gather(
        *[_content(github, full_name, p, result.default_branch) for p in selected]
    )
    raw = [(p, text) for p, text in zip(selected, fetched) if text is not None]
    if raw and budget > 0:
        weights = [2 if PurePosixPath(p).name.lower().startswith("readme") else 1 for p, _ in raw]
        total_weight = sum(weights)
        remaining, files = budget, []
        for index, ((path, text), weight) in enumerate(zip(raw, weights)):
            if remaining <= 0:
                break
            limit = (
                remaining
                if index == len(raw) - 1
                else min(len(text), max(0, budget * weight // total_weight))
            )
            if limit <= 0:
                continue
            truncated = len(text) > limit
            marker = "\n[TRUNCATED]" if truncated else ""
            body_limit = max(0, limit - len(marker))
            content = (text[:body_limit] + marker)[:limit]
            remaining -= len(content)
            files.append(CollectedFile(path, content, truncated))
        result.files = files

    try:
        issue_data = await github.get(
            f"/repos/{full_name}/issues",
            state="all",
            sort="comments",
            direction="desc",
            per_page=100,
        )
    except GoneError:
        result.issues = []
    else:
        issues = [i for i in issue_data if not i.get("pull_request")]
        issues.sort(
            key=lambda i: (
                int(i.get("comments", 0)) + int((i.get("reactions") or {}).get("+1", 0)),
                int(i.get("comments", 0)),
                int((i.get("reactions") or {}).get("+1", 0)),
            ),
            reverse=True,
        )
        result.issues = [
            CollectedIssue(
                int(i.get("number", 0)),
                i.get("title", ""),
                i.get("state", ""),
                int(i.get("comments", 0)),
                int((i.get("reactions") or {}).get("+1", 0)),
                [
                    str(label.get("name", label)) if isinstance(label, dict) else str(label)
                    for label in i.get("labels", [])
                ],
                i.get("html_url", ""),
                (i.get("body") or "")[:400],
            )
            for i in issues[:15]
        ]
    return result


async def collect_repos(
    repo_refs: list[str],
    token: str | None = None,
    max_files: int = 12,
    max_chars_per_repo: int = 36000,
) -> list[CollectedRepo]:
    # Low-level collector also serves single-repository unit/integration callers.
    # Public engine/CLI workflows enforce the product-level 2–6 contract.
    if not repo_refs:
        return []
    if max_files < 0 or max_chars_per_repo < 0:
        raise ValueError("max_files 和 max_chars_per_repo 必须为非负整数")
    token = token or os.getenv("GITHUB_TOKEN")
    parsed = [parse_repo_ref(ref) for ref in repo_refs]
    normalized = [f"{o}/{r}".lower() for o, r in parsed]
    if len(set(normalized)) != len(normalized):
        raise ValueError("仓库列表包含重复项（大小写不敏感）")
    semaphore = asyncio.Semaphore(min(8, max(1, len(parsed))))
    async with httpx.AsyncClient(headers=_headers(token), timeout=httpx.Timeout(30.0), follow_redirects=True) as http_client:
        github = _GitHubClient(http_client, semaphore)
        return await asyncio.gather(
            *[
                _collect_one(github, owner, repo, max_files, max_chars_per_repo)
                for owner, repo in parsed
            ]
        )
