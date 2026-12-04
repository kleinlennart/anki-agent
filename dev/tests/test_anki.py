"""Offline unit tests for scripts/anki.py. No Anki needed: the API is replaced by a fake.

Run from the repo root: python3 -I -m unittest discover -s dev/tests
"""

import argparse
import contextlib
import importlib.util
import io
import json
import socket
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "plugins" / "anki-agent" / "skills" / "anki-agent" / "scripts" / "anki.py"
_spec = importlib.util.spec_from_file_location("anki", SCRIPT)
anki = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(anki)


def note(nid, **fields):
    return {"id": nid, "noteType": {"id": "1", "name": "Basic"}, "fields": fields, "tags": [], "cardIds": []}


class FakeApi:
    """Stands in for rpc(): a small collection plus canned answers per method."""

    def __init__(self, notes=(), handlers=None):
        self.notes = {n["id"]: n for n in notes}
        self.handlers = handlers or {}
        self.calls = []

    def __call__(self, method, params=None):
        params = params or {}
        self.calls.append((method, params))
        if method in self.handlers:
            return self.handlers[method](params)
        if method == "notes.search":
            return {"ids": list(self.notes), "nextCursor": None}
        if method == "notes.getMany":
            return {"items": [{"index": i, "result": self.notes[x]} for i, x in enumerate(params["ids"])]}
        if method == "notes.validateMany":
            ok = {"valid": True, "issues": [], "duplicateNoteIds": []}
            return {"items": [{"index": i, "result": ok} for i in range(len(params["notes"]))]}
        raise AssertionError(f"unexpected call {method}")

    def methods(self):
        return [m for m, _ in self.calls]


def run(func, args, api=None):
    """Run a command with a fake API; return (stdout rows, stderr, exit code)."""
    out, err, code = io.StringIO(), io.StringIO(), 0
    patch = mock.patch.object(anki, "rpc", api) if api else contextlib.nullcontext()
    with patch, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            func(args)
        except SystemExit as e:
            code = e.code
    rows = [json.loads(line) for line in out.getvalue().splitlines() if line.startswith("{")]
    return rows, err.getvalue(), code


class Workspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, data):
        path = self.dir / name
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return str(path)


class TextHelpers(unittest.TestCase):
    def test_plain(self):
        self.assertEqual(anki.plain("{{c1::Paris::capital}} is"), "Paris is")
        self.assertEqual(anki.plain("a<br>b&amp;c"), "a b&c")
        self.assertEqual(anki.plain("<div>x</div><div>y</div>"), "x y")
        self.assertEqual(anki.plain("[sound:a.mp3]word"), "word")

    def test_norm_key(self):
        self.assertEqual(anki.norm_key("Le Café!", set()), "le cafe")
        self.assertEqual(anki.norm_key("l'arbre", {"l"}), "arbre")
        self.assertEqual(anki.norm_key("<b>Der</b> Hund", {"der"}), "hund")

    def test_search_term_escapes(self):
        self.assertEqual(anki.search_term("note", 'a"b*c_d\\e'), '"note:a\\"b\\*c\\_d\\\\e"')

    def test_clip(self):
        self.assertEqual(anki.clip("abcdef", 4), "abc…")
        self.assertEqual(anki.clip("abc", 4), "abc")


