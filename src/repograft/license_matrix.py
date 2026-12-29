"""Deterministic SPDX license compatibility auditing."""

from __future__ import annotations

from itertools import combinations
from typing import Literal

Status = Literal["green", "yellow", "red"]

CANONICAL_LICENSES: dict[str, str] = {
    "MIT": "MIT",
    "APACHE-2.0": "Apache-2.0",
    "BSD-2-CLAUSE": "BSD-2-Clause",
    "BSD-3-CLAUSE": "BSD-3-Clause",
    "ISC": "ISC",
    "UNLICENSE": "Unlicense",
    "MPL-2.0": "MPL-2.0",
    "LGPL-2.1": "LGPL-2.1",
    "LGPL-3.0": "LGPL-3.0",
    "GPL-2.0": "GPL-2.0",
    "GPL-3.0": "GPL-3.0",
    "AGPL-3.0": "AGPL-3.0",
    "NOASSERTION": "NOASSERTION",
    "UNKNOWN": "UNKNOWN",
}

SUPPORTED_LICENSES = set(CANONICAL_LICENSES.values())

_ALIASES: dict[str, str] = {
    "MIT LICENSE": "MIT",
    "MIT-0": "MIT",
    "APACHE 2": "APACHE-2.0",
    "APACHE 2.0": "APACHE-2.0",
    "APACHE-2": "APACHE-2.0",
    "APACHE LICENSE 2.0": "APACHE-2.0",
    "BSD2": "BSD-2-CLAUSE",
    "BSD-2": "BSD-2-CLAUSE",
    "BSD 2-CLAUSE": "BSD-2-CLAUSE",
    "BSD3": "BSD-3-CLAUSE",
    "BSD-3": "BSD-3-CLAUSE",
    "BSD 3-CLAUSE": "BSD-3-CLAUSE",
    "ISC LICENSE": "ISC",
    "THE UNLICENSE": "UNLICENSE",
    "MPL 2.0": "MPL-2.0",
    "MPL2": "MPL-2.0",
    "MOZILLA PUBLIC LICENSE 2.0": "MPL-2.0",
    "LGPL 2.1": "LGPL-2.1",
    "LGPL-2.1-ONLY": "LGPL-2.1",
    "LGPL-2.1-OR-LATER": "LGPL-2.1",
    "LGPL 3": "LGPL-3.0",
    "LGPL 3.0": "LGPL-3.0",
    "LGPL-3.0-ONLY": "LGPL-3.0",
    "LGPL-3.0-OR-LATER": "LGPL-3.0",
    "GPL 2": "GPL-2.0",
    "GPL 2.0": "GPL-2.0",
    "GPL-2": "GPL-2.0",
    "GPL-2.0-ONLY": "GPL-2.0",
    "GPL-2.0-OR-LATER": "GPL-2.0",
    "GPL 3": "GPL-3.0",
    "GPL 3.0": "GPL-3.0",
    "GPL-3": "GPL-3.0",
    "GPL-3.0-ONLY": "GPL-3.0",
    "GPL-3.0-OR-LATER": "GPL-3.0",
    "AGPL 3": "AGPL-3.0",
    "AGPL 3.0": "AGPL-3.0",
    "AGPL-3.0-ONLY": "AGPL-3.0",
    "AGPL-3.0-OR-LATER": "AGPL-3.0",
    "NONE": "UNKNOWN",
    "NO ASSERTION": "NOASSERTION",
    "NOASSERTION": "NOASSERTION",
    "UNKNOWN": "UNKNOWN",
}


def normalize_spdx(value: str | None) -> str:
    """Normalize a raw SPDX identifier or common alias to canonical SPDX casing."""
    if value is None:
        return "UNKNOWN"
    key = (
        " ".join(str(value).strip().upper().replace("_", "-").split())
        .replace("\u2013", "-")
        .replace("\u2014", "-")
    )
    if key in _ALIASES:
        return CANONICAL_LICENSES[_ALIASES[key]]
    if key.endswith("-ONLY"):
        key = key[:-5]
    elif key.endswith("-OR-LATER"):
        key = key[:-9]
    return CANONICAL_LICENSES.get(key, "UNKNOWN")


