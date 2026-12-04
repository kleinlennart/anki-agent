#!/usr/bin/env python3
"""Check that the skill only uses AnkiConnect API v1 methods and params that exist.

Static check (always): scans the shipped plugin and the dev tests for v1 method
names and literal params, and compares them with the pinned schema in
dev/anki-connect/api-v1.schema.json. Params are checked for unknown and missing
keys, recursively; value types and result fields are not checked.

Drift check (only if Anki is reachable): compares the running add-on's schema
from api.describe with the pinned one. Read-only.

Run from anywhere: python3 -I dev/check_api.py
Exit code 1 if the static check finds a problem. Drift is reported but does not fail.
"""

import ast
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "dev" / "anki-connect" / "api-v1.schema.json"
SCAN = [ROOT / "plugins", ROOT / "dev" / "tests"]
ENDPOINT = os.environ.get("ANKI_CONNECT_URL", "http://127.0.0.1:8765/api/v1").rstrip("/")
if not ENDPOINT.endswith("/api/v1"):
    ENDPOINT += "/api/v1"

METHOD = re.compile(r"\b([a-z][A-Za-z]*(?:\.[a-z][A-Za-z]*)+)\b")
MD_CALL = re.compile(r"\bcall ([a-z][\w.]+)(?: '(\{.*?\})'|(?=`))")
FILE_EXT = {"json", "jsonl", "py", "md", "apkg", "css", "js", "html", "txt"}


class Schema:
    def __init__(self, schema):
        self.defs = schema["$defs"]
        self.methods = schema["x-methods"]
        self.namespaces = {m.rsplit(".", 1)[0] for m in self.methods}

    def resolve(self, node):
        while isinstance(node, dict) and "$ref" in node and len(node) <= 2:
            node = {**self.defs[node["$ref"].rsplit("/", 1)[1]], **{k: v for k, v in node.items() if k != "$ref"}}
        return node

    def params(self, method):
        return self.resolve(self.methods[method]["params"])

    def problems(self, value, node, path):
        """Unknown or missing keys in a literal value; [] if it fits."""
        node = self.resolve(node)
        if not isinstance(node, dict):
            return []
        for key in ("oneOf", "anyOf"):
            variants = node.get(key)
            if variants and isinstance(value, dict) and not node.get("properties"):
                results = [self.problems(value, v, path) for v in variants]
                return [] if any(not r for r in results) else min(results, key=len)
        if isinstance(value, list) and "items" in node:
            return [p for i, v in enumerate(value) for p in self.problems(v, node["items"], f"{path}[{i}]")]
        if not isinstance(value, dict) or "properties" not in node:
            return []
        props, out = node["properties"], []
        if node.get("additionalProperties") is False:
            out += [f"{path}: unknown key '{k}'" for k in value if k not in props]
        out += [f"{path}: missing required '{k}'" for k in node.get("required", []) if k not in value]
        for k, v in value.items():
            if k in props:
                out += self.problems(v, props[k], f"{path}.{k}")
        # property-presence constraints such as tags.replace's noteIds/allNotes
        for key, word in (("oneOf", "exactly one"), ("anyOf", "at least one")):
            variants = node.get(key)
            if variants and all("required" in v for v in variants):
                hits = sum(all(r in value for r in v["required"]) for v in variants)
                if (key == "oneOf" and hits != 1) or (key == "anyOf" and hits == 0):
                    options = " | ".join("+".join(v["required"]) for v in variants)
                    out.append(f"{path}: needs {word} of {options}")
        return out


def literal(node):
    try:
        return ast.literal_eval(node)
    except (ValueError, SyntaxError, TypeError):
        return None


