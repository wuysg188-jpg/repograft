"""Pydantic v2 data contracts for RepoGraft's FusionReport schema."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ReuseDifficulty = Literal["easy", "medium", "hard"]
PitfallSource = Literal["issue", "code", "architecture"]
Severity = Literal["high", "medium", "low"]
LicenseStatus = Literal["green", "yellow", "red"]
LicenseRule = Literal["direct_compatible", "attribution_required", "clean_room_only", "unknown"]
GraftMode = Literal["code_reuse", "design_inspiration", "dependency"]


def _coerce_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def _coerce_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


class _LenientModel(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class ReportMeta(_LenientModel):
    tool: str = "RepoGraft"
    version: str = "0.1.3"
    generated_at: str
    goal: str
    model_used: str


class StrengthItem(_LenientModel):
    title: str
    dimension: str = ""
    why_good: str = ""
    evidence_files: list[str] = Field(default_factory=list)
    reuse_difficulty: ReuseDifficulty = "medium"

    @field_validator("evidence_files", mode="before")
    @classmethod
    def _v_files(cls, value: Any) -> list[str]:
        return [str(x) for x in _coerce_list(value) if x]

    @field_validator("reuse_difficulty", mode="before")
    @classmethod
    def _v_diff(cls, value: Any) -> str:
        s = _coerce_str(value).strip().lower()
        mapping = {
            "easy": "easy",
            "low": "easy",
            "simple": "easy",
            "medium": "medium",
            "moderate": "medium",
            "med": "medium",
            "hard": "hard",
            "high": "hard",
            "complex": "hard",
        }
        return mapping.get(s, "medium")


class PitfallItem(_LenientModel):
    title: str
    source: PitfallSource = "code"
    evidence: str = ""
    severity: Severity = "medium"

    @field_validator("source", mode="before")
    @classmethod
    def _v_source(cls, value: Any) -> str:
        s = _coerce_str(value).strip().lower()
        if s in {"issue", "issues"}:
            return "issue"
        if s in {"architecture", "arch", "design"}:
            return "architecture"
        return "code"

    @field_validator("severity", mode="before")
    @classmethod
    def _v_severity(cls, value: Any) -> str:
        s = _coerce_str(value).strip().lower()
        mapping = {
            "high": "high",
            "critical": "high",
            "severe": "high",
            "medium": "medium",
            "moderate": "medium",
            "med": "medium",
            "low": "low",
            "info": "low",
            "minor": "low",
        }
        return mapping.get(s, "medium")


class Stage1Dissection(_LenientModel):
    full_name: str
    summary: str = ""
    architecture_style: str = ""
    strengths: list[StrengthItem] = Field(default_factory=list)
    pitfalls: list[PitfallItem] = Field(default_factory=list)

    @field_validator("strengths", "pitfalls", mode="before")
    @classmethod
    def _v_lists(cls, value: Any) -> list[Any]:
        return _coerce_list(value)


class RepoReport(_LenientModel):
    full_name: str
    url: str
    stars: int = 0
    forks: int = 0
    language: str | None = None
    license_spdx: str = "UNKNOWN"
    last_pushed: str | None = None
    archived: bool = False
    summary: str = ""
    architecture_style: str = ""
    strengths: list[StrengthItem] = Field(default_factory=list)
    pitfalls: list[PitfallItem] = Field(default_factory=list)
    collected_file_count: int = 0
    tree_truncated: bool = False


class LicensePair(_LenientModel):
    repo_a: str
    license_a: str
    repo_b: str
    license_b: str
    status: LicenseStatus
    rule: LicenseRule
    advice: str = ""


class LicenseAudit(_LenientModel):
    recommended_target_license: str = "MIT"
    overall_status: LicenseStatus = "yellow"
    pairs: list[LicensePair] = Field(default_factory=list)

    @field_validator("pairs", mode="before")
    @classmethod
    def _v_pairs(cls, value: Any) -> list[Any]:
        return _coerce_list(value)


class MatrixRow(_LenientModel):
    dimension: str
    winner: str = ""
    scores: dict[str, int] = Field(default_factory=dict)
    notes: dict[str, str] = Field(default_factory=dict)

    @field_validator("scores", mode="before")
    @classmethod
    def _v_scores(cls, value: Any) -> dict[str, int]:
        if not isinstance(value, dict):
            return {}
        out: dict[str, int] = {}
        for k, v in value.items():
            try:
                num = round(float(v))
            except (TypeError, ValueError):
                num = 0
            out[str(k)] = max(0, min(10, int(num)))
        return out

    @field_validator("notes", mode="before")
    @classmethod
    def _v_notes(cls, value: Any) -> dict[str, str]:
        if not isinstance(value, dict):
            return {}
        return {str(k): _coerce_str(v) for k, v in value.items()}


class ComparisonMatrix(_LenientModel):
    dimensions: list[str] = Field(default_factory=list)
    rows: list[MatrixRow] = Field(default_factory=list)

    @field_validator("dimensions", "rows", mode="before")
    @classmethod
    def _v_lists(cls, value: Any) -> list[Any]:
        return _coerce_list(value)


class GraftItem(_LenientModel):
    id: str
    from_repo: str
    module_name: str
    what_to_adopt: str = ""
    reference_files: list[str] = Field(default_factory=list)
    graft_mode: GraftMode = "design_inspiration"
    license_note: str = ""
    default_selected: bool = True

    @field_validator("reference_files", mode="before")
    @classmethod
    def _v_refs(cls, value: Any) -> list[str]:
        return [str(x) for x in _coerce_list(value) if x]

    @field_validator("graft_mode", mode="before")
    @classmethod
    def _v_mode(cls, value: Any) -> str:
        s = _coerce_str(value).strip().lower()
        if s in {"code_reuse", "design_inspiration", "dependency"}:
            return s
        return "design_inspiration"


class PitfallToAvoid(_LenientModel):
    from_repo: str
    pitfall: str
    mitigation: str = ""


class TradeoffItem(_LenientModel):
    conflict: str
    recommendation: str = ""


class FusionBlueprint(_LenientModel):
    recommended_base_repo: str = "greenfield"
    rationale: str = ""
    graft_plan: list[GraftItem] = Field(default_factory=list)
    pitfalls_to_avoid: list[PitfallToAvoid] = Field(default_factory=list)
    tradeoffs: list[TradeoffItem] = Field(default_factory=list)
    target_architecture_mermaid: str = ""
    next_step_spec_markdown: str = ""

    @field_validator("graft_plan", "pitfalls_to_avoid", "tradeoffs", mode="before")
    @classmethod
    def _v_lists(cls, value: Any) -> list[Any]:
        return _coerce_list(value)


class Stage2Synthesis(_LenientModel):
    comparison_matrix: ComparisonMatrix
    blueprint: FusionBlueprint


class FusionReport(_LenientModel):
    meta: ReportMeta
    repos: list[RepoReport]
    license_audit: LicenseAudit
    comparison_matrix: ComparisonMatrix
    blueprint: FusionBlueprint
