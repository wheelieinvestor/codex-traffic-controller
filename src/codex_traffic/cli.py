from __future__ import annotations

import argparse
import ipaddress
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .github import pull_requests
from .model import Board
from .report import cleanup_manifest, event, markdown, stable_payload
from .reviews import map_threads
from .scanner import scan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="codex-traffic")
    parser.add_argument("--root", action="append", type=Path, default=[])
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--event-input", type=Path, help="ingest codex-ops-event/v1 JSONL as read-only context"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("scan")
    repo = sub.add_parser("repo")
    repo.add_argument("path", type=Path)
    reviews = sub.add_parser("reviews")
    reviews.add_argument("threads", type=Path, help="read-only exported JSON thread graph")
    sub.add_parser("worktrees")
    sub.add_parser("plan-cleanup")
    export = sub.add_parser("export")
    export.add_argument("--format", choices=("json", "markdown", "event"), default="json")
    serve = sub.add_parser("serve")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    return parser


def roots(args: argparse.Namespace) -> list[Path]:
    return [path.resolve() for path in args.root] or [Path.cwd().resolve()]


def write_or_print(value: str, output: Path | None) -> None:
    if output:
        output.write_text(value)
        print(output)
    else:
        print(value, end="" if value.endswith("\n") else "\n")


def serve(board: Board, host: str, port: int) -> None:
    try:
        if not ipaddress.ip_address(host).is_loopback:
            raise ValueError("serve host must be a numeric loopback address")
    except ValueError as exc:
        raise ValueError("serve host must be a numeric loopback address") from exc
    body = markdown(board)
    html = (
        "<!doctype html><meta charset=utf-8><title>Codex Traffic</title>"
        "<style>body{font:15px system-ui;max-width:1000px;margin:40px auto;padding:0 20px}"
        "pre{white-space:pre-wrap;background:#f5f5f5;padding:24px;border-radius:12px}</style>"
        f"<h1>Codex Traffic Controller</h1><pre>{_escape(body)}</pre>"
    ).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/api/board":
                payload = stable_payload(board).encode()
                content_type = "application/json"
            else:
                payload, content_type = html, "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: Any) -> None:
            return

    print(f"Read-only board: http://{host}:{port}")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


def _escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    selected_roots = roots(args)
    if args.command == "reviews":
        records = json.loads(args.threads.read_text())
        if isinstance(records, dict):
            records = records.get("threads", [])
        if not isinstance(records, list):
            raise ValueError("thread export must be a list or an object with a threads list")
        write_or_print(
            json.dumps([vars(item) for item in map_threads(records)], indent=2) + "\n", args.output
        )
        return 0
    if args.command == "repo":
        selected_roots = [args.path.resolve()]
    board = scan(selected_roots)
    if args.event_input:
        for number, line in enumerate(args.event_input.read_text().splitlines(), 1):
            try:
                incoming = json.loads(line)
                if incoming.get("schema") != "codex-ops-event/v1":
                    board.warnings.append(f"event line {number}: unsupported schema")
            except (json.JSONDecodeError, AttributeError):
                board.warnings.append(f"event line {number}: invalid JSON event")
    if args.command == "repo":
        result = {"board": board.dict(), "github_open_prs": pull_requests(args.path)}
        write_or_print(json.dumps(result, indent=2, sort_keys=True) + "\n", args.output)
    elif args.command in ("scan", "worktrees"):
        write_or_print(markdown(board), args.output)
    elif args.command == "plan-cleanup":
        write_or_print(
            json.dumps(cleanup_manifest(board), indent=2, sort_keys=True) + "\n", args.output
        )
    elif args.command == "export":
        content = {
            "json": stable_payload(board),
            "markdown": markdown(board),
            "event": json.dumps(event(board), indent=2) + "\n",
        }[args.format]
        write_or_print(content, args.output)
    elif args.command == "serve":
        serve(board, args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