def python_calls(tree):
    """Yield (method, params, line) for literal API calls in Python source.

    Matches call/rpc("m", {...}), run("call", "m", json.dumps({...})) and {"method": ..., "params": ...} dicts.
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            args = list(node.args)
            if (
                args
                and literal(args[0]) == "call"
                and isinstance(getattr(node.func, "id", None), str)
                and node.func.id == "run"
            ):
                args = args[1:]
            if not args or not isinstance(literal(args[0]), str):
                continue
            name = getattr(node.func, "id", getattr(node.func, "attr", ""))
            if name not in ("call", "rpc", "run"):
                continue
            params = None
            if len(args) > 1:
                arg = args[1]
                if isinstance(arg, ast.Call) and getattr(arg.func, "attr", "") == "dumps" and arg.args:
                    arg = arg.args[0]
                params = literal(arg) if isinstance(arg, ast.Dict) else None
            yield literal(args[0]), params, node.lineno
        elif isinstance(node, ast.Dict):
            value = literal(node)
            if (
                isinstance(value, dict)
                and isinstance(value.get("method"), str)
                and isinstance(value.get("params"), dict)
            ):
                yield value["method"], value["params"], node.lineno


def text_lines(path, text):
    """(line number, text) to scan: every line of Markdown, only string literals of Python."""
    if path.suffix != ".py":
        return list(enumerate(text.splitlines(), 1))
    out = []
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            out += [(node.lineno + i, line) for i, line in enumerate(node.value.splitlines())]
    return out


def static_check(schema):
    errors, used = [], set()
    files = sorted(p for base in SCAN for p in base.rglob("*") if p.suffix in (".py", ".md") and p.is_file())
    for path in files:
        rel = path.relative_to(ROOT)
        text = path.read_text(encoding="utf-8")
        for lineno, line in sorted(text_lines(path, text)):
            for m in METHOD.findall(line):
                if m.rsplit(".", 1)[0] in schema.namespaces and m.rsplit(".", 1)[1] not in FILE_EXT:
                    used.add(m)
                    if m not in schema.methods:
                        errors.append(f"{rel}:{lineno}: unknown method {m}")
            for m, raw in MD_CALL.findall(line):
                if m not in schema.methods:
                    continue  # reported above
                try:
                    params = json.loads(raw) if raw else {}
                except json.JSONDecodeError:
                    errors.append(f"{rel}:{lineno}: params for {m} are not valid JSON")
                    continue
                errors += [f"{rel}:{lineno}: {p}" for p in schema.problems(params, schema.params(m), m)]
        if path.suffix == ".py":
            for m, params, lineno in python_calls(ast.parse(text)):
                if m in schema.methods and params is not None:
                    errors += [f"{rel}:{lineno}: {p}" for p in schema.problems(params, schema.params(m), m)]
    return errors, used


def live_schema():
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "api.describe", "params": {}}).encode()
    headers = {"Content-Type": "application/json"}
    if os.environ.get("ANKI_CONNECT_API_KEY"):
        headers["Authorization"] = f"Bearer {os.environ['ANKI_CONNECT_API_KEY']}"
    try:
        with urllib.request.urlopen(urllib.request.Request(ENDPOINT, body, headers), timeout=5) as r:
            reply = json.load(r)
    except (urllib.error.URLError, ConnectionError, TimeoutError, OSError):
        return None, None
    result = reply.get("result") or {}
    return result.get("schema"), result.get("ankiVersion")


def drift(pinned, live):
    lines = []
    pm, lm = set(pinned["x-methods"]), set(live["x-methods"])
    if lm - pm:
        lines.append("methods only in the live add-on: " + ", ".join(sorted(lm - pm)))
    if pm - lm:
        lines.append("methods only in the pinned schema: " + ", ".join(sorted(pm - lm)))
    changed = sorted(m for m in pm & lm if pinned["x-methods"][m] != live["x-methods"][m])
    if changed:
        lines.append("methods that differ: " + ", ".join(changed))
    pd, ld = pinned["$defs"], live["$defs"]
    defs = sorted(k for k in set(pd) | set(ld) if pd.get(k) != ld.get(k))
    if defs:
        lines.append("types that differ: " + ", ".join(defs))
    return lines


def main():
    if not SCHEMA_PATH.is_file():
        sys.exit(f"missing {SCHEMA_PATH.relative_to(ROOT)}; run: git submodule update --init")
    pinned = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    schema = Schema(pinned)

    errors, used = static_check(schema)
    for e in errors:
        print(e)
    print(f"static: {len(used)} methods used, {len(errors)} problem(s) against the pinned schema")

    live, version = live_schema()
    if live is None:
        print("drift: skipped (AnkiConnect not reachable)")
    else:
        lines = drift(pinned, live)
        print(f"drift: Anki {version}: " + ("live schema matches the pinned one" if not lines else "differs"))
        for line in lines:
            print("  " + line)
        if lines:
            print("  bump dev/anki-connect or update the add-on, then rerun")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
