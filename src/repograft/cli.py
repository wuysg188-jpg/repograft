"""Typer CLI entrypoint for RepoGraft."""

from __future__ import annotations

import asyncio
import json
import sys
import webbrowser
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from repograft import __tool_name__, __version__
from repograft.collector import CollectorError
from repograft.engine import (
    assemble_from_draft,
    build_sample_demo_report,
    collect_workspace,
    run_analysis,
)
from repograft.llm import LLMClient, LLMError, PROVIDER_PRESETS, resolve_provider_config
from repograft.models import FusionReport
from repograft.renderer import write_outputs

app = typer.Typer(
    name="repograft",
    help="Dissect competing GitHub repositories and synthesize a best-of-all-worlds Fusion Blueprint.",
    no_args_is_help=True,
    add_completion=False,
)


def _make_console() -> Console:
    # Avoid mojibake/UnicodeEncodeError on legacy Windows CP936 consoles.
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    return Console()


def _print_summary(console: Console, report: FusionReport, outputs: dict[str, Path]) -> None:
    lic = report.license_audit.overall_status.upper()
    color = {"GREEN": "green", "YELLOW": "yellow", "RED": "red"}.get(lic, "white")
    archived = [r.full_name for r in report.repos if r.archived]
    lines = [
        f"[bold]Goal:[/bold] {report.meta.goal}",
        f"[bold]Repos:[/bold] {', '.join(r.full_name for r in report.repos)}",
        f"[bold]Recommended Base:[/bold] [cyan]{report.blueprint.recommended_base_repo}[/cyan]",
        f"[bold]License Audit:[/bold] [{color}]{lic}[/{color}] (target: {report.license_audit.recommended_target_license})",
        f"[bold]Graft Modules:[/bold] {len(report.blueprint.graft_plan)}",
    ]
    if archived:
        lines.append(f"[bold red]ARCHIVED WARNING:[/bold red] {', '.join(archived)}")
    lines.append("")
    lines.append(f"[green]HTML Workbench:[/green] {outputs['report_html']}")
    lines.append(f"[green]Blueprint MD:[/green]   {outputs['blueprint_md']}")
    lines.append(f"[green]Fusion JSON:[/green]    {outputs['fusion_json']}")
    console.print(Panel("\n".join(lines), title=f"{__tool_name__} v{__version__} Complete"))


