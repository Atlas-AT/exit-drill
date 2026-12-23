# Exit drill receipt

Provider exit: claude-code -> codex
Scanned: /home/hatch/workspace/exit-drill/fixtures/sample-repo
Portability score: 44/100
Recovery time estimate: 5h 51m (heuristic: 15m base + 6m per deduction point)

## Inventory

- Instruction files: CLAUDE.md, AGENTS.md
- Skills: 1
- MCP servers: github
- Memory files: 1
- Eval files: 1
- Hardcoded models: opus
- Scheduled job files: 1

## Transferred clean

- **Portable instruction file present.** AGENTS.md is read by multiple harnesses.
  Evidence: AGENTS.md
- **1 skill(s) in the repo.** SKILL.md folders are portable across current harnesses.
  Evidence: .agents/skills/review/SKILL.md, .claude/skills/review/SKILL.md
- **1 MCP server(s) configured.** Servers by name: github. MCP is provider-neutral.
  Evidence: .mcp.json
- **1 memory file(s) in the repo.** Memory committed to the repo survives a provider exit.
  Evidence: memory/decisions.md
- **1 eval file(s) present.** Evals let you prove the replacement provider is good enough.
  Evidence: evals/tasks.json

## Degraded

- **Hardcoded model names: opus.** Referenced in 1 file(s). A provider exit means editing each one.
  Evidence: CLAUDE.md
- **Provider-only primitives in use.** AskUserQuestion (Claude Code only tool)
  Evidence: CLAUDE.md
- **Credential references found (names only).** ANTHROPIC_API_KEY, GITHUB_TOKEN. Values were not read.
- **Drill task degraded on target: run-tests.** Tests ran, output summary thinner than source provider.

## Trapped

- **1 scheduled job file(s).** Scheduled agent work often dies silently when an account does.
  Evidence: .github/workflows/nightly.yml
- **Vendor chat URLs referenced.** Conversations linked by vendor URL are not portable evidence.
  Evidence: CLAUDE.md
- **Drill task failed on target: recall-decision.** Target provider had no access to vendor-account memory.

## Drill tasks

- summarize-diff: passed
- run-tests: degraded
- recall-decision: failed

## Fix first

- Fix the dependency this task exposed, then re-run the drill.
- List every scheduled job, its owner, and how to re-create it elsewhere.
- Wrap provider-only tools behind a small local seam or a plain-text fallback.
- Export decisions and evidence into repo files; link the file, not the chat.
- Replace model names with tiers (fast / standard / deep) mapped per provider.

Read-only scan. Secret values were not read or printed; credentials are reported by name only.
