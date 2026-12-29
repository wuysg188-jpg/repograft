import json
import pytest

from repograft.collector import select_key_files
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
