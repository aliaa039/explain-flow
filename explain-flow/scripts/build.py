"""Build an explain-flow HTML page from a JSON data file.

Usage: python build.py <data.json> <out.html>
Checks the schema and stops with a clear message when something is missing.
"""
import html
import json
import pathlib
import sys

KINDS = {"edge", "app", "data", "ext", "risk"}
STATUSES = {"handled", "partial", "gap"}


def fail(msg):
    sys.exit(f"explain-flow build error: {msg}")


def check_tables(tables, where):
    for t in tables:
        cols = t.get("cols")
        if not cols or not isinstance(t.get("rows"), list):
            fail(f"{where} table '{t.get('title', '?')}' needs 'cols' and 'rows'")
        for r in t["rows"]:
            if len(r) != len(cols):
                fail(f"{where} table '{t.get('title', '?')}' row has {len(r)} cells, expected {len(cols)}: {r[:1]}")


def check(d):
    for k in ("title", "nodes", "edges", "steps"):
        if k not in d:
            fail(f"missing top-level '{k}'")
    ids = set()
    for n in d["nodes"]:
        for k in ("id", "label", "col", "row"):
            if k not in n:
                fail(f"node {n.get('id', '?')} missing '{k}'")
        if n.get("kind", "app") not in KINDS:
            fail(f"node {n['id']} kind must be one of {sorted(KINDS)}")
        if n["id"] in ids:
            fail(f"duplicate node id {n['id']}")
        ids.add(n["id"])
    cells = [(n["col"], n["row"]) for n in d["nodes"]]
    if len(cells) != len(set(cells)):
        fail("two nodes share the same col/row cell")
    for e in d["edges"]:
        if e.get("from") not in ids or e.get("to") not in ids:
            fail(f"edge {e} points at an unknown node")
    if not 1 <= len(d["steps"]) <= 15:
        fail("use 1-15 steps")
    for i, s in enumerate(d["steps"], 1):
        if s.get("node") not in ids:
            fail(f"step {i} node '{s.get('node')}' is not a node id")
        for k in ("title", "plain"):
            if not s.get(k):
                fail(f"step {i} missing '{k}'")
        for idea in s.get("ideas", []):
            for k in ("name", "plain", "here"):
                if not idea.get(k):
                    fail(f"step {i} idea missing '{k}'")
        for f in s.get("failures", []):
            for k in ("what", "effect", "handling", "status"):
                if not f.get(k):
                    fail(f"step {i} failure missing '{k}'")
            if f["status"] not in STATUSES:
                fail(f"step {i} failure status must be one of {sorted(STATUSES)}")
        check_tables(s.get("tables", []), f"step {i}")
        q = s.get("quiz")
        if q and not (0 <= q.get("answer", -1) < len(q.get("options", []))):
            fail(f"step {i} quiz answer index out of range")


def check_appendix(d):
    check_tables(d.get("appendix", []), "appendix")


def main():
    if len(sys.argv) != 3:
        fail("usage: python build.py <data.json> <out.html>")
    data = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    check(data)
    check_appendix(data)
    tpl = (pathlib.Path(__file__).parent.parent / "assets" / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = tpl.replace("__TITLE__", html.escape(data["title"])).replace("__FLOW_DATA__", payload)
    p = pathlib.Path(sys.argv[2])
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(out, encoding="utf-8")
    fails = [f for s in data["steps"] for f in s.get("failures", [])]
    print(f"built {p} : {len(data['steps'])} steps, {len(fails)} failures "
          f"({sum(f['status'] == 'gap' for f in fails)} gaps)")


if __name__ == "__main__":
    main()
