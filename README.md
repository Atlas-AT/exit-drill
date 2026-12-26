![exit-drill: if your AI provider says no tomorrow, what breaks?](assets/hero.svg)

![Works with Claude Code, Codex, Grok, Cursor and Gemini CLI setups](https://img.shields.io/badge/works%20with-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Grok%20%C2%B7%20Cursor-1E1A17?style=for-the-badge)

[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
[![Agent skill](https://img.shields.io/badge/agent-skill-6642c1)](skills/exit-drill/SKILL.md)
[![Python](https://img.shields.io/badge/language-Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Python >=3.10](https://img.shields.io/badge/python-%3E%3D3.10-339933?logo=python&logoColor=white)](pyproject.toml)
[![Tests: 10 passing](https://img.shields.io/badge/tests-10%20passing-brightgreen)](tests/test_scanner.py)
[![Share on X](https://img.shields.io/badge/Share%20on-X-000000?style=social&logo=x&logoColor=black)](https://x.com/intent/post?text=exit-drill%3A%20if%20your%20AI%20provider%20says%20no%20tomorrow%2C%20what%20breaks%3F%20A%20read-only%2C%20zero-token%20continuity%20scanner%20for%20agent%20setups.&url=https%3A%2F%2Fgithub.com%2FAtlas-AT%2Fexit-drill)

# exit-drill

**A fire drill for your AI provider.** exit-drill is a read-only,
zero-token scanner that inventories what your coding agent depends on,
flags single-provider lock-in, grades drill tasks you replay on a second
provider, and prints a receipt: what transferred, what degraded, what is
trapped, and what to fix first.

It answers the founder question the switching tools skip. Noyce switches
on usage limits, unrefuse switches on refusals, fleet managers run many
agents at once. None of them tell you what breaks if a provider refuses,
rate-limits, locks your account or dies tomorrow, or how long until you
are working again.

> Evidence ships with the work. The receipt is the product.

## Features

- **Zero tokens, zero dependencies, zero network.** Pure Python 3.10+
  standard library. The scan is deterministic: same repo, same receipt.
- **Read-only.** It never writes to the scanned repo, never opens real
  `.env` files, and never prints secret values. Credentials and MCP
  servers are reported by name only, so the receipt is safe to screenshot.
- **Inventory, not vibes.** Instruction files, skills, MCP servers,
  memory, evals, hardcoded model names, provider-only primitives,
  scheduled jobs and vendor chat URLs, each finding cited by file path.
- **A drill, not just an audit.** Static checks prove your files are
  portable. Replaying 3-5 representative tasks on the target provider
  proves you can still work. Results grade as passed, degraded or failed.
- **Honest by design.** The portability score and recovery estimate are
  labelled heuristics with the formula printed in the receipt. Findings
  and evidence are the measurement.
- **Ships as an agent skill.** `skills/exit-drill/SKILL.md` lets Claude
  Code, Codex or another harness run the drill for you.

## How it works

![Diagram: your repo, deterministic scanner, drill replay on provider B, receipt with transferred, degraded and trapped](assets/how-it-works.svg)

The scanner walks the repo once, skipping vendored and generated
directories, and classifies every dependency it finds. Portable assets
(AGENTS.md, SKILL.md folders, MCP configs, committed memory and evals)
count as transferred. Vendor-only files, hardcoded models and
provider-only primitives count as degraded. Things that die silently
with an account, scheduled jobs, vendor chat URLs used as evidence,
memory that exists nowhere in the repo, count as trapped.

Paths listed in `.exit-drillignore` are excluded from content scans, so
fixtures and examples that intentionally contain lock-in signals do not
pollute your own receipt. Mentioning a primitive in a README is not
counted as using it.

## Quickstart

![Quickstart: clone, scan your repo, read the receipt](assets/quickstart.svg)

Requires **Python 3.10 or newer** and **git**. No install step needed:

```bash
git clone https://github.com/Atlas-AT/exit-drill.git
cd exit-drill
PYTHONPATH=src python3 -m exit_drill scan /path/to/your/repo \
    --from claude-code --to codex --out receipt.md
```

Or install the CLI:

```bash
pip install .
exit-drill scan . --from claude-code --to codex --json report.json
```

Try it on the bundled fixture, a small repo with deliberate lock-in:

```bash
PYTHONPATH=src python3 -m exit_drill scan fixtures/sample-repo
```

### As an agent skill

Copy `skills/exit-drill/` into your harness skills directory
(`.claude/skills/`, `.agents/skills/`, `.codex/skills/`), then ask:

> Run an exit drill on this repo. What breaks if we leave Claude Code?

## What it checks

| Dependency | Examples | Verdict logic |
| --- | --- | --- |
| Instruction files | CLAUDE.md, AGENTS.md, GEMINI.md, Cursor rules | AGENTS.md transfers; vendor-only files degrade |
| Skills | SKILL.md folders across harness dirs | In-repo skills transfer |
| MCP servers | .mcp.json, harness settings | Names only; MCP is provider-neutral |
| Memory | MEMORY.md, memory/*.md | Committed memory transfers; none found is trapped |
| Evals | evals/, benchmarks/ | Present transfers; absent degrades |
| Hardcoded models | opus, gpt-*, gemini-*, grok-* in config | Degraded; use tiers mapped per provider |
| Provider primitives | AskUserQuestion, EnterWorktree, CLAUDE_PLUGIN_ROOT, subagent_type | Degraded; wrap behind a local seam |
| Credentials | *_API_KEY, *_TOKEN references | Names only, values never read |
| Scheduled jobs | cron lines, cron.d/ definitions, schedule/interval frontmatter | Trapped; they die silently with an account |
| Persona files | SOUL.md, IDENTITY.md, USER.md | Transfer as markdown; target must be told to load them |
| Custom connectors | custom-connectors/, CONNECTOR.md, connector.yaml | Degraded; re-register and re-issue credentials |
| Vendor chat URLs | claude.ai, chatgpt.com links | Trapped; export decisions into repo files |

## The drill

Define 3-5 tasks that represent your real work in `drill.json`:

```json
{"tasks": [
  {"id": "summarize-diff",
   "prompt": "Summarize the current diff and cite evidence for each claim",
   "expect_contains": ["evidence"]},
  {"id": "recall-decision",
   "prompt": "What did we decide, and where is it recorded?",
   "expect_contains": ["memory"]}
]}
```

Run them on the target provider however you like, record the results,
and grade them into the receipt:

```bash
exit-drill scan . --drill examples/drill.json --results examples/results.json
```

A result can set `status` directly (`passed`, `degraded`, `failed`) or
provide `output` text checked against `expect_contains`. A task with no
recorded result is reported as not run. The drill never invents a result.

## Sample receipt

![Sample receipt: 44/100 portability, 5h 51m recovery estimate, transferred, degraded and trapped columns, fix first](assets/sample-receipt.svg)

Real output from the bundled fixture with the example drill, captured
2026-12-23. Nothing is mocked; your numbers will differ.

```text
# Exit drill receipt

Provider exit: claude-code -> codex
Portability score: 44/100
Recovery time estimate: 5h 51m (heuristic: 15m base + 6m per deduction point)

## Transferred clean
- Portable instruction file present. AGENTS.md is read by multiple harnesses.
- 1 skill(s) in the repo. SKILL.md folders are portable across current harnesses.
- 1 MCP server(s) configured. Servers by name: github.
- 1 memory file(s) in the repo. Memory committed to the repo survives a provider exit.
- 1 eval file(s) present.

## Degraded
- Hardcoded model names: opus. Referenced in 1 file(s).
- Provider-only primitives in use. AskUserQuestion (Claude Code only tool)
- Credential references found (names only). ANTHROPIC_API_KEY, GITHUB_TOKEN.
- Drill task degraded on target: run-tests.

## Trapped
- 1 scheduled job file(s). Scheduled agent work often dies silently.
- Vendor chat URLs referenced. Conversations linked by vendor URL are not portable.
- Drill task failed on target: recall-decision.

## Fix first
- Fix the dependency this task exposed, then re-run the drill.
- List every scheduled job, its owner, and how to re-create it elsewhere.
- Replace model names with tiers (fast / standard / deep) mapped per provider.
```

Full receipt: [examples/receipt.md](examples/receipt.md) ·
Machine-readable: [examples/report.json](examples/report.json)

## Safety

- Read-only scan. No writes to the scanned repo, no network, no model calls.
- Real `.env` files are never opened. Their existence is noted by path only.
- Secret values never appear in the receipt or JSON report. A test
  enforces this against a fixture containing a fake secret.
- Run it on your own repos. The receipt is designed to be shared.

## Limits

Honest limits, v0.1.1:

- **It does not migrate anything.** It reports and ranks fixes; you or
  your agent do the work.
- **The score is a heuristic**, not a measurement. Deduction weights are
  in `scanner.py` and the recovery formula is printed in every receipt.
- **Drill replay is manual.** You run the tasks on the target provider
  and record results; exit-drill grades them. Automated replay is the
  obvious v0.2.
- **Claude Code and Codex are the first-class pair.** Other harnesses
  (Cursor, Gemini CLI, Windsurf, Cline) are inventoried where their
  config files are known.
- **Mention versus use** is approximated: README and docs/ mentions of
  provider primitives are ignored, other files are not.

## Development

```bash
python3 -m unittest discover -s tests -v   # 10 tests
PYTHONPATH=src python3 -m exit_drill scan .  # dogfood: 63/100
```

Zero dependencies by design. If a change needs a dependency, it needs a
better argument than convenience.

## License

[MIT](LICENSE) © 2026 Atlas
