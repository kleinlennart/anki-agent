#!/usr/bin/env python3
"""Compact AnkiConnect API v1 client for coding agents. Standard library only.

Run with: python3 -I anki.py <command> ...   (see `anki.py -h`)

Environment:
  ANKI_CONNECT_URL      default http://127.0.0.1:8765/api/v1
  ANKI_CONNECT_API_KEY  set if AnkiConnect's apiKey is configured

Exit codes: 0 ok, 1 the API rejected the call (or a batch item failed, or `current`
found no card on screen), 2 usage or
input error, 3 operation still running at timeout, 4 AnkiConnect unreachable,
5 request refused by AnkiConnect (API key, origin, size).
"""

import argparse
import html
import itertools
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

ENDPOINT = os.environ.get("ANKI_CONNECT_URL", "http://127.0.0.1:8765/api/v1").rstrip("/")
if not ENDPOINT.endswith("/api/v1"):
    ENDPOINT += "/api/v1"
API_KEY = os.environ.get("ANKI_CONNECT_API_KEY") or None
OWNER_MARKER = "/* created-by: anki-agent */"
CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "anki-agent"
PAGE = 1000  # API maximum page size
CHUNK = 500  # ids per getMany request
EXIT_API, EXIT_USAGE, EXIT_TIMEOUT, EXIT_UNREACHABLE, EXIT_REFUSED = 1, 2, 3, 4, 5
_ids = itertools.count(1)


class ApiError(Exception):
    def __init__(self, error):
        super().__init__(error.get("message", "error"))
        self.error = error


def fail(message, code=EXIT_USAGE):
    print(f"error: {message}", file=sys.stderr)
    sys.exit(code)


# --- transport ----------------------------------------------------------------


def rpc(method, params=None):
    rid = next(_ids)
    body = json.dumps({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    request = urllib.request.Request(ENDPOINT, body.encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as e:
        reasons = {
            401: "invalid or missing API key (set ANKI_CONNECT_API_KEY)",
            403: "origin rejected by AnkiConnect",
            413: "request body too large",
        }
        fail(f"HTTP {e.code}: {reasons.get(e.code, e.reason)}", EXIT_REFUSED)
    except OSError as e:  # URLError, refused connections, and socket.timeout on Python < 3.10
        fail(f"cannot reach AnkiConnect at {ENDPOINT} ({e}). Is Anki running with the add-on?", EXIT_UNREACHABLE)
    except ValueError:  # the reply was not JSON
        fail(f"{ENDPOINT} did not answer with JSON-RPC. Check ANKI_CONNECT_URL.", EXIT_UNREACHABLE)
    if "error" in reply:
        raise ApiError(reply["error"])
    return reply["result"]


def is_handle(result, method):
    return (
        isinstance(result, dict)
        and set(result) == {"operationId", "method", "session"}
        and result.get("method") == method
    )


def wait(handle, timeout=300):
    deadline, delay, told = time.monotonic() + timeout, 0.2, False
    while True:
        op = rpc("operations.get", {"operationId": handle["operationId"]})
        state = op["state"]
        if state == "succeeded":
            return op["result"]
        if state in ("failed", "cancelled"):
            raise ApiError(op["error"])
        if state == "waitingForUser" and not told:
            print("waiting for the user to act in Anki...", file=sys.stderr)
            told = True
        if time.monotonic() > deadline:
            fail(f"operation still {state} after {timeout}s; handle: {json.dumps(handle)}", EXIT_TIMEOUT)
        time.sleep(delay)
        delay = min(delay * 1.5, 2)


def call(method, params=None, no_wait=False, timeout=300):
    result = rpc(method, params)
    if not no_wait and is_handle(result, method):
        result = wait(result, timeout)
    return result


def ids_for(kind, query):
    """All note or card ids matching an Anki search."""
    out, cursor = [], None
    while True:
        params = {"query": query, "limit": PAGE}
        if cursor:
            params["cursor"] = cursor
        page = rpc(f"{kind}.search", params)
        out += page["ids"]
        cursor = page["nextCursor"]
        if not cursor:
            return out


def get_notes(ids):
    for start in range(0, len(ids), CHUNK):
        for item in rpc("notes.getMany", {"ids": ids[start : start + CHUNK]})["items"]:
            if "result" in item:
                yield item["result"]


# --- text helpers -------------------------------------------------------------

CLOZE = re.compile(r"\{\{c\d+::(.*?)(?:::[^}]*)?\}\}", re.S)
BREAK = re.compile(r"<br\s*/?>|</(?:div|p|li|tr)>", re.I)


def plain(value):
    """Readable text of field HTML: no tags, sounds or cloze markup."""
    value = CLOZE.sub(r"\1", value)
    value = re.sub(r"\[sound:[^\]]*\]", " ", value)
    value = BREAK.sub(" ", value)
    value = html.unescape(re.sub(r"<[^>]+>", "", value))
    return " ".join(value.split())


def norm_key(value, ignore):
    text = unicodedata.normalize("NFKD", plain(value).casefold())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^\w\s]|_", " ", text)
    return " ".join(w for w in text.split() if w not in ignore)


def clip(text, width):
    return text if len(text) <= width else text[: width - 1] + "…"


def brief(obj, width=160):
    if isinstance(obj, str):
        return clip(plain(obj), width)
    if isinstance(obj, list):
        return [brief(v, width) for v in obj]
    if isinstance(obj, dict):
        return {k: brief(v, width) for k, v in obj.items()}
    return obj


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))


