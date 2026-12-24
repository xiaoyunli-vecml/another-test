#!/usr/bin/env python3
"""A small command-line to-do list app backed by a JSON file.

Usage:
    python todo.py add "buy milk"
    python todo.py add "pay rent" --priority high
    python todo.py list [--all]
    python todo.py done 2
    python todo.py undone 2
    python todo.py remove 2
    python todo.py clear
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

DEFAULT_PATH = Path(os.environ.get("TODO_FILE", str(Path.home() / ".todo.json")))
PRIORITIES = ("low", "medium", "high")
DEFAULT_PRIORITY = "medium"


class TodoError(Exception):
    """Raised when the todo file cannot be read or written."""


def _todos_path(path: str | os.PathLike[str] | None = None) -> Path:
    return Path(path) if path is not None else DEFAULT_PATH


def load_todos(path: str | os.PathLike[str] | None = None) -> list[dict[str, Any]]:
    """Load the todo list from disk. A missing file is an empty list."""
    file = _todos_path(path)
    if not file.exists():
        return []
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise TodoError(f"{file} is not valid JSON: {exc}") from exc
    if not isinstance(data, list):
        raise TodoError(f"{file} should contain a JSON list of todos")
    for item in data:
        if not isinstance(item, dict) or "text" not in item:
            raise TodoError(f"{file} contains an invalid todo entry: {item!r}")
    return [
        {
            "text": str(item["text"]),
            "done": bool(item.get("done", False)),
            "priority": item.get("priority", DEFAULT_PRIORITY),
        }
        for item in data
    ]


def save_todos(todos: list[dict[str, Any]], path: str | os.PathLike[str] | None = None) -> None:
    """Write the todo list to disk."""
    file = _todos_path(path)
    try:
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(todos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise TodoError(f"cannot write {file}: {exc}") from exc


def add_todo(
    text: str,
    path: str | os.PathLike[str] | None = None,
    priority: str = DEFAULT_PRIORITY,
) -> dict[str, Any]:
    """Append a new todo and return it."""
    text = text.strip()
    if not text:
        raise TodoError("todo text cannot be empty")
    if priority not in PRIORITIES:
        raise TodoError(f"priority must be one of {', '.join(PRIORITIES)}")
    todos = load_todos(path)
    item = {"text": text, "done": False, "priority": priority}
    todos.append(item)
    save_todos(todos, path)
    return item


def set_done(index: int, done: bool = True, path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Mark the 1-based todo `index` as done or undone and return it."""
    todos = load_todos(path)
    item = _get(todos, index, path)
    item["done"] = done
    save_todos(todos, path)
    return item


def remove_todo(index: int, path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Delete the 1-based todo `index` and return it."""
    todos = load_todos(path)
    _get(todos, index, path)
    removed = todos.pop(index - 1)
    save_todos(todos, path)
    return removed


def clear_todos(path: str | os.PathLike[str] | None = None) -> int:
    """Remove every todo and return how many were removed."""
    count = len(load_todos(path))
    save_todos([], path)
    return count


def _get(todos: list[dict[str, Any]], index: int, path: Any = None) -> dict[str, Any]:
    if not 1 <= index <= len(todos):
        raise TodoError(f"no todo with number {index} (there are {len(todos)})")
    return todos[index - 1]


def format_list(todos: list[dict[str, Any]], show_all: bool = False) -> str:
    """Render todos as one line each with a 1-based number."""
    lines = []
    for i, item in enumerate(todos, start=1):
        if item["done"] and not show_all:
            continue
        box = "[x]" if item["done"] else "[ ]"
        priority = item.get("priority", DEFAULT_PRIORITY)
        lines.append(f"{i:>3}. {box} [{priority}] {item['text']}")
    if not lines:
        return "Nothing to do." if not todos else "Nothing left to do."
    pending = sum(1 for item in todos if not item["done"])
    lines.append(f"\n{len(todos)} item(s), {pending} pending.")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="todo", description="A tiny command-line to-do list.")
    parser.add_argument("--file", help="path to the JSON file (default: $TODO_FILE or ~/.todo.json)")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="add a new todo item")
    add.add_argument("text", nargs="+", help="what the todo is about")
    add.add_argument(
        "-p",
        "--priority",
        choices=PRIORITIES,
        default=DEFAULT_PRIORITY,
        help="priority of the todo (default: medium)",
    )

    listing = sub.add_parser("list", help="list todos")
    listing.add_argument("--all", action="store_true", help="include completed todos")

    for name in ("done", "undone", "remove"):
        cmd = sub.add_parser(name, help=f"{name} a todo by its number")
        cmd.add_argument("index", type=int)

    sub.add_parser("clear", help="remove every todo")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    path = args.file
    try:
        if args.command == "add":
            item = add_todo(" ".join(args.text), path, priority=args.priority)
            print(f"Added: {item['text']}")
        elif args.command == "list":
            print(format_list(load_todos(path), show_all=args.all))
        elif args.command == "done":
            item = set_done(args.index, True, path)
            print(f"Done: {item['text']}")
        elif args.command == "undone":
            item = set_done(args.index, False, path)
            print(f"Not done: {item['text']}")
        elif args.command == "remove":
            item = remove_todo(args.index, path)
            print(f"Removed: {item['text']}")
        elif args.command == "clear":
            print(f"Cleared {clear_todos(path)} todo(s).")
        else:  # pragma: no cover - argparse enforces the choices
            parser.error(f"unknown command: {args.command}")
    except TodoError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