@app.command()
def analyze(
    repos: Annotated[
        list[str],
        typer.Argument(help="2 to 6 GitHub repositories (owner/repo or https://github.com/owner/repo)."),
    ],
    goal: Annotated[
        str,
        typer.Option("--goal", "-g", help="What you want to build or achieve."),
    ],
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="LLM provider preset (auto-detected if omitted)."),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option("--model", "-m", help="Model override."),
    ] = None,
    api_key: Annotated[
        str | None,
        typer.Option("--api-key", help="API key override (prefer env vars)."),
    ] = None,
    base_url: Annotated[
        str | None,
        typer.Option("--base-url", help="Custom OpenAI-compatible base URL."),
    ] = None,
    github_token: Annotated[
        str | None,
        typer.Option("--github-token", envvar="GITHUB_TOKEN", help="GitHub token for higher API limits."),
    ] = None,
    target_license: Annotated[
        str,
        typer.Option("--target-license", help="Target SPDX license for compatibility audit."),
    ] = "MIT",
    lang: Annotated[
        str,
        typer.Option("--lang", "-l", help="Output language: zh or en."),
    ] = "zh",
    max_files: Annotated[
        int,
        typer.Option("--max-files", help="Maximum key source files fetched per repo."),
    ] = 12,
    max_chars_per_repo: Annotated[
        int,
        typer.Option("--max-chars", help="Character budget per repo for Stage 1."),
    ] = 36000,
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Output directory for report.html, BLUEPRINT.md, fusion.json."),
    ] = Path("./repograft-out"),
    open_browser: Annotated[
        bool,
        typer.Option("--open", help="Open the generated report.html in your default browser."),
    ] = False,
) -> None:
    """Analyze competing GitHub repos and synthesize a Fusion Blueprint."""
    console = _make_console()
    try:
        resolved = resolve_provider_config(
            provider=provider,
            model=model,
            api_key=api_key,
            base_url=base_url,
        )
        llm_client = LLMClient(resolved)
    except LLMError as exc:
        console.print(f"[bold red]Config error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    with console.status(f"[cyan]Running {__tool_name__} with {resolved.provider}/{resolved.model}...[/cyan]") as status:
        def _progress(msg: str) -> None:
            status.update(f"[cyan]{msg}[/cyan]")

        try:
            report = asyncio.run(
                run_analysis(
                    repos,
                    goal,
                    llm_client,
                    github_token=github_token,
                    target_license=target_license,
                    output_language=lang,
                    max_files=max_files,
                    max_chars_per_repo=max_chars_per_repo,
                    on_progress=_progress,
                )
            )
        except (ValueError, CollectorError, LLMError, RuntimeError) as exc:
            console.print(f"[bold red]Analysis failed:[/bold red] {exc}")
            raise typer.Exit(code=1) from exc

    outputs = write_outputs(report, out)
    _print_summary(console, report, outputs)
    if open_browser:
        webbrowser.open(outputs["report_html"].resolve().as_uri())


@app.command()
def collect(
    repos: Annotated[
        list[str],
        typer.Argument(help="2 to 6 GitHub repositories (owner/repo or https://github.com/owner/repo)."),
    ],
    goal: Annotated[
        str,
        typer.Option("--goal", "-g", help="What you want to build or achieve."),
    ],
    github_token: Annotated[
        str | None,
        typer.Option("--github-token", envvar="GITHUB_TOKEN", help="GitHub token for higher API limits."),
    ] = None,
    target_license: Annotated[
        str,
        typer.Option("--target-license", help="Target SPDX license for compatibility audit."),
    ] = "MIT",
    lang: Annotated[
        str,
        typer.Option("--lang", "-l", help="Output language for AGENT_BRIEF.md: zh or en."),
    ] = "zh",
    max_files: Annotated[
        int,
        typer.Option("--max-files", help="Maximum key source files fetched per repo."),
    ] = 12,
    max_chars_per_repo: Annotated[
        int,
        typer.Option("--max-chars", help="Character budget per repo."),
    ] = 36000,
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Output directory for collected.json, license_audit.json, AGENT_BRIEF.md."),
    ] = Path("./repograft-work"),
) -> None:
    """Zero-API-key Mode Step 1: collect real GitHub data + SPDX audit + AGENT_BRIEF.md."""
    console = _make_console()
    with console.status(f"[cyan]Collecting {len(repos)} repositories from GitHub REST API...[/cyan]") as status:
        def _progress(msg: str) -> None:
            status.update(f"[cyan]{msg}[/cyan]")

        try:
            bundle, paths = asyncio.run(
                collect_workspace(
                    repos,
                    goal,
                    github_token=github_token,
                    target_license=target_license,
                    output_language=lang,
                    max_files=max_files,
                    max_chars_per_repo=max_chars_per_repo,
                    out_dir=out,
                    on_progress=_progress,
                )
            )
        except (ValueError, CollectorError, RuntimeError) as exc:
            console.print(f"[bold red]Collection failed:[/bold red] {exc}")
            raise typer.Exit(code=1) from exc

    audit = bundle["license_audit"]
    overall = str(audit["overall_status"]).upper()
    color = {"GREEN": "green", "YELLOW": "yellow", "RED": "red"}.get(overall, "white")
    repo_metas = [r["meta"] for r in bundle["repos"]]
    archived = [m["full_name"] for m in repo_metas if m.get("archived")]
    lines = [
        f"[bold]Goal:[/bold] {bundle['goal']}",
        f"[bold]Repos:[/bold] {', '.join(m['full_name'] for m in repo_metas)}",
        f"[bold]License Audit:[/bold] [{color}]{overall}[/{color}] (target: {audit['recommended_target_license']})",
    ]
    if archived:
        lines.append(f"[bold red]ARCHIVED WARNING:[/bold red] {', '.join(archived)}")
    lines.extend(
        [
            "",
            f"[green]Collected JSON:[/green] {paths['collected_json']}",
            f"[green]License Audit:[/green]  {paths['license_audit_json']}",
            f"[green]Agent Brief:[/green]    {paths['agent_brief_md']}",
            "",
            "[bold]Next Step (Zero API Key):[/bold]",
            f"1. Give [cyan]{paths['agent_brief_md']}[/cyan] to your AI workbench to write [cyan]{out / 'agent_draft.json'}[/cyan]",
            f"2. Run: [cyan]repograft assemble {paths['collected_json']} {out / 'agent_draft.json'} --out {out} --open[/cyan]",
        ]
    )
    console.print(Panel("\n".join(lines), title=f"{__tool_name__} v{__version__} Collect Complete"))


