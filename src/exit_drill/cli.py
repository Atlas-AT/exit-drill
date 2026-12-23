"""Command line interface: exit-drill scan PATH [options]."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .scanner import render_receipt, scan


def _load_json(path: str | None) -> dict:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="exit-drill",
        description="If your AI provider says no tomorrow, what breaks? "
                    "Scan an agent setup and print a continuity receipt.")
    sub = parser.add_subparsers(dest="command", required=True)
    scan_cmd = sub.add_parser("scan", help="scan a repository (read-only)")
    scan_cmd.add_argument("path", nargs="?", default=".", help="repository to scan")
    scan_cmd.add_argument("--from", dest="source", default="claude-code",
                          help="provider you would exit (default: claude-code)")
    scan_cmd.add_argument("--to", dest="target", default="codex",
                          help="provider you would move to (default: codex)")
    scan_cmd.add_argument("--drill", help="JSON file with drill tasks")
    scan_cmd.add_argument("--results", help="JSON file with recorded drill results")
    scan_cmd.add_argument("--out", help="write the markdown receipt here")
    scan_cmd.add_argument("--json", dest="json_out", help="write the JSON report here")
    args = parser.parse_args(argv)

    drill_doc = _load_json(args.drill)
    tasks = drill_doc.get("tasks", []) if isinstance(drill_doc, dict) else drill_doc
    results_doc = _load_json(args.results)
    results = results_doc.get("results", results_doc) if isinstance(results_doc, dict) else {}

    try:
        report = scan(args.path, source=args.source, target=args.target,
                      drill_tasks=tasks, drill_results=results)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    receipt = render_receipt(report)
    if args.out:
        Path(args.out).write_text(receipt, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")
    print(receipt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