def _kind(lic: str) -> str:
    if lic in {"UNKNOWN", "NOASSERTION"}:
        return "unknown"
    if lic in {"GPL-2.0", "GPL-3.0", "AGPL-3.0"}:
        return "strong"
    if lic in {"MPL-2.0", "LGPL-2.1", "LGPL-3.0"}:
        return "weak"
    return "permissive"


def _pair_rule(a: str, b: str) -> tuple[Status, str, str]:
    ka, kb = _kind(a), _kind(b)
    if "unknown" in {ka, kb}:
        return "yellow", "unknown", "先确认 SPDX 许可证和版权归属，再决定是否合并或重新实现。"
    if ka == kb == "permissive":
        advice = (
            "保留原许可证、版权声明及 Apache-2.0 的 NOTICE（如适用）。"
            if "Apache-2.0" in {a, b}
            else "保留各仓库的版权和许可证声明。"
        )
        return "green", "direct_compatible", advice
    if ka == kb == "strong":
        if a == b or {a, b} == {"GPL-3.0", "AGPL-3.0"}:
            return "green", "direct_compatible", "按兼容的 copyleft 条款发布，并保留完整版权与许可证文本。"
        return (
            "red",
            "clean_room_only",
            "许可证版本或 AGPL/GPL 义务冲突，禁止直接合并源码，只可洁净室重写并重新审计。",
        )
    if {a, b} == {"Apache-2.0", "GPL-3.0"}:
        return (
            "green",
            "direct_compatible",
            "Apache-2.0 与 GPL-3.0 可兼容组合，发布时仍须履行 GPL-3.0 的完整 copyleft 义务。",
        )
    if {a, b} == {"Apache-2.0", "GPL-2.0"}:
        return (
            "red",
            "clean_room_only",
            "Apache-2.0 与 GPL-2.0 不兼容，禁止直接合并源码，仅可洁净室借鉴架构思路。",
        )
    if ka == "strong" or kb == "strong":
        return "red", "clean_room_only", "强传染协议不能直接并入宽松目标，只可洁净室重写并重新审计。"
    if ka == "weak" or kb == "weak":
        return (
            "yellow",
            "attribution_required",
            "保留版权和许可证，按 MPL/LGPL 的文件或库边界义务提供修改源码及链接。",
        )
    return "yellow", "attribution_required", "保留全部版权、许可证和 NOTICE 文件，并在发布前复核组合条款。"