def load_json(arg):
    """Inline JSON, '-' for stdin, or @path / path to a .json/.jsonl file."""
    if arg is None:
        return {}
    if arg == "-":
        text = sys.stdin.read()
    elif arg.startswith("@") or (not arg.lstrip().startswith(("{", "[")) and Path(arg).is_file()):
        path = Path(arg.lstrip("@"))
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            fail(f"cannot read {path}: {e.strerror or e}")
        if path.suffix == ".jsonl":
            return [json.loads(line) for line in text.splitlines() if line.strip()]
    else:
        text = arg
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        fail(f"invalid JSON: {e}")


def search_term(prefix, name):
    escaped = re.sub(r'([\\"*_])', r"\\\1", name)
    return f'"{prefix}:{escaped}"'


# --- commands -----------------------------------------------------------------


def cmd_call(a):
    result = call(a.method, load_json(a.params), a.no_wait, a.timeout)
    emit(brief(result, a.width) if a.brief else result)


def cmd_batch(a):
    data = load_json(a.file)
    commands = data.get("commands", []) if isinstance(data, dict) else data
    failed = 0
    for start in range(0, len(commands), 100):
        chunk = commands[start : start + 100]
        result = call("api.execute", {"commands": chunk}, timeout=a.timeout)
        for item in result["items"]:
            row = {"i": start + item["index"], "method": item["method"]}
            if "error" in item:
                failed += 1
                row["error"] = item["error"]
            else:
                row["result"] = brief(item["result"], a.width) if a.brief else item["result"]
            emit(row)
    print(f"{len(commands) - failed} ok, {failed} failed", file=sys.stderr)
    sys.exit(EXIT_API if failed else 0)


TRIVIAL = {"EntityId": "id", "SessionId": "session", "Timestamp": "timestamp", "Error": "Error"}
PRIMITIVE = {"string": "str", "integer": "int", "number": "num", "boolean": "bool", "null": "null"}