@app.command()
def assemble(
    collected_json: Annotated[
        Path,
        typer.Argument(exists=True, readable=True, help="Path to collected.json generated by `repograft collect`."),
    ],
    draft_file: Annotated[
        Path,
        typer.Argument(exists=True, readable=True, help="AI workbench output file (raw JSON or Markdown/think-wrapped JSON)."),
    ],
    model_label: Annotated[
        str | None,
        typer.Option("--model-label", help="Optional label recorded in meta.model_used."),
    ] = None,
    out: Annotated[
        Path | None,
        typer.Option("--out", "-o", help="Output directory (defaults to collected.json's parent directory)."),
    ] = None,
    open_browser: Annotated[
        bool,
        typer.Option("--open", help="Open the generated report.html in your default browser."),
    ] = False,
) -> None:
    """Zero-API-key Mode Step 2: run guardrails on an AI draft and render report.html + BLUEPRINT.md."""
    console = _make_console()
    try:
        bundle = json.loads(collected_json.read_text(encoding="utf-8"))
        draft_text = draft_file.read_text(encoding="utf-8")
        report = assemble_from_draft(bundle, draft_text, model_label=model_label)
    except Exception as exc:
        console.print(f"[bold red]Assembly failed:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    target_dir = out if out is not None else collected_json.parent
    outputs = write_outputs(report, target_dir)
    _print_summary(console, report, outputs)
    if open_browser:
        webbrowser.open(outputs["report_html"].resolve().as_uri())


@app.command()
def render(
    fusion_json: Annotated[
        Path,
        typer.Argument(exists=True, readable=True, help="Path to an existing fusion.json file."),
    ],
    out: Annotated[
        Path | None,
        typer.Option("--out", "-o", help="Output directory (defaults to fusion.json's parent directory)."),
    ] = None,
    open_browser: Annotated[
        bool,
        typer.Option("--open", help="Open the rendered report.html in your default browser."),
    ] = False,
) -> None:
    """Re-render report.html and BLUEPRINT.md offline from an existing fusion.json."""
    console = _make_console()
    try:
        data = json.loads(fusion_json.read_text(encoding="utf-8"))
        report = FusionReport.model_validate(data)
    except Exception as exc:
        console.print(f"[bold red]Failed to load {fusion_json}:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    target_dir = out if out is not None else fusion_json.parent
    outputs = write_outputs(report, target_dir)
    _print_summary(console, report, outputs)
    if open_browser:
        webbrowser.open(outputs["report_html"].resolve().as_uri())


@app.command()
def demo(
    out: Annotated[
        Path,
        typer.Option("--out", "-o", help="Output directory for the offline demo workbench."),
    ] = Path("./repograft-demo"),
    open_browser: Annotated[
        bool,
        typer.Option("--open", help="Open the demo report.html in your default browser."),
    ] = False,
) -> None:
    """Generate an offline dogfooding demo report with zero API keys required."""
    console = _make_console()
    report = build_sample_demo_report()
    outputs = write_outputs(report, out)
    _print_summary(console, report, outputs)
    if open_browser:
        webbrowser.open(outputs["report_html"].resolve().as_uri())


@app.command()
def providers() -> None:
    """List built-in LLM provider presets, default models, and env vars."""
    console = _make_console()
    table = Table(title=f"{__tool_name__} v{__version__} — Built-in LLM Providers (2026-12)")
    table.add_column("Provider", style="cyan bold", no_wrap=True)
    table.add_column("Protocol", style="magenta", no_wrap=True)
    table.add_column("Default Model", style="green", overflow="fold")
    table.add_column("API Key Env", style="yellow", overflow="fold")
    table.add_column("Base URL", overflow="fold")
    table.add_column("Notes", style="dim")

    for preset in PROVIDER_PRESETS.values():
        table.add_row(
            preset.name,
            preset.protocol,
            preset.default_model or "(via --model)",
            preset.api_key_env,
            preset.base_url or "(via --base-url)",
            preset.description,
        )
    console.print(table)


if __name__ == "__main__":
    app()
