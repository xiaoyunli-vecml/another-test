"""Unit tests for todo.py. Run with: python -m unittest -v test_todo.py"""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import todo


class TodoStorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "todos.json"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_missing_file_loads_as_empty(self) -> None:
        self.assertEqual(todo.load_todos(self.path), [])

    def test_add_and_load(self) -> None:
        todo.add_todo("buy milk", self.path)
        todo.add_todo("walk dog", self.path)
        self.assertEqual(
            todo.load_todos(self.path),
            [
                {"text": "buy milk", "done": False, "priority": "medium"},
                {"text": "walk dog", "done": False, "priority": "medium"},
            ],
        )
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))[0]["text"], "buy milk")

    def test_add_strips_whitespace_and_rejects_empty(self) -> None:
        self.assertEqual(todo.add_todo("  spaced  ", self.path)["text"], "spaced")
        with self.assertRaises(todo.TodoError):
            todo.add_todo("   ", self.path)
        self.assertEqual(len(todo.load_todos(self.path)), 1)

    def test_set_done_and_undone(self) -> None:
        todo.add_todo("a", self.path)
        todo.add_todo("b", self.path)
        todo.set_done(2, True, self.path)
        self.assertEqual([t["done"] for t in todo.load_todos(self.path)], [False, True])
        todo.set_done(2, False, self.path)
        self.assertEqual([t["done"] for t in todo.load_todos(self.path)], [False, False])

    def test_out_of_range_raises(self) -> None:
        todo.add_todo("a", self.path)
        for index in (0, 2, -1):
            with self.assertRaises(todo.TodoError):
                todo.set_done(index, True, self.path)
        with self.assertRaises(todo.TodoError):
            todo.remove_todo(5, self.path)
        self.assertEqual(len(todo.load_todos(self.path)), 1)

    def test_remove(self) -> None:
        for text in ("a", "b", "c"):
            todo.add_todo(text, self.path)
        removed = todo.remove_todo(2, self.path)
        self.assertEqual(removed["text"], "b")
        self.assertEqual([t["text"] for t in todo.load_todos(self.path)], ["a", "c"])

    def test_clear(self) -> None:
        todo.add_todo("a", self.path)
        todo.add_todo("b", self.path)
        self.assertEqual(todo.clear_todos(self.path), 2)
        self.assertEqual(todo.load_todos(self.path), [])
        self.assertEqual(todo.clear_todos(self.path), 0)

    def test_corrupt_file_raises(self) -> None:
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(todo.TodoError):
            todo.load_todos(self.path)
        self.path.write_text('{"a": 1}', encoding="utf-8")
        with self.assertRaises(todo.TodoError):
            todo.load_todos(self.path)

    def test_creates_parent_directories(self) -> None:
        nested = Path(self.tmp.name) / "deep" / "dir" / "todos.json"
        todo.add_todo("nested", nested)
        self.assertEqual(todo.load_todos(nested)[0]["text"], "nested")

    def test_format_list_hides_done_unless_all(self) -> None:
        todo.add_todo("open", self.path)
        todo.add_todo("closed", self.path)
        todo.set_done(2, True, self.path)
        todos = todo.load_todos(self.path)

        pending = todo.format_list(todos)
        self.assertIn("[ ] [medium] open", pending)
        self.assertNotIn("closed", pending)
        self.assertIn("2 item(s), 1 pending.", pending)

        everything = todo.format_list(todos, show_all=True)
        self.assertIn("[x] [medium] closed", everything)

    def test_format_list_empty(self) -> None:
        self.assertEqual(todo.format_list([]), "Nothing to do.")


class TodoCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name) / "todos.json")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def run_cli(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = todo.main(["--file", self.path, *args])
        return code, out.getvalue(), err.getvalue()

    def test_add_then_list(self) -> None:
        code, out, _ = self.run_cli("add", "buy", "milk")
        self.assertEqual(code, 0)
        self.assertIn("Added: buy milk", out)

        code, out, _ = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertIn("1. [ ] [medium] buy milk", out)

    def test_done_filter_and_undone(self) -> None:
        self.run_cli("add", "one")
        self.run_cli("add", "two")
        self.run_cli("done", "1")

        code, out, _ = self.run_cli("list")
        self.assertNotIn("one", out)
        code, out, _ = self.run_cli("list", "--all")
        self.assertIn("[x] [medium] one", out)

        self.run_cli("undone", "1")
        code, out, _ = self.run_cli("list")
        self.assertIn("[ ] [medium] one", out)

    def test_remove_and_clear(self) -> None:
        self.run_cli("add", "a")
        self.run_cli("add", "b")
        code, out, _ = self.run_cli("remove", "1")
        self.assertEqual(code, 0)
        self.assertIn("Removed: a", out)

        code, out, _ = self.run_cli("clear")
        self.assertIn("Cleared 1 todo(s).", out)
        code, out, _ = self.run_cli("list")
        self.assertEqual(out.strip(), "Nothing to do.")

    def test_invalid_index_reports_error(self) -> None:
        self.run_cli("add", "a")
        code, out, err = self.run_cli("done", "9")
        self.assertEqual(code, 1)
        self.assertIn("no todo with number 9", err)
        self.assertEqual(out, "")

    def test_empty_text_rejected(self) -> None:
        code, _, err = self.run_cli("add", "   ")
        self.assertEqual(code, 1)
        self.assertIn("cannot be empty", err)

    def test_priority_option(self) -> None:
        code, out, _ = self.run_cli("add", "pay rent", "--priority", "high")
        self.assertEqual(code, 0)
        code, out, _ = self.run_cli("list")
        self.assertIn("[high] pay rent", out)

    def test_priority_invalid(self) -> None:
        err = io.StringIO()
        with self.assertRaises(SystemExit) as ctx, redirect_stderr(err):
            todo.main(["--file", self.path, "add", "x", "--priority", "urgent"])
        self.assertNotEqual(ctx.exception.code, 0)
        self.assertIn("priority", err.getvalue())


if __name__ == "__main__":
    unittest.main()
