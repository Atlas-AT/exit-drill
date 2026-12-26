# Changelog

## v0.1.1

Found by running exit-drill on an agent home, not a code repo: the
receipt reported 0 scheduled jobs while a 15-minute inbox check and a
30-minute heartbeat were running.

- Schedule detection by path and shape, not only `cron:` lines:
  cron.d/, crons/, schedules/ directories, interval@ filenames,
  .cron files, and schedule/interval/every/heartbeat frontmatter.
- Persona/identity files inventoried: SOUL.md, IDENTITY.md, USER.md,
  PERSONA.md. Transferred as markdown, with the caveat that the target
  harness must be told to load them.
- Custom connector definitions inventoried (custom-connectors/,
  CONNECTOR.md, connector.yaml): degraded, re-register and re-issue
  credentials. Names only, values never read.
- New fixtures/agent-home fixture shaped like an agent home.
- 10 tests passing (was 7).

## v0.1.0

First release. Read-only, zero-token, zero-dependency Python scanner:
inventory, drill grading, receipt with transferred / degraded / trapped
and a ranked fix-first list. Ships as an agent skill.