def _target_rule(source_lic: str, target_lic: str) -> tuple[Status, str, str]:
    """Directional compatibility check: can ``source_lic`` code be grafted into ``target_lic``?"""
    ks, kt = _kind(source_lic), _kind(target_lic)
    if "unknown" in {ks, kt}:
        return "yellow", "unknown", "源仓库或目标协议未明确，请先核实 SPDX 许可证和版权归属。"
    if source_lic == target_lic:
        advice = (
            "同协议直接兼容，保留原版权声明及 NOTICE（如适用）。"
            if source_lic == "Apache-2.0"
            else f"同为 {source_lic}，直接兼容，保留原版权与许可证声明即可。"
        )
        return "green", "direct_compatible", advice
    if kt == "permissive":
        if ks == "permissive":
            advice = (
                "宽松协议互通，保留原版权声明及 Apache-2.0 的 NOTICE（如适用）。"
                if "Apache-2.0" in {source_lic, target_lic}
                else "宽松协议互通，保留各仓库版权和许可证声明即可。"
            )
            return "green", "direct_compatible", advice
        if ks == "weak":
            return (
                "yellow",
                "attribution_required",
                f"{source_lic} 含文件/库级弱传染义务，并入 {target_lic} 时须保留边界并提供修改源码。",
            )
        return (
            "red",
            "clean_room_only",
            f"强传染协议 {source_lic} 不可直接合入宽松目标协议 {target_lic}，仅可借鉴设计思路做洁净室重写。",
        )
    if kt == "weak":
        if ks == "permissive":
            return "green", "direct_compatible", f"{source_lic} 可合入 {target_lic}，保留原版权声明。"
        if ks == "weak":
            return (
                "yellow",
                "attribution_required",
                f"{source_lic} 与 {target_lic} 组合须保留各自文件/库边界义务与版权声明。",
            )
        return (
            "red",
            "clean_room_only",
            f"强传染协议 {source_lic} 不可直接并入 {target_lic}，仅可借鉴设计思路做洁净室重写。",
        )
    # kt == "strong"
    if ks == "permissive":
        if source_lic == "Apache-2.0" and target_lic == "GPL-2.0":
            return (
                "red",
                "clean_room_only",
                "Apache-2.0 与 GPL-2.0 不兼容，禁止直接合并源码，仅可洁净室借鉴架构思路。",
            )
        advice = (
            f"宽松协议 {source_lic} 可并入 {target_lic}，发布时须保留原声明/NOTICE 并履行 {target_lic} 义务。"
            if source_lic == "Apache-2.0"
            else f"宽松协议 {source_lic} 可并入 {target_lic}，发布时须保留原版权声明并履行 {target_lic} 义务。"
        )
        return "green", "direct_compatible", advice
    if ks == "weak":
        return (
            "yellow",
            "attribution_required",
            f"{source_lic} 并入 {target_lic} 前须确认版本兼容性（-or-later / 文件边界条款）并保留声明。",
        )
    # Both strong
    if source_lic == "GPL-3.0" and target_lic == "AGPL-3.0":
        return (
            "green",
            "direct_compatible",
            "GPL-3.0 代码可按第 13 条组合进 AGPL-3.0，发布时须履行 AGPL-3.0 网络披露义务。",
        )
    return (
        "red",
        "clean_room_only",
        f"{source_lic} 与目标 {target_lic} 存在单向/版本传染冲突，仅可洁净室重写并重新审计。",
    )


def repo_license_status(repo_lic: str | None, target_license: str = "MIT") -> tuple[Status, str, str]:
    """Check whether a single repository's license is compatible with ``target_license``."""
    return _target_rule(normalize_spdx(repo_lic), normalize_spdx(target_license))


def audit_licenses(repo_licenses: dict[str, str], target_license: str = "MIT", output_language: str = "zh") -> dict:
    """Audit pairwise and target compatibility across repositories."""
    target = normalize_spdx(target_license)
    names = list(repo_licenses)
    canonical = {name: normalize_spdx(value) for name, value in repo_licenses.items()}
    pairs = []
    levels = {"green": 0, "yellow": 1, "red": 2}
    overall = 0
    for a_name, b_name in combinations(names, 2):
        la, lb = canonical[a_name], canonical[b_name]
        status, rule, advice = _pair_rule(la, lb)
        if output_language.strip().lower().startswith("en"):
            advice = {"green": "Compatible combination. Preserve copyright, license text, and applicable NOTICE files.", "yellow": "Review license obligations, copyright notices, and file or library boundary requirements before merging.", "red": "Do not merge source directly. Use clean-room reimplementation and perform a license review."}[status]
        overall = max(overall, levels[status])
        pairs.append(
            {
                "repo_a": a_name,
                "license_a": la,
                "repo_b": b_name,
                "license_b": lb,
                "status": status,
                "rule": rule,
                "advice": advice,
            }
        )
    for lic in canonical.values():
        status, _, _ = _target_rule(lic, target)
        overall = max(overall, levels[status])
    return {
        "recommended_target_license": target,
        "overall_status": {0: "green", 1: "yellow", 2: "red"}[overall],
        "pairs": pairs,
    }