def render(schema, refs):
    """JSON Schema -> short TypeScript-like signature; collects referenced type names."""
    if not isinstance(schema, dict) or not schema:
        return "any"
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[1]
        if name in TRIVIAL:
            return TRIVIAL[name]
        if name not in refs:
            refs.append(name)
        return name
    if "const" in schema:
        return json.dumps(schema["const"])
    if "enum" in schema:
        return "|".join(json.dumps(v) for v in schema["enum"])
    if "properties" in schema:
        return render_object(schema, refs) + constraint_note(schema)
    for key in ("oneOf", "anyOf"):
        if key in schema:
            return " | ".join(render(s, refs) for s in schema[key])
    if "allOf" in schema:
        return " & ".join(render(s, refs) for s in schema["allOf"] if "if" not in s)
    kind = schema.get("type")
    if isinstance(kind, list):
        return "|".join(PRIMITIVE.get(k, k) for k in kind)
    if kind == "array":
        inner = render(schema.get("items", {}), refs)
        inner = f"({inner})" if " " in inner or "|" in inner else inner
        return inner + "[]" + limits(schema, "minItems", "maxItems")
    if kind == "object":
        extra = schema.get("additionalProperties")
        return "{[k]: " + render(extra, refs) + "}" if isinstance(extra, dict) else "{}"
    return PRIMITIVE.get(kind, "any") + limits(schema, "minimum", "maximum")


def render_object(schema, refs):
    required = set(schema.get("required", []))
    parts = []
    for name, sub in schema["properties"].items():
        if name == "session":
            continue  # every collection method accepts an optional session
        text = f"{name}{'' if name in required else '?'}: {render(sub, refs)}"
        if "default" in sub:
            text += f" = {json.dumps(sub['default'], ensure_ascii=False)}"
        parts.append(text)
    return "{" + ", ".join(parts) + "}"


def constraint_note(schema):
    """Describe oneOf/anyOf variants that only constrain which properties are present."""
    for key, word in (("oneOf", "exactly one of"), ("anyOf", "at least one of")):
        variants = schema.get(key)
        if variants and all("required" in v for v in variants):
            return f" ({word}: " + " | ".join("+".join(v["required"]) for v in variants) + ")"
    return ""


def limits(schema, low, high):
    lo, hi = schema.get(low), schema.get(high)
    if hi is not None:
        return f"<{lo if lo is not None else ''}..{hi}>"
    return ""


def cmd_help(a):
    desc = rpc("api.describe")
    schema, methods = desc["schema"], desc["schema"]["x-methods"]
    available = {m["name"]: m for m in desc["methods"]}
    target = a.target or ""
    if target in methods:
        return help_method(target, methods[target], available.get(target, {}), schema, a.depth)
    names = sorted(n for n in methods if n.startswith(target + ".")) if target else []
    if names:
        for n in names:
            m = methods[n]
            mark = "" if available.get(n, {}).get("available", True) else "  [unavailable]"
            print(f"{n}  {m['effect']}/{m['completion']}  {m['summary']}{mark}")
        return
    if target:
        close = sorted(n for n in methods if target.lower() in n.lower())
        fail(f"no method or namespace '{target}'" + (f"; did you mean: {', '.join(close)}" if close else ""))
    spaces = {}
    for n in methods:
        spaces.setdefault(n.rsplit(".", 1)[0], []).append(n.rsplit(".", 1)[1])
    print(f"AnkiConnect API v1 on Anki {desc['ankiVersion']} ({len(methods)} methods)")
    for space, members in sorted(spaces.items()):
        print(f"  {space}: {', '.join(members)}")
    off = [n for n, m in available.items() if not m.get("available", True)]
    if off:
        print("unavailable here: " + ", ".join(off))
    print("next: help <namespace> | help <method>")


