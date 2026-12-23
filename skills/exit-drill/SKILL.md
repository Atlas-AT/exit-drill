---
name: exit-drill
description: Run a provider-continuity drill on an agent setup. Use when the user asks what breaks if their AI provider refuses, rate-limits, locks their account, or when they want to test moving between Claude Code, Codex, Grok or another harness.
---

# Exit drill

Prove the user can keep working if their current AI provider says no.

1. Run the scanner read-only:
   `PYTHONPATH=src python3 -m exit_drill scan <repo> --from <current> --to <target>`
   (or `exit-drill scan ...` if installed).
2. Present the receipt as-is: score, recovery estimate, transferred,
   degraded, trapped, fix first. Do not soften findings.
3. If drill tasks exist, ask which target provider to replay them on.
   Record results in a JSON file and re-run with `--drill` and
   `--results` to grade them. Never invent a drill result.
4. Offer to fix the top finding only. Do not migrate the setup, edit
   config, or touch credentials without explicit approval.
5. Never print secret values. Credentials are reported by name only.
