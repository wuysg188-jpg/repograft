"""Tests for RepoGraft's two-stage prompt templates and JSON extraction."""

from __future__ import annotations

import pytest

from repograft.prompts import (
    build_stage1_messages,
    build_stage2_messages,
    extract_json_object,
)


def test_build_stage1_messages_languages_and_dollar_safety():
    payload = {
        "meta": {"full_name": "acme/demo", "archived": False},
        "tree_paths": ["README.md"],
        "files": [{"path": "README.md", "content": "Cost is $100 and $goal"}],
        "issues": [],
    }
    msgs_zh = build_stage1_messages("Compare $tools", payload, output_language="zh-CN")
    assert len(msgs_zh) == 2
    assert msgs_zh[0]["role"] == "system"
    assert 'output_language="zh"' in msgs_zh[0]["content"]
    assert "Compare $tools" in msgs_zh[1]["content"]
    assert "$100 and $goal" in msgs_zh[1]["content"]

    msgs_en = build_stage1_messages("Build CLI", payload, output_language="en-US")
    assert 'output_language="en"' in msgs_en[0]["content"]

    with pytest.raises(ValueError, match="goal"):
        build_stage1_messages("   ", payload)
    with pytest.raises(ValueError, match="output_language"):
        build_stage1_messages("Build CLI", payload, output_language="fr")


def test_build_stage2_messages_archived_constraints():
    dissected = [
        {"full_name": "acme/old", "archived": True, "pitfalls": []},
        {"full_name": "acme/new", "archived": False, "pitfalls": []},
    ]
    audit = {"recommended_target_license": "MIT", "overall_status": "green", "pairs": []}
    msgs = build_stage2_messages("Pick base", dissected, audit, output_language="zh")
    assert "acme/old" in msgs[1]["content"]
    assert "严禁将其中任何仓库选为 recommended_base_repo" in msgs[1]["content"]
    assert "greenfield" not in msgs[1]["content"].split("严禁")[1] or "全部候选均已归档" not in msgs[1]["content"]

    all_archived = [
        {"full_name": "acme/old1", "archived": True},
        {"full_name": "acme/old2", "meta": {"archived": True}},
    ]
    msgs_all = build_stage2_messages("Pick base", all_archived, audit, output_language="zh")
    assert "全部候选均已归档" in msgs_all[1]["content"]


def test_extract_json_object_variants():
    assert extract_json_object('{"a": 1, "b": "ok"}') == {"a": 1, "b": "ok"}

    # Paired <think> containing draft JSON must be ignored
    with_think = '<think>Maybe {"draft": true}</think>\n```json\n{"real": 42}\n```'
    assert extract_json_object(with_think) == {"real": 42}

    # Unclosed <think> fallback (answer before trailing unclosed think)
    unclosed_before = '{"real": 7}\n<think>unfinished thought'
    assert extract_json_object(unclosed_before) == {"real": 7}

    # Unclosed <think> fallback (answer inside unclosed think)
    unclosed_inside = '<think>reasoning...\n{"real": 9}'
    assert extract_json_object(unclosed_inside) == {"real": 9}

    # Prose wrapping raw JSON with braces in string value
    wrapped = 'Sure! Here is the JSON:\n{"msg": "a {b} c", "n": 2}\nHope that helps.'
    assert extract_json_object(wrapped) == {"msg": "a {b} c", "n": 2}

    # BOM prefix
    assert extract_json_object('\ufeff{"bom": true}') == {"bom": True}

    # Pure JSON containing literal <think> inside a string value must not be truncated
    literal_think = '{"nested": {"x": 1}, "note": "strip <think> blocks safely", "tail": true}'
    assert extract_json_object(literal_think) == {
        "nested": {"x": 1},
        "note": "strip <think> blocks safely",
        "tail": True,
    }


def test_extract_json_object_errors():
    with pytest.raises(ValueError, match="空字符串"):
        extract_json_object("   ")
    with pytest.raises(ValueError, match="首个候选解析失败"):
        extract_json_object('{"broken": 1,}')
    with pytest.raises(ValueError, match="未找到任何配平"):
        extract_json_object("just plain text without json")
    with pytest.raises(TypeError):
        extract_json_object(123)  # type: ignore[arg-type]