def help_method(name, m, avail, schema, depth):
    defs, refs = schema["$defs"], []
    print(f"{name}  effect={m['effect']} completion={m['completion']} undo={m['undo']} scope={m['scope']}")
    print(m["summary"])
    if m.get("notes"):
        print("notes: " + m["notes"])
    if not avail.get("available", True):
        print(f"UNAVAILABLE: {avail.get('reason')}")
    params = defs[m["params"]["$ref"].rsplit("/", 1)[1]]
    print("params: " + render(params, refs))
    if "operationResult" in m:
        print("returns: operation handle (anki.py waits); final: " + render(m["operationResult"], refs))
    else:
        print("returns: " + render(m["result"], refs))
    seen = 0
    while seen < len(refs) and seen < depth:
        ref = refs[seen]
        print(f"  {ref} = {render(defs[ref], refs)}")
        seen += 1
    if seen < len(refs):
        print(f"  (not expanded: {', '.join(refs[seen:])}; use --depth)")
    print("errors: " + ", ".join(m["errors"]))
    for ex in schema.get("x-examples", []):
        if ex.get("method") == name:
            print("example params: " + json.dumps(ex["request"].get("params", {}), ensure_ascii=False))
            break


def cmd_count(a):
    print(len(ids_for(a.kind, a.query)))


def note_row(note, width, wanted=None):
    fields = {k: clip(plain(v), width) for k, v in note["fields"].items() if wanted is None or k in wanted}
    return {"id": note["id"], "type": note["noteType"]["name"], "tags": note["tags"], "fields": fields}


def card_stats(card):
    s = card["scheduling"]
    row = {"id": card["id"], "deck": card["deck"]["name"], "template": card["templateIndex"], "queue": s["queue"]}
    row.update(reps=s["repetitions"], lapses=s["lapses"])
    if s["fsrsMemory"]:
        row["difficulty"] = round((s["fsrsMemory"]["difficulty"] - 1) / 9, 2)  # 0-1, as in prop:d
    elif s["repetitions"]:
        row["ease"] = s["sm2EasePermille"] / 1000
    return row


def stats_by_note(card_ids):
    """card_stats rows of these cards, grouped by note id."""
    out = {}
    for start in range(0, len(card_ids), CHUNK):
        for item in rpc("cards.getMany", {"ids": card_ids[start : start + CHUNK]})["items"]:
            if "result" in item:
                out.setdefault(item["result"]["noteId"], []).append(card_stats(item["result"]))
    return out


def cmd_find(a):
    ids = rpc("notes.search", {"query": a.query, "limit": min(a.limit, PAGE)})["ids"]
    wanted = set(a.fields.split(",")) if a.fields else None
    notes = list(get_notes(ids[: a.limit]))
    stats = stats_by_note([c for n in notes for c in n["cardIds"]]) if a.stats else None
    for note in notes:
        row = note_row(note, a.width, wanted)
        if stats is not None:
            row["cards"] = stats.get(note["id"], [])
        emit(row)


def cmd_current(a):
    """The note on screen: the reviewer's card, else the notes selected in the browser."""
    state = rpc("reviewer.get")
    if state["active"] and state["card"]:
        card = state["card"]
        head, note_ids = {"source": "reviewer", "side": state["side"]}, [card["noteId"]]
        stats = {card["noteId"]: [card_stats(card)]}
    else:
        browser = rpc("browser.getSelection")
        head, note_ids = {"source": "browser"}, list(dict.fromkeys(browser["selectedNoteIds"]))
        if not note_ids:
            fail("no card in the reviewer or browser: ask the user to open one", EXIT_API)
        if len(note_ids) > a.limit:
            print(f"showing {a.limit} of {len(note_ids)} selected notes (--limit)", file=sys.stderr)
            note_ids = note_ids[: a.limit]
    notes = list(get_notes(note_ids))
    if head["source"] == "browser":  # the selected cards, or every card of the selected notes
        stats = stats_by_note(browser["selectedCardIds"] or [c for n in notes for c in n["cardIds"]])
    for note in notes:
        emit({**head, **note_row(note, a.width), "cards": stats.get(note["id"], [])})