class LoadJson(Workspace):
    def test_inline_file_and_jsonl(self):
        self.assertEqual(anki.load_json('{"a": 1}'), {"a": 1})
        self.assertEqual(anki.load_json("@" + self.write("p.json", {"b": 2})), {"b": 2})
        self.assertEqual(anki.load_json(self.write("p.jsonl", '{"x":1}\n\n{"x":2}\n')), [{"x": 1}, {"x": 2}])

    def test_missing_file_is_a_clean_usage_error(self):
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as e:
            anki.load_json("@" + str(self.dir / "missing.json"))
        self.assertEqual(e.exception.code, anki.EXIT_USAGE)
        self.assertIn("cannot read", err.getvalue())

    def test_invalid_json(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            anki.load_json("{nope")
        self.assertEqual(e.exception.code, anki.EXIT_USAGE)


class Transport(unittest.TestCase):
    def exit_code(self, effect):
        with mock.patch.object(anki.urllib.request, "urlopen", side_effect=effect), contextlib.redirect_stderr(
            io.StringIO()
        ), self.assertRaises(SystemExit) as e:
            anki.rpc("decks.list")
        return e.exception.code

    def test_unreachable(self):
        self.assertEqual(self.exit_code(urllib.error.URLError("refused")), anki.EXIT_UNREACHABLE)
        self.assertEqual(self.exit_code(ConnectionRefusedError()), anki.EXIT_UNREACHABLE)
        self.assertEqual(self.exit_code(socket.timeout("timed out")), anki.EXIT_UNREACHABLE)

    def test_refused(self):
        error = urllib.error.HTTPError(anki.ENDPOINT, 401, "Unauthorized", {}, None)
        self.assertEqual(self.exit_code(error), anki.EXIT_REFUSED)

    def reply(self, body):
        response = mock.MagicMock()
        response.__enter__.return_value = io.BytesIO(body)
        return mock.patch.object(anki.urllib.request, "urlopen", return_value=response)

    def test_not_json(self):
        with self.reply(b"<html>"), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            anki.rpc("decks.list")
        self.assertEqual(e.exception.code, anki.EXIT_UNREACHABLE)

    def test_result_and_error(self):
        with self.reply(b'{"jsonrpc":"2.0","id":1,"result":[1]}'):
            self.assertEqual(anki.rpc("decks.list"), [1])
        error = b'{"jsonrpc":"2.0","id":1,"error":{"code":-32602,"message":"bad"}}'
        with self.reply(error), self.assertRaises(anki.ApiError):
            anki.rpc("decks.list")


class Operations(unittest.TestCase):
    HANDLE = {"operationId": "op1", "method": "packages.export", "session": None}

    def states(self, *ops):
        seq = iter(ops)
        return FakeApi(handlers={"operations.get": lambda p: next(seq), "packages.export": lambda p: self.HANDLE})

    def test_waits_for_result(self):
        api = self.states({"state": "running"}, {"state": "waitingForUser"}, {"state": "succeeded", "result": 7})
        with mock.patch.object(anki, "rpc", api), mock.patch.object(anki.time, "sleep"), contextlib.redirect_stderr(
            io.StringIO()
        ) as err:
            self.assertEqual(anki.call("packages.export", {"deck": {"name": "D"}, "path": "out.apkg"}), 7)
        self.assertIn("waiting for the user", err.getvalue())

    def test_failed_operation_raises(self):
        api = self.states({"state": "failed", "error": {"code": 1, "message": "x"}})
        with mock.patch.object(anki, "rpc", api), self.assertRaises(anki.ApiError):
            anki.call("packages.export", {"deck": {"name": "D"}, "path": "out.apkg"})

    def test_no_wait_returns_handle(self):
        with mock.patch.object(anki, "rpc", self.states()):
            self.assertEqual(
                anki.call("packages.export", {"deck": {"name": "D"}, "path": "out.apkg"}, no_wait=True), self.HANDLE
            )

    def test_timeout(self):
        api = FakeApi(handlers={"operations.get": lambda p: {"state": "running"}})
        clock = iter([0, 0, 10])
        with mock.patch.object(anki, "rpc", api), mock.patch.object(anki.time, "sleep"), mock.patch.object(
            anki.time, "monotonic", lambda: next(clock)
        ), contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as e:
            anki.wait(self.HANDLE, timeout=5)
        self.assertEqual(e.exception.code, anki.EXIT_TIMEOUT)

    def test_is_handle_needs_the_exact_shape(self):
        self.assertTrue(anki.is_handle(self.HANDLE, "packages.export"))
        self.assertFalse(anki.is_handle(self.HANDLE, "decks.list"))
        self.assertFalse(anki.is_handle({**self.HANDLE, "extra": 1}, "packages.export"))


class Batch(Workspace):
    def test_chunks_of_100_keep_global_indices(self):
        commands = [{"method": "decks.list", "params": {}} for _ in range(150)]

        def execute(params):
            items = [{"index": i, "method": c["method"], "result": []} for i, c in enumerate(params["commands"])]
            items[-1] = {"index": items[-1]["index"], "method": "decks.list", "error": {"code": 1, "message": "x"}}
            return {"items": items}

        api = FakeApi(handlers={"api.execute": execute})
        args = argparse.Namespace(file=self.write("b.json", commands), timeout=5, brief=False, width=160)
        rows, err, code = run(anki.cmd_batch, args, api)
        self.assertEqual([len(p["commands"]) for m, p in api.calls], [100, 50])
        self.assertEqual([r["i"] for r in rows], list(range(150)))
        self.assertEqual([r["i"] for r in rows if "error" in r], [99, 149])
        self.assertIn("148 ok, 2 failed", err)
        self.assertEqual(code, anki.EXIT_API)


def card(cid, nid, fsrs=None, reps=3):
    scheduling = {"queue": "review", "repetitions": reps, "lapses": 1, "sm2EasePermille": 2500, "fsrsMemory": fsrs}
    return {
        "id": cid,
        "noteId": nid,
        "deck": {"id": "1", "name": "Default"},
        "templateIndex": 0,
        "scheduling": scheduling,
    }


class Current(unittest.TestCase):
    IDLE = {"active": False, "card": None, "rendered": None, "side": "none", "stateToken": None, "answers": []}
    args = argparse.Namespace(limit=2, width=500)

    def test_reviewer_card(self):
        state = dict(self.IDLE, active=True, side="answer", card=card("c1", "n1", {"difficulty": 7.04}))
        api = FakeApi([note("n1", Front="<b>Q</b>", Back="A")], {"reviewer.get": lambda p: state})
        rows, _, code = run(anki.cmd_current, self.args, api)
        self.assertEqual(code, 0)
        self.assertEqual(api.methods(), ["reviewer.get", "notes.getMany"])
        self.assertEqual(rows[0]["side"], "answer")
        self.assertEqual(rows[0]["fields"], {"Front": "Q", "Back": "A"})
        self.assertEqual(rows[0]["cards"][0]["difficulty"], 0.67)

    def test_browser_selection_is_capped(self):
        notes = [dict(note(f"n{i}", Front=str(i)), cardIds=[f"c{i}"]) for i in range(3)]
        selection = {"open": True, "selectedNoteIds": ["n0", "n1", "n2"], "selectedCardIds": []}
        handlers = {
            "reviewer.get": lambda p: self.IDLE,
            "browser.getSelection": lambda p: selection,
            "cards.getMany": lambda p: {
                "items": [{"index": i, "result": card(c, "n" + c[1:])} for i, c in enumerate(p["ids"])]
            },
        }
        api = FakeApi(notes, handlers)
        rows, err, code = run(anki.cmd_current, self.args, api)
        self.assertEqual(code, 0)
        self.assertEqual([(r["source"], r["id"]) for r in rows], [("browser", "n0"), ("browser", "n1")])
        self.assertEqual(api.calls[-1], ("cards.getMany", {"ids": ["c0", "c1"]}))
        self.assertEqual([c["id"] for c in rows[1]["cards"]], ["c1"])
        self.assertEqual(rows[1]["cards"][0]["ease"], 2.5)
        self.assertIn("2 of 3", err)

    def test_nothing_on_screen(self):
        selection = {"open": False, "selectedNoteIds": [], "selectedCardIds": []}
        api = FakeApi(handlers={"reviewer.get": lambda p: self.IDLE, "browser.getSelection": lambda p: selection})
        rows, err, code = run(anki.cmd_current, self.args, api)
        self.assertEqual((rows, code), ([], anki.EXIT_API))
        self.assertIn("no card in the reviewer or browser", err)


class Find(unittest.TestCase):
    def test_stats_group_cards_by_note(self):
        notes = [dict(note("n1", Front="a"), cardIds=["c1", "c2"]), dict(note("n2", Front="b"), cardIds=["c3"])]
        owner = {"c1": "n1", "c2": "n1", "c3": "n2"}
        handlers = {
            "cards.getMany": lambda p: {
                "items": [{"index": i, "result": card(c, owner[c])} for i, c in enumerate(p["ids"])]
            }
        }
        args = argparse.Namespace(query="deck:X", fields=None, stats=True, limit=50, width=120)
        rows, _, code = run(anki.cmd_find, args, FakeApi(notes, handlers))
        self.assertEqual(code, 0)
        self.assertEqual([[c["id"] for c in r["cards"]] for r in rows], [["c1", "c2"], ["c3"]])

    def test_no_stats_no_card_calls(self):
        api = FakeApi([note("n1", Front="a")])
        rows, _, _ = run(
            anki.cmd_find, argparse.Namespace(query="", fields=None, stats=False, limit=50, width=120), api
        )
        self.assertNotIn("cards", rows[0])
        self.assertEqual(api.methods(), ["notes.search", "notes.getMany"])


class Decks(unittest.TestCase):
    DECKS = [
        {"id": "1", "name": "b", "kind": "normal", "presetId": "1"},
        {"id": "2", "name": "A::y::deep", "kind": "normal", "presetId": "1"},
        {"id": "3", "name": "A::x", "kind": "filtered", "presetId": None},
    ]

    def tree(self, prefix=None, depth=None):
        out, err = io.StringIO(), io.StringIO()
        api = FakeApi(handlers={"decks.list": lambda p: self.DECKS})
        with mock.patch.object(anki, "rpc", api), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                anki.cmd_decks(argparse.Namespace(prefix=prefix, depth=depth))
            except SystemExit as e:
                return e.code
        return out.getvalue().splitlines()

    def test_full_tree_adds_missing_parents_and_sorts(self):
        self.assertEqual(self.tree(), ["A", "  x (filtered)", "  y", "    deep", "b"])

    def test_prefix_and_depth(self):
        self.assertEqual(self.tree("a"), ["A", "  x (filtered)", "  y", "    deep"])
        self.assertEqual(self.tree("A::y"), ["A::y", "  deep"])
        self.assertEqual(self.tree(depth=0), ["A (+3)", "b"])
        self.assertEqual(self.tree("A", depth=1), ["A", "  x (filtered)", "  y (+1)"])

    def test_unknown_prefix(self):
        self.assertEqual(self.tree("Nope"), anki.EXIT_API)


class Preflight(Workspace):
    COLLECTION = [
        note("10", Front="der Hund", Back="the dog"),
        note("11", Front="a tool", Back="ein Werkzeug"),
        note("12", Front="Schmetterling", Back="butterfly", Source="campbell ch3"),
    ]

    def preflight(self, candidates, **options):
        args = argparse.Namespace(
            file=self.write("n.json", candidates),
            query="",
            ignore=options.get("ignore"),
            fields=options.get("fields"),
            max_words=6,
            similarity=0.85,
            max_matches=5,
            no_validate=options.get("no_validate", False),
        )
        api = options.get("api") or FakeApi(self.COLLECTION)
        rows, err, code = run(anki.cmd_preflight, args, api)
        self.assertEqual(code, 0, err)
        return {r["i"]: r for r in rows}, err, api

    @staticmethod
    def basic(front, back, **extra):
        return {"noteType": {"name": "Basic"}, "deck": {"name": "D"}, "fields": {"Front": front, "Back": back, **extra}}

    def kinds(self, row):
        return {(m["kind"], m["noteId"]) for m in row.get("matches", [])}

    def test_terms(self):
        rows, _, api = self.preflight(["Hund", "the tool", "butterfy", "Katze"], ignore="der,the")
        self.assertIn(("same", "10"), self.kinds(rows[0]))  # article ignored
        self.assertIn(("contains", "11"), self.kinds(rows[1]))  # "tool" inside "a tool"
        self.assertIn(("similar", "12"), self.kinds(rows[2]))  # typo
        self.assertNotIn(3, rows)
        self.assertNotIn("notes.validateMany", api.methods())  # plain terms are not validated

    def test_reverse_card_is_found(self):
        rows, _, _ = self.preflight([self.basic("the dog", "Hund")], ignore="der,the")
        self.assertEqual(
            {(m["field"], m["theirField"]) for m in rows[0]["matches"]}, {("Front", "Back"), ("Back", "Front")}
        )

    def test_duplicates_within_the_batch(self):
        rows, _, _ = self.preflight(
            [self.basic("Katze", "cat"), self.basic("Maus", "mouse"), self.basic("cat", "Katze")]
        )
        self.assertEqual(rows[0]["sameAsInBatch"], [2])
        self.assertEqual(rows[2]["sameAsInBatch"], [0])
        self.assertNotIn(1, rows)

    def test_shared_source_is_context_not_a_duplicate(self):
        batch = [
            self.basic(f, b, Source="campbell ch3") for f, b in [("mitosis", "x"), ("ATP", "y"), ("ribosome", "z")]
        ]
        rows, err, _ = self.preflight(batch)
        self.assertEqual(rows, {})
        self.assertIn("not compared, same value in most candidates: Source", err)

    def test_native_validation_maps_issues(self):
        def validate(params):
            bad = {"valid": False, "issues": [{"type": "duplicate", "message": "dup"}], "duplicateNoteIds": ["10"]}
            ok = {"valid": True, "issues": [], "duplicateNoteIds": []}
            return {"items": [{"index": 0, "result": ok}, {"index": 1, "result": bad}]}

        api = FakeApi(self.COLLECTION, {"notes.validateMany": validate})
        rows, _, _ = self.preflight([self.basic("Igel", "hedgehog"), self.basic("der Hund", "the dog")], api=api)
        self.assertEqual(rows[1]["exactDuplicateOf"], ["10"])
        sent = dict(api.calls)["notes.validateMany"]["notes"]
        self.assertEqual(sent[0]["duplicates"], {"scope": "collection", "acrossNoteTypes": True})

    def test_note_without_note_type_is_reported_and_others_still_validated(self):
        missing = {"deck": {"name": "D"}, "fields": {"Front": "Igel", "Back": "hedgehog"}}
        rows, _, api = self.preflight([self.basic("Fuchs", "fox"), missing])
        self.assertEqual(rows[1]["error"], "no noteType: not validated")
        self.assertEqual(len(dict(api.calls)["notes.validateMany"]["notes"]), 1)


class HelpRendering(unittest.TestCase):
    def test_object_signature(self):
        schema = {
            "type": "object",
            "properties": {
                "from": {"type": "string"},
                "allNotes": {"type": "boolean", "default": False},
                "session": {"type": "string"},
            },
            "required": ["from"],
            "oneOf": [{"required": ["noteIds"]}, {"required": ["allNotes"]}],
        }
        self.assertEqual(
            anki.render(schema, []), "{from: str, allNotes?: bool = false} (exactly one of: noteIds | allNotes)"
        )

    def test_refs_are_collected(self):
        refs = []
        self.assertEqual(anki.render({"type": "array", "items": {"$ref": "#/$defs/NoteInput"}}, refs), "NoteInput[]")
        self.assertEqual(refs, ["NoteInput"])


if __name__ == "__main__":
    unittest.main()
