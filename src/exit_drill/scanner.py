"""Deterministic, zero-token provider-continuity scanner.

Read-only by design. It inventories agent configuration in a repository,
flags single-provider dependencies, optionally grades drill-task results
produced elsewhere, and renders a receipt. It never prints secret values:
environment variables and MCP servers are reported by name only.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterable

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build",
    ".next", "target", ".idea", ".vscode", "vendor", ".tox", ".mypy_cache",
}
TEXT_SUFFIXES = {
    ".md", ".txt", ".json", ".toml", ".yaml", ".yml", ".py", ".js", ".ts",
    ".tsx", ".jsx", ".sh", ".cfg", ".ini", ".env", ".example", "",
}
MAX_FILE_BYTES = 512_000

INSTRUCTION_FILES = [
    "CLAUDE.md", "CLAUDE.local.md", "AGENTS.md", "AGENTS.override.md",
    "GEMINI.md", ".cursorrules", ".windsurfrules", ".clinerules",
    ".github/muse-instructions.md",
]
SKILL_DIRS = [
    ".claude/skills", ".agents/skills", ".codex/skills", ".gemini/skills",
    ".cursor/skills", "skills",
]
MCP_CONFIGS = [
    ".mcp.json", ".claude/settings.json", ".claude/settings.local.json",
    ".cursor/mcp.json", ".codex/config.toml", ".gemini/settings.json",
    ".vscode/mcp.json",
]
MEMORY_GLOBS = ["MEMORY.md", "memory/*.md", ".claude/memory/*.md", "docs/memory/*.md"]
# Agent-home persona/identity files: instruction-class, portable as markdown,
# but the target harness must be told to load them.
PERSONA_FILES = ["SOUL.md", "IDENTITY.md", "USER.md", "PERSONA.md"]
# Schedule definitions in agent homes rarely say "cron:"; they live in
# cron.d/-style directories or carry schedule frontmatter.
SCHEDULE_DIRS = {"cron.d", "crons", "cron", "schedules", "scheduled"}
CONNECTOR_DIRS = {"custom-connectors", "connectors", ".connectors"}
CONNECTOR_FILES = {"CONNECTOR.md", "connector.yaml", "connector.yml", "connector.json"}
EVAL_DIRS = ["evals", "eval", "benchmarks", "tests/evals"]

MODEL_RE = re.compile(
    r"\b(?:claude[- ](?:opus|sonnet|haiku|fable)[\w.\-]*|opus|sonnet|haiku|fable|"
    r"gpt-[\w.\-]+|o[134](?:-[\w.\-]+)?|gemini(?!\.md)[\w.\-]*|grok[\w.\-]*|"
    r"deepseek[\w.\-]*|kimi[\w.\-]*|qwen[\w.\-]*)\b",
    re.IGNORECASE,
)
# Bare tier words only count when they look like configuration, not prose.
TIER_CONFIG_RE = re.compile(
    r"(?i)(?:model|tier|agent|provider)\s*[:=]\s*[\"']?(opus|sonnet|haiku|fable)\b"
)
PROVIDER_PRIMITIVES = {
    "AskUserQuestion": "Claude Code only tool",
    "EnterWorktree": "Claude Code only tool",
    "CLAUDE_PLUGIN_ROOT": "Claude Code plugin path variable",
    "subagent_type": "Claude Code subagent primitive",
    "Workflow tool": "Claude Code workflow primitive",
    ".claude/": "Claude Code config directory",
    ".codex/": "Codex config directory",
    ".cursor/": "Cursor config directory",
    ".gemini/": "Gemini CLI config directory",
}
ENV_RE = re.compile(r"\b([A-Z][A-Z0-9_]{2,}_(?:API_KEY|TOKEN|SECRET|PASSWORD))\b")
VENDOR_URL_RE = re.compile(
    r"https?://(?:claude\.ai|chatgpt\.com|gemini\.google\.com|grok\.com)\b[^\s\"')]*"
)
CRON_RE = re.compile(r"(?m)^\s*-?\s*cron\s*:")
SCHEDULE_FRONTMATTER_RE = re.compile(
    r"(?mi)^\s*(?:schedule|interval|every|heartbeat)\s*[:=]\s*\S+"
    r"|^\s*on:\s*schedule\b")


@dataclass
class Finding:
    category: str  # transferred | degraded | trapped
    title: str
    detail: str
    fix: str
    weight: int  # score deduction / recovery minutes driver
    evidence: list[str] = field(default_factory=list)


@dataclass
class Report:
    root: str
    source: str
    target: str
    inventory: dict[str, Any]
    findings: list[Finding]
    drill: list[dict[str, Any]]
    score: int
    recovery_minutes: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _ignore_prefixes(root: Path) -> list[str]:
    """Paths listed in .exit-drillignore are excluded from content scans."""
    ignore_file = root / ".exit-drillignore"
    if not ignore_file.is_file():
        return []
    text = _read_text(ignore_file) or ""
    return [line.strip().rstrip("/") for line in text.splitlines()
            if line.strip() and not line.strip().startswith("#")]


def _iter_files(root: Path) -> Iterable[Path]:
    prefixes = _ignore_prefixes(root)
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            path = Path(dirpath) / name
            rel = _rel(root, path)
            if any(rel == p or rel.startswith(p + "/") for p in prefixes):
                continue
            yield path


def _rel(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _read_text(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None


def _mcp_servers(root: Path) -> tuple[list[str], list[str]]:
    """Return (server names, config files). Names only, never values."""
    servers: set[str] = set()
    configs: list[str] = []
    for rel in MCP_CONFIGS:
        path = root / rel
        if not path.is_file():
            continue
        text = _read_text(path)
        if text is None:
            continue
        configs.append(rel)
        if path.suffix == ".json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            for key in ("mcpServers", "mcp_servers", "servers"):
                block = data.get(key) if isinstance(data, dict) else None
                if isinstance(block, dict):
                    servers.update(block.keys())
        else:  # toml: [mcp_servers.name] headers only
            servers.update(re.findall(r"\[mcp_servers\.([\w\-]+)\]", text))
    return sorted(servers), configs


def _count_skills(root: Path) -> tuple[int, list[str]]:
    seen: set[str] = set()
    locations: list[str] = []
    for rel in SKILL_DIRS:
        base = root / rel
        if not base.is_dir():
            continue
        for skill_md in base.rglob("SKILL.md"):
            name = skill_md.parent.name
            locations.append(_rel(root, skill_md))
            seen.add(name)
    return len(seen), sorted(locations)


def scan(root: str | Path, source: str = "claude-code", target: str = "codex",
         drill_tasks: list[dict[str, Any]] | None = None,
         drill_results: dict[str, Any] | None = None) -> Report:
    root = Path(root).expanduser().resolve()
    if not root.is_dir():
        raise ValueError(f"not a directory: {root}")

    instructions = [rel for rel in INSTRUCTION_FILES if (root / rel).is_file()]
    persona_files = [rel for rel in PERSONA_FILES if (root / rel).is_file()]
    skill_count, skill_files = _count_skills(root)
    mcp_servers, mcp_configs = _mcp_servers(root)
    memory_files = sorted({
        _rel(root, p) for pattern in MEMORY_GLOBS for p in root.glob(pattern) if p.is_file()
    })
    eval_files: list[str] = []
    for rel in EVAL_DIRS:
        base = root / rel
        if base.is_dir():
            eval_files.extend(_rel(root, p) for p in base.rglob("*") if p.is_file())

    model_hits: dict[str, list[str]] = {}
    primitive_hits: dict[str, list[str]] = {}
    env_names: set[str] = set()
    vendor_urls: list[str] = []
    cron_files: list[str] = []
    connector_files: list[str] = []

    for path in _iter_files(root):
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in INSTRUCTION_FILES:
            continue
        if path.name.startswith(".env") and path.name not in {".env.example"}:
            # Never read real env files. Their existence is noted by name only.
            env_names.add(f"(file present: {_rel(root, path)})")
            continue
        text = _read_text(path)
        if text is None:
            continue
        rel = _rel(root, path)
        for match in MODEL_RE.finditer(text):
            token = match.group(0).lower()
            if token in {"opus", "sonnet", "haiku", "fable"}:
                continue  # handled by tier-config rule below
            model_hits.setdefault(token, [])
            if rel not in model_hits[token]:
                model_hits[token].append(rel)
        for match in TIER_CONFIG_RE.finditer(text):
            token = match.group(1).lower()
            model_hits.setdefault(token, [])
            if rel not in model_hits[token]:
                model_hits[token].append(rel)
        # Mentioning a primitive in docs is not using it.
        is_doc = path.name.lower().startswith("readme") or rel.startswith("docs/")
        for primitive in PROVIDER_PRIMITIVES:
            if not is_doc and primitive in text:
                primitive_hits.setdefault(primitive, [])
                if rel not in primitive_hits[primitive]:
                    primitive_hits[primitive].append(rel)
        env_names.update(ENV_RE.findall(text))
        if VENDOR_URL_RE.search(text) and rel not in vendor_urls:
            vendor_urls.append(rel)
        parts = set(Path(rel).parts)
        is_schedule = (
            CRON_RE.search(text)
            or SCHEDULE_FRONTMATTER_RE.search(text)
            or parts & SCHEDULE_DIRS
            or "interval@" in path.name
            or path.suffix == ".cron"
        )
        if is_schedule and "_archive" not in parts and rel not in cron_files:
            cron_files.append(rel)
        if path.name in CONNECTOR_FILES and rel not in connector_files:
            connector_files.append(rel)

    inventory = {
        "instruction_files": instructions,
        "skills": skill_count,
        "skill_files": skill_files,
        "mcp_servers": mcp_servers,
        "mcp_configs": mcp_configs,
        "memory_files": memory_files,
        "eval_files": sorted(eval_files),
        "hardcoded_models": {k: sorted(v) for k, v in sorted(model_hits.items())},
        "provider_primitives": {k: sorted(v) for k, v in sorted(primitive_hits.items())},
        "env_references": sorted(env_names),
        "vendor_url_files": vendor_urls,
        "scheduled_jobs": sorted(cron_files),
        "persona_files": persona_files,
        "connector_files": sorted(connector_files),
    }

    findings: list[Finding] = []

    if instructions:
        portable = [f for f in instructions if f in {"AGENTS.md", "AGENTS.override.md"}]
        if portable:
            findings.append(Finding(
                "transferred", "Portable instruction file present",
                f"{', '.join(portable)} is read by multiple harnesses.",
                "Keep AGENTS.md canonical; make vendor files thin pointers to it.",
                0, portable))
        vendor_only = [f for f in instructions if f not in portable]
        if vendor_only and not portable:
            findings.append(Finding(
                "degraded", "Instructions live in vendor-only files",
                f"Only {', '.join(vendor_only)} found; the target harness may not read them.",
                "Copy the durable rules into AGENTS.md and keep vendor files as pointers.",
                8, vendor_only))
    else:
        findings.append(Finding(
            "degraded", "No instruction file in the repo",
            "Agent rules may live only in a vendor account or chat history.",
            "Commit an AGENTS.md with the rules that matter.",
            10, []))

    if skill_count:
        findings.append(Finding(
            "transferred", f"{skill_count} skill(s) in the repo",
            "SKILL.md folders are portable across current harnesses.",
            "Keep skills in the repo, not only in a vendor marketplace.",
            0, skill_files[:10]))

    if persona_files:
        findings.append(Finding(
            "transferred", f"{len(persona_files)} persona/identity file(s) in the repo",
            f"{', '.join(persona_files)}: persona survives as markdown, "
            "but the target harness must be told to load it.",
            "Point the target harness at the persona files explicitly; "
            "do not assume it reads them by default.",
            0, persona_files))

    if connector_files:
        findings.append(Finding(
            "degraded", f"{len(connector_files)} custom connector definition file(s)",
            "Connector definitions transfer as files, but each connector "
            "must be re-registered and its credentials re-issued on the "
            "target provider. Credential names only; values were not read.",
            "List every custom connector, what it reaches, and how to "
            "re-register it without the current provider account.",
            6, sorted(connector_files)[:10]))

    if mcp_servers:
        findings.append(Finding(
            "transferred", f"{len(mcp_servers)} MCP server(s) configured",
            f"Servers by name: {', '.join(mcp_servers)}. MCP is provider-neutral.",
            "Document how to re-issue each server's credentials on a new account.",
            0, mcp_configs))

    if memory_files:
        findings.append(Finding(
            "transferred", f"{len(memory_files)} memory file(s) in the repo",
            "Memory committed to the repo survives a provider exit.",
            "Keep memory in plain markdown under version control.",
            0, memory_files[:10]))
    else:
        findings.append(Finding(
            "trapped", "No memory files in the repo",
            "Whatever the agent remembers may exist only inside one vendor account.",
            "Export memory to markdown in the repo before you need it.",
            15, []))

    if eval_files:
        findings.append(Finding(
            "transferred", f"{len(eval_files)} eval file(s) present",
            "Evals let you prove the replacement provider is good enough.",
            "Run the same evals on the target provider during the drill.",
            0, sorted(eval_files)[:10]))
    else:
        findings.append(Finding(
            "degraded", "No evals found",
            "Without evals, a provider switch is a vibe, not a measurement.",
            "Add 3-5 representative tasks with pass checks; reuse them as drill tasks.",
            8, []))

    model_files = sorted({f for files in model_hits.values() for f in files})
    if model_hits:
        findings.append(Finding(
            "degraded", f"Hardcoded model names: {', '.join(sorted(model_hits))}",
            f"Referenced in {len(model_files)} file(s). A provider exit means editing each one.",
            "Replace model names with tiers (fast / standard / deep) mapped per provider.",
            min(20, 4 + 2 * len(model_files)), model_files[:10]))

    hard_primitives = {
        k: v for k, v in primitive_hits.items()
        if not k.startswith(".")  # config dirs are inventory, not lock-in by themselves
    }
    if hard_primitives:
        prim_files = sorted({f for files in hard_primitives.values() for f in files})
        findings.append(Finding(
            "degraded", "Provider-only primitives in use",
            "; ".join(f"{k} ({PROVIDER_PRIMITIVES[k]})" for k in sorted(hard_primitives)),
            "Wrap provider-only tools behind a small local seam or a plain-text fallback.",
            min(20, 5 + 3 * len(hard_primitives)), prim_files[:10]))

    if env_names:
        findings.append(Finding(
            "degraded", "Credential references found (names only)",
            f"{', '.join(sorted(env_names))}. Values were not read.",
            "Confirm each credential can be re-issued without the current provider account.",
            6, []))

    if cron_files:
        findings.append(Finding(
            "trapped", f"{len(cron_files)} scheduled job file(s)",
            "Scheduled agent work often dies silently when an account does.",
            "List every scheduled job, its owner, and how to re-create it elsewhere.",
            10, cron_files[:10]))

    if vendor_urls:
        findings.append(Finding(
            "trapped", "Vendor chat URLs referenced",
            "Conversations linked by vendor URL are not portable evidence.",
            "Export decisions and evidence into repo files; link the file, not the chat.",
            8, vendor_urls[:10]))

    drill = grade_drill(drill_tasks or [], drill_results or {})
    for entry in drill:
        if entry["status"] == "failed":
            findings.append(Finding(
                "trapped", f"Drill task failed on target: {entry['id']}",
                entry.get("note") or "Task did not pass on the target provider.",
                "Fix the dependency this task exposed, then re-run the drill.",
                12, []))
        elif entry["status"] == "degraded":
            findings.append(Finding(
                "degraded", f"Drill task degraded on target: {entry['id']}",
                entry.get("note") or "Task passed with reduced quality.",
                "Decide if the degradation is acceptable or needs a prompt/skill fix.",
                6, []))
        elif entry["status"] == "not_run":
            findings.append(Finding(
                "degraded", f"Drill task not run: {entry['id']}",
                "Defined but no target-provider result recorded.",
                "Run it on the target provider and record the result.",
                4, []))

    deduction = sum(f.weight for f in findings)
    score = max(0, 100 - deduction)
    # Transparent heuristic: 15 min base + 6 min per deduction point.
    recovery = 15 + 6 * deduction
    return Report(str(root), source, target, inventory, findings, drill, score, recovery)


def grade_drill(tasks: list[dict[str, Any]],
                results: dict[str, Any]) -> list[dict[str, Any]]:
    """Grade drill tasks from recorded results.

    A result may set status directly (passed|degraded|failed), or provide
    output text checked against the task's `expect_contains` substrings.
    """
    graded: list[dict[str, Any]] = []
    for task in tasks:
        task_id = str(task.get("id", "unnamed"))
        result = results.get(task_id)
        if not isinstance(result, dict):
            graded.append({"id": task_id, "status": "not_run",
                           "prompt": task.get("prompt", "")})
            continue
        status = result.get("status")
        if status not in {"passed", "degraded", "failed"}:
            output = str(result.get("output", ""))
            expects = [str(e) for e in task.get("expect_contains", [])]
            if expects and all(e in output for e in expects):
                status = "passed"
            elif expects and any(e in output for e in expects):
                status = "degraded"
            else:
                status = "failed"
        graded.append({"id": task_id, "status": status,
                       "prompt": task.get("prompt", ""),
                       "note": result.get("note", "")})
    return graded


def _fmt_minutes(minutes: int) -> str:
    hours, mins = divmod(minutes, 60)
    return f"{hours}h {mins:02d}m" if hours else f"{mins}m"


def render_receipt(report: Report) -> str:
    inv = report.inventory
    lines = [
        "# Exit drill receipt",
        "",
        f"Provider exit: {report.source} -> {report.target}",
        f"Scanned: {report.root}",
        f"Portability score: {report.score}/100",
        f"Recovery time estimate: {_fmt_minutes(report.recovery_minutes)} "
        "(heuristic: 15m base + 6m per deduction point)",
        "",
        "## Inventory",
        "",
        f"- Instruction files: {', '.join(inv['instruction_files']) or 'none'}",
        f"- Skills: {inv['skills']}",
        f"- MCP servers: {', '.join(inv['mcp_servers']) or 'none'}",
        f"- Memory files: {len(inv['memory_files'])}",
        f"- Eval files: {len(inv['eval_files'])}",
        f"- Hardcoded models: {', '.join(inv['hardcoded_models']) or 'none'}",
        f"- Scheduled job files: {len(inv['scheduled_jobs'])}",
        f"- Persona files: {', '.join(inv.get('persona_files', [])) or 'none'}",
        f"- Connector definition files: {len(inv.get('connector_files', []))}",
        "",
    ]
    for category, heading in (("transferred", "Transferred clean"),
                              ("degraded", "Degraded"),
                              ("trapped", "Trapped")):
        items = [f for f in report.findings if f.category == category]
        lines.append(f"## {heading}")
        lines.append("")
        if not items:
            lines.append("- Nothing found.")
        for item in items:
            lines.append(f"- **{item.title}.** {item.detail}")
            if item.evidence:
                lines.append(f"  Evidence: {', '.join(item.evidence)}")
        lines.append("")
    if report.drill:
        lines.append("## Drill tasks")
        lines.append("")
        for entry in report.drill:
            lines.append(f"- {entry['id']}: {entry['status']}")
        lines.append("")
    fixes = [f for f in sorted(report.findings, key=lambda f: -f.weight) if f.weight]
    lines.append("## Fix first")
    lines.append("")
    if not fixes:
        lines.append("- Nothing blocking. Re-run the drill quarterly.")
    for item in fixes[:5]:
        lines.append(f"- {item.fix}")
    lines.append("")
    lines.append("Read-only scan. Secret values were not read or printed; "
                 "credentials are reported by name only.")
    lines.append("")
    return "\n".join(lines)