def cmd_decks(a):
    """Deck names as an indented tree: one leaf name per line, filtered decks marked."""
    kinds = {}
    for deck in rpc("decks.list"):
        parts = deck["name"].split("::")
        for i in range(1, len(parts)):  # parents are decks too, even if not listed
            kinds.setdefault("::".join(parts[:i]), "normal")
        kinds[deck["name"]] = deck["kind"]
    base = a.prefix.split("::") if a.prefix else []
    key = [p.casefold() for p in base]
    names = sorted(
        (n.split("::") for n in kinds if [p.casefold() for p in n.split("::")[: len(base)]] == key),
        key=lambda parts: [p.casefold() for p in parts],
    )
    if not names:
        fail(f"no deck named {a.prefix!r}", EXIT_API)
    for parts in names:
        depth = len(parts) - max(len(base), 1)
        if a.depth is not None and depth > a.depth:
            continue
        label = "::".join(parts) if depth == 0 else parts[-1]
        if kinds["::".join(parts)] != "normal":
            label += f" ({kinds['::'.join(parts)]})"
        if a.depth is not None and depth == a.depth:
            hidden = sum(len(n) > len(parts) and n[: len(parts)] == parts for n in names)
            label += f" (+{hidden})" if hidden else ""
        print("  " * depth + label)


def candidate_texts(item, fields):
    if isinstance(item, str):
        return {"term": item}
    values = item.get("fields", item)
    return {k: v for k, v in values.items() if isinstance(v, str) and (fields is None or k in fields)}


def shared_context(notes, fields, ignore):
    """Field values repeated across most of a batch, such as a common Source: context, not content."""
    if len(notes) < 3:
        return set()
    counts = {}
    for item in notes:
        for name, value in candidate_texts(item, fields).items():
            key = (name, norm_key(value, ignore))
            counts[key] = counts.get(key, 0) + 1
    return {key for key, n in counts.items() if key[1] and n * 2 > len(notes)}


