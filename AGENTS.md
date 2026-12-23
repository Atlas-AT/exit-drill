# Agent rules

- Read-only by design: the scanner never writes to the scanned repo,
  never opens real .env files, and never prints secret values.
- Zero dependencies, Python 3.10+ standard library only.
- Run tests before claiming done: python3 -m unittest discover -s tests
- Evidence ships with the work: findings cite file paths, not vibes.
