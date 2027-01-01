import asyncio
import json
import warnings
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from repograft import engine
from repograft.collector import parse_repo_ref, select_key_files
from repograft.engine import assemble_from_draft
from repograft.license_matrix import audit_licenses
from repograft.models import FusionReport
from repograft.renderer import render_html


def _bundle(licenses=("MIT", "MIT")):
    repos=[]
    for i, lic in enumerate(licenses):
        repos.append({"meta":{"full_name":f"acme/r{i}","license_spdx":lic},"files":[{"path":"README.md","content":"x"}],"tree_paths":["README.md"]})
    return {"goal":"test","target_license":"MIT","repos":repos}


def _draft(extra=""):
    return json.dumps({"repos_dissection": [{"full_name":"acme/r0","summary":"ok"},{"full_name":"acme/r1","summary":"ok"}], "comparison_matrix":{"dimensions":[],"rows":[]},"blueprint":{"recommended_base_repo":"greenfield","graft_plan":[]}})


def test_select_key_files_large_tree_keeps_root_readme_manifest_and_sources():
    paths=["README.md","pyproject.toml"]+[f"docs/topic{i}/README.md" for i in range(100)]+["src/main.py","src/core.py","src/extra.py"]
    selected=select_key_files(paths, max_files=5)
    assert "README.md" in selected and "pyproject.toml" in selected
    assert len([p for p in selected if p.lower().endswith("readme.md")]) == 1
    assert len([p for p in selected if p.startswith("src/")]) >= 2


def test_assemble_rejects_missing_evidence_and_reference_files():
    bundle=_bundle()
    with pytest.raises(ValueError, match="evidence_files"):
        assemble_from_draft(bundle, _draft().replace('"summary": "ok"', '"summary":"ok", "strengths":[{"title":"x","evidence_files":["nope.py"]}]'))
    draft=json.loads(_draft()); draft["blueprint"]["graft_plan"]=[{"id":"x","from_repo":"acme/r0","module_name":"x","reference_files":["nope.py"]}]
    with pytest.raises(ValueError, match="reference_files"):
        assemble_from_draft(bundle, json.dumps(draft))


def test_assemble_recomputes_audit_and_mit_into_gpl3_target_is_green():
    bundle=_bundle(("MIT","GPL-3.0")); bundle["target_license"]="GPL-3.0"; bundle["license_audit"]={"overall_status":"red"}
    report=assemble_from_draft(bundle, _draft())
    assert report.license_audit.overall_status != "red"
    assert audit_licenses({"a":"MIT"}, target_license="GPL-3.0")["overall_status"] == "green"


def test_assemble_warns_when_dissection_missing():
    bundle=_bundle(); draft=json.loads(_draft()); draft["repos_dissection"]=draft["repos_dissection"][:1]
    with pytest.warns(UserWarning, match="缺少 dissection"):
        assemble_from_draft(bundle, json.dumps(draft))


def test_report_renders_sampling_boundary_metadata():
    report=assemble_from_draft(_bundle(), _draft())
    html=render_html(report)
    assert "Collected files" in html and "tree truncated" in html


@pytest.mark.parametrize("field", ["evidence_files", "reference_files"])
@pytest.mark.parametrize("online", [False, True])
def test_single_object_paths_checked_after_normalization(field, online, monkeypatch):
    bundle = _bundle()
    draft = json.loads(_draft())
    if field == "evidence_files":
        draft["repos_dissection"][0]["strengths"] = {"title": "x", field: ["ghost.py"]}
    else:
        draft["blueprint"]["graft_plan"] = {"id": "x", "module_name": "x", "from_repo": "acme/r0", field: ["ghost.py"]}
    with pytest.raises(ValueError, match=field + ".*ghost.py"):
        if online:
            repos = [engine._repo_from_bundle_entry(entry) for entry in bundle["repos"]]
            monkeypatch.setattr(engine, "collect_repos", AsyncMock(return_value=repos))
            client = AsyncMock()
            client.complete.side_effect = [json.dumps(x) for x in [*draft["repos_dissection"], draft]]
            asyncio.run(engine.run_analysis([r.full_name for r in repos], "test", client))
        else:
            assemble_from_draft(bundle, json.dumps(draft))


@pytest.mark.parametrize("archived", [False, True])
def test_red_base_and_negated_warning(archived):
    bundle = _bundle(("GPL-3.0", "MIT"))
    bundle["repos"][1]["meta"]["archived"] = archived
    draft = json.loads(_draft())
    draft["blueprint"].update(
        recommended_base_repo="acme/r0",
        graft_plan={"id": "x", "module_name": "x", "from_repo": "acme/r0", "graft_mode": "code_reuse",
                    "license_note": "no clean-room needed, 无需洁净室"},
    )
    bp = assemble_from_draft(bundle, json.dumps(draft)).blueprint
    assert bp.recommended_base_repo == ("greenfield" if archived else "acme/r1")
    assert "确定性修正" in bp.rationale and "冲突" in bp.rationale
    assert bp.graft_plan[0].graft_mode == "design_inspiration"
    assert "[合规强制拦截]" in bp.graft_plan[0].license_note


@pytest.mark.parametrize("license_id", ["UNKNOWN", "MIT AND GPL-3.0-only", "MIT OR Apache-2.0"])
def test_unknown_license_requires_review(license_id):
    draft = json.loads(_draft())
    draft["blueprint"]["graft_plan"] = {"id": "x", "module_name": "x", "from_repo": "acme/r0", "graft_mode": "code_reuse"}
    report = assemble_from_draft(_bundle((license_id, "MIT")), json.dumps(draft))
    graft = report.blueprint.graft_plan[0]
    assert graft.graft_mode == "design_inspiration"
    assert "人工核验" in graft.license_note


@pytest.mark.parametrize("entry", [None, {}, {"meta": {"full_name": " "}}, {"full_name": " ACME/R0 "}])
def test_invalid_repository_records(entry):
    bundle = _bundle()
    bundle["repos"][1] = entry
    with pytest.raises(ValueError, match="object|full_name|duplicate"):
        assemble_from_draft(bundle, _draft())


def test_english_audit_round_trip():
    bundle = _bundle()
    bundle["output_language"] = "en"
    audit = audit_licenses({"acme/r0": "MIT", "acme/r1": "MIT"}, output_language="en")
    bundle["license_audit"] = audit
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        report = assemble_from_draft(bundle, _draft())
    assert report.license_audit.pairs[0].advice == audit["pairs"][0]["advice"]
    assert "Compatible" in report.license_audit.pairs[0].advice


def test_demo_metadata_matches_published_snapshot():
    path = Path(__file__).resolve().parents[1] / "docs/demos/demos/01-repo-intelligence/fusion.json"
    expected = json.loads(path.read_text(encoding="utf-8"))["repos"]
    assert [(r.full_name, r.forks, r.last_pushed) for r in engine.build_sample_demo_report().repos] == [
        (r["full_name"], r["forks"], r["last_pushed"]) for r in expected
    ]


@pytest.mark.parametrize("ref", ["org/...git", "org/..git"])
def test_dot_segments_after_git_suffix(ref):
    with pytest.raises(ValueError):
        parse_repo_ref(ref)