def cmd_preflight(a):
    data = load_json(a.file)
    notes = data.get("notes", []) if isinstance(data, dict) else data
    if not isinstance(notes, list):
        fail("expected notes.createMany params, a list of notes, or a list of terms")
    ignore = set(norm_key(w, set()) for w in (a.ignore or "").split(",") if w.strip())
    fields = set(a.fields.split(",")) if a.fields else None
    report = {i: {"i": i} for i in range(len(notes))}

    # 1. Native validation with a strict duplicate policy (exact first field, whole collection).
    inputs = [i for i, n in enumerate(notes) if isinstance(n, dict) and "noteType" in n]
    if inputs and not a.no_validate:
        validated = set(inputs)
        for i, n in enumerate(notes):
            if i not in validated and isinstance(n, dict):
                report[i]["error"] = "no noteType: not validated"
        strict = []
        for i in inputs:
            n = dict(notes[i])
            n.setdefault("duplicates", {"scope": "collection", "acrossNoteTypes": True})
            strict.append(n)
        for item in rpc("notes.validateMany", {"notes": strict})["items"]:
            row = report[inputs[item["index"]]]
            if "error" in item:
                row["error"] = item["error"]
            elif not item["result"]["valid"] or item["result"]["duplicateNoteIds"]:
                row["issues"] = [f"{x['type']}: {x['message']}" for x in item["result"]["issues"]]
                if item["result"]["duplicateNoteIds"]:
                    row["exactDuplicateOf"] = item["result"]["duplicateNoteIds"]

    # 2. Normalized match against every short field in the collection (catches reverse cards).
    exact, words, buckets, total = {}, {}, {}, 0
    for note in get_notes(ids_for("notes", a.query)):
        total += 1
        for fname, value in note["fields"].items():
            k = norm_key(value, ignore)
            if not k or len(k.split()) > a.max_words:
                continue
            hit = (note["id"], fname, clip(plain(value), 80))
            exact.setdefault(k, []).append(hit)
            for w in k.split():
                words.setdefault(w, set()).add(k)
            if len(k) >= 4:
                buckets.setdefault(k[:3], set()).add(k)

    context = shared_context(notes, fields, ignore)
    batch_keys = {}
    for i, item in enumerate(notes):
        matches = []
        for cfield, value in candidate_texts(item, fields).items():
            ck = norm_key(value, ignore)
            if not ck or len(ck.split()) > a.max_words or (cfield, ck) in context:
                continue
            batch_keys.setdefault(ck, []).append(i)
            found = {ck: "same"}
            padded = f" {ck} "
            for k in set().union(*(words.get(w, set()) for w in ck.split())):
                # either text contains the other as whole words: "tool" vs "a tool / the tools"
                if k != ck and (padded in f" {k} " or f" {k} " in padded):
                    found.setdefault(k, "contains")
            if len(ck) >= 4:
                for k in buckets.get(ck[:3], ()):
                    if k not in found and SequenceMatcher(None, ck, k).ratio() >= a.similarity:
                        found[k] = "similar"
            for k, kind in found.items():
                for nid, fname, text in exact.get(k, []):
                    matches.append({"kind": kind, "field": cfield, "noteId": nid, "theirField": fname, "text": text})
        if matches:
            order = {"same": 0, "contains": 1, "similar": 2}
            matches.sort(key=lambda m: (order[m["kind"]], len(m["text"])))
            report[i]["matches"] = matches[: a.max_matches]
            if len(matches) > a.max_matches:
                report[i]["moreMatches"] = len(matches) - a.max_matches
    for members in batch_keys.values():
        for i in members:
            others = [j for j in members if j != i]
            if others:
                report[i]["sameAsInBatch"] = sorted(set(report[i].get("sameAsInBatch", []) + others))

    flagged = [r for r in report.values() if len(r) > 1]
    for i, row in sorted(report.items()):
        if len(row) > 1:
            row["term"] = clip(" / ".join(plain(v) for v in candidate_texts(notes[i], fields).values()), 80)
            emit(row)
    print(f"{len(notes)} candidates checked against {total} notes; {len(flagged)} flagged", file=sys.stderr)
    if context:
        shared = ", ".join(sorted({name for name, _ in context}))
        print(f"not compared, same value in most candidates: {shared}", file=sys.stderr)


def cmd_notetype(a):
    nt = rpc("noteTypes.get", {"noteType": {"name": a.name}})
    owned = OWNER_MARKER in nt["css"]
    term = search_term("note", nt["name"])
    notes = len(ids_for("notes", term))
    reviewed = len(ids_for("cards", f"{term} -is:new"))
    out = {
        "id": nt["id"],
        "name": nt["name"],
        "kind": nt["kind"],
        "agentOwned": owned,
        "notes": notes,
        "reviewedCards": reviewed,
        "safeToEdit": owned and reviewed == 0,
        "fields": [f["name"] for f in nt["fields"]],
        "sortField": nt["sortField"],
        "templates": [t["name"] for t in nt["templates"]],
        "cssChars": len(nt["css"]),
    }
    if a.full:
        out["templates"] = [{k: t[k] for k in ("name", "questionHtml", "answerHtml")} for t in nt["templates"]]
        out["css"] = nt["css"]
    emit(out)


def cmd_backup(a):
    folder = CONFIG_DIR / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for deck in a.decks:
        safe = re.sub(r"[^\w.-]+", "_", deck).strip("_") or "deck"
        path = folder / f"{stamp}_{safe}.apkg"
        call(
            "packages.export", {"deck": {"name": deck}, "path": str(path), "includeScheduling": True}, timeout=a.timeout
        )
        emit({"deck": deck, "backup": str(path)})


# --- entry point --------------------------------------------------------------


def main():
    p = argparse.ArgumentParser(
        prog="anki.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("call", help="call one method; waits for operations")
    s.add_argument("method")
    s.add_argument("params", nargs="?", help="JSON, '-' for stdin, or @file.json")
    s.add_argument("--no-wait", action="store_true", help="return the operation handle")
    s.add_argument("--brief", action="store_true", help="strip HTML and clip long strings")
    s.add_argument("--width", type=int, default=160)
    s.add_argument("--timeout", type=int, default=300)
    s.set_defaults(run=cmd_call)

    s = sub.add_parser("batch", help="run [{method, params}, ...] in order via api.execute")
    s.add_argument("file", help="JSON list, {commands: [...]}, .jsonl, or '-'")
    s.add_argument("--brief", action="store_true")
    s.add_argument("--width", type=int, default=160)
    s.add_argument("--timeout", type=int, default=600)
    s.set_defaults(run=cmd_batch)

    s = sub.add_parser("help", help="live docs: namespaces, a namespace, or one method")
    s.add_argument("target", nargs="?")
    s.add_argument("--depth", type=int, default=8, help="referenced types to expand")
    s.set_defaults(run=cmd_help)

    s = sub.add_parser("count", help="count notes or cards matching an Anki search")
    s.add_argument("kind", choices=["notes", "cards"])
    s.add_argument("query")
    s.set_defaults(run=cmd_count)

    s = sub.add_parser("find", help="search notes; print compact plain-text rows")
    s.add_argument("query")
    s.add_argument("--fields", help="comma-separated field names to show")
    s.add_argument("--stats", action="store_true", help="add each card's deck, reps, lapses, difficulty or ease")
    s.add_argument("--limit", type=int, default=50)
    s.add_argument("--width", type=int, default=120)
    s.set_defaults(run=cmd_find)

    s = sub.add_parser("current", help="the note on screen: reviewer card, else browser selection")
    s.add_argument("--limit", type=int, default=20, help="most selected browser notes to show")
    s.add_argument("--width", type=int, default=500)
    s.set_defaults(run=cmd_current)

    s = sub.add_parser("decks", help="deck names as an indented tree")
    s.add_argument("prefix", nargs="?", help="only this deck and its subdecks")
    s.add_argument("--depth", type=int, help="subdeck levels to show; deeper ones are counted as (+n)")
    s.set_defaults(run=cmd_decks)

    s = sub.add_parser("preflight", help="validate new notes and find (near-)duplicates")
    s.add_argument("file", help="notes.createMany params, a list of NoteInput, or a list of terms")
    s.add_argument("--query", default="", help="limit the comparison to an Anki search (default: all)")
    s.add_argument("--ignore", help="comma-separated words to ignore, e.g. articles: der,die,das,to")
    s.add_argument("--fields", help="only compare these candidate fields")
    s.add_argument("--max-words", type=int, default=6, help="skip fields longer than this")
    s.add_argument("--similarity", type=float, default=0.85)
    s.add_argument("--max-matches", type=int, default=5)
    s.add_argument("--no-validate", action="store_true")
    s.set_defaults(run=cmd_preflight)

    s = sub.add_parser("notetype", help="fields, templates, usage and whether the agent may edit it")
    s.add_argument("name")
    s.add_argument("--full", action="store_true", help="include template HTML and CSS")
    s.set_defaults(run=cmd_notetype)

    s = sub.add_parser("backup", help="export decks with scheduling to ~/.config/anki-agent/backups")
    s.add_argument("decks", nargs="+")
    s.add_argument("--timeout", type=int, default=600)
    s.set_defaults(run=cmd_backup)

    a = p.parse_args()
    try:
        a.run(a)
    except ApiError as e:
        err = e.error
        kind = (err.get("data") or {}).get("type", "")
        details = (err.get("data") or {}).get("details")
        print(
            f"error {err.get('code')} {kind}: {err.get('message')}"
            + (f" {json.dumps(details, ensure_ascii=False)}" if details else ""),
            file=sys.stderr,
        )
        sys.exit(EXIT_API)


if __name__ == "__main__":
    main()
