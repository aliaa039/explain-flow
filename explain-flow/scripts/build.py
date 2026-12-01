"""Build an explain-flow HTML page from a JSON data file.

Usage: python build.py <data.json> <out.html> [--repo <project root>]

Checks the data against the rules in SKILL.md and lists every problem at once.
With --repo, it also checks that every cited code file exists, that the line
range is inside the file, and that the snippet really appears at those lines.
"""
import argparse
import html
import json
import pathlib
import re
import sys

KINDS = {"edge", "app", "data", "ext", "risk"}
STATUSES = {"handled", "partial", "gap"}
MIN_STEPS, MAX_STEPS = 5, 12
MAX_NODES = 10
MAX_COL, MAX_ROW = 4, 2
TAKEAWAYS = (3, 6)
LINE_SLACK = 3  # snippet lines may sit this many lines outside the cited range
ELISION = re.compile(r"^(\.\.\.|…|(//|#|--|/\*)\s*(\.\.\.|…)\s*(\*/)?)$")


def text(v):
    return isinstance(v, str) and v.strip() != ""


def check_tables(tables, where, errs):
    if not isinstance(tables, list):
        errs.append(f"{where} 'tables' must be a list")
        return
    for t in tables:
        name = t.get("title", "?") if isinstance(t, dict) else "?"
        if not isinstance(t, dict) or not t.get("cols") or not isinstance(t.get("rows"), list):
            errs.append(f"{where} table '{name}' needs 'cols' and 'rows'")
            continue
        for r in t["rows"]:
            if len(r) != len(t["cols"]):
                errs.append(f"{where} table '{name}' row has {len(r)} cells, expected {len(t['cols'])}: {r[:1]}")


def parse_lines(spec):
    """'28-38' -> (28, 38), '28' -> (28, 28), anything else -> None."""
    m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+))?\s*", str(spec))
    if not m:
        return None
    a, b = int(m.group(1)), int(m.group(2) or m.group(1))
    return (a, b) if 1 <= a <= b else None


def validate(d):
    """Return a list of every rule the data breaks (empty list = valid)."""
    errs = []
    if not isinstance(d, dict):
        return ["the data file must hold a JSON object"]
    for k in ("title", "nodes", "edges", "steps", "bigPicture"):
        if k not in d:
            errs.append(f"missing top-level '{k}'")
    if errs:
        return errs

    if not text(d["title"]):
        errs.append("'title' must be a non-empty string")
    bp = d["bigPicture"]
    if not isinstance(bp, dict) or not text(bp.get("plain")):
        errs.append("bigPicture needs a non-empty 'plain'")

    # nodes
    ids, cells = set(), {}
    if not 1 <= len(d["nodes"]) <= MAX_NODES:
        errs.append(f"use 1-{MAX_NODES} nodes (found {len(d['nodes'])})")
    for n in d["nodes"]:
        nid = n.get("id", "?")
        for k in ("id", "label", "col", "row"):
            if k not in n:
                errs.append(f"node {nid} missing '{k}'")
        if n.get("kind", "app") not in KINDS:
            errs.append(f"node {nid} kind must be one of {sorted(KINDS)}")
        if nid in ids:
            errs.append(f"duplicate node id {nid}")
        ids.add(nid)
        col, row = n.get("col"), n.get("row")
        if not (isinstance(col, int) and 0 <= col <= MAX_COL):
            errs.append(f"node {nid} col must be a whole number 0-{MAX_COL}")
        if not (isinstance(row, int) and 0 <= row <= MAX_ROW):
            errs.append(f"node {nid} row must be a whole number 0-{MAX_ROW}")
        if (col, row) in cells:
            errs.append(f"nodes {cells[(col, row)]} and {nid} share the same col/row cell")
        cells[(col, row)] = nid

    # edges
    for e in d["edges"]:
        if e.get("from") not in ids or e.get("to") not in ids:
            errs.append(f"edge {e} points at an unknown node")
        elif e["from"] == e["to"]:
            errs.append(f"edge {e} points a node at itself")

    # steps
    steps = d["steps"]
    if not MIN_STEPS <= len(steps) <= MAX_STEPS:
        errs.append(f"use {MIN_STEPS}-{MAX_STEPS} steps (found {len(steps)})")
    for i, s in enumerate(steps, 1):
        w = f"step {i}"
        if s.get("node") not in ids:
            errs.append(f"{w} node '{s.get('node')}' is not a node id")
        for k in ("title", "plain"):
            if not text(s.get(k)):
                errs.append(f"{w} missing '{k}'")
        code = s.get("code")
        if code is not None:
            if not isinstance(code, dict) or not text(code.get("file")) or not text(code.get("snippet")):
                errs.append(f"{w} code needs 'file' and 'snippet'")
            elif "lines" in code and parse_lines(code["lines"]) is None:
                errs.append(f"{w} code lines '{code['lines']}' must look like '28' or '28-38'")
        for idea in s.get("ideas", []):
            for k in ("name", "plain", "here"):
                if not text(idea.get(k)):
                    errs.append(f"{w} idea '{idea.get('name', '?')}' missing '{k}'")
        for f in s.get("failures", []):
            what = f.get("what", "?")
            for k in ("what", "effect", "handling", "status"):
                if not text(f.get(k)):
                    errs.append(f"{w} failure '{what}' missing '{k}'")
            if f.get("status") not in STATUSES:
                errs.append(f"{w} failure '{what}' status must be one of {sorted(STATUSES)}")
            elif f["status"] != "handled" and not text(f.get("fix")):
                errs.append(f"{w} failure '{what}' is '{f['status']}' so it needs a 'fix'")
        check_tables(s.get("tables", []), w, errs)
        for t in [] if s.get("trees") is None else [s["trees"]] if isinstance(s["trees"], dict) else s["trees"]:
            if not isinstance(t, dict) or not text(t.get("text")):
                errs.append(f"{w} tree needs a non-empty 'text'")
        q = s.get("quiz")
        if q is not None:
            opts = q.get("options") if isinstance(q, dict) else None
            if not isinstance(opts, list) or len(opts) < 2:
                errs.append(f"{w} quiz needs at least 2 options")
            else:
                ans = q.get("answer")
                if not (isinstance(ans, int) and not isinstance(ans, bool) and 0 <= ans < len(opts)):
                    errs.append(f"{w} quiz answer index out of range")
                for k in ("q", "explain"):
                    if not text(q.get(k)):
                        errs.append(f"{w} quiz missing '{k}'")

    # glossary, takeaways, appendix
    for g in d.get("glossary", []):
        if not (isinstance(g, dict) and text(g.get("term")) and text(g.get("def"))):
            errs.append(f"glossary entry {g} needs 'term' and 'def'")
    if "takeaways" in d:
        tk = d["takeaways"]
        lo, hi = TAKEAWAYS
        if not isinstance(tk, list) or not all(text(t) for t in tk):
            errs.append("'takeaways' must be a list of non-empty strings")
        elif not lo <= len(tk) <= hi:
            errs.append(f"use {lo}-{hi} takeaways (found {len(tk)})")
    check_tables(d.get("appendix", []), "appendix", errs)
    return errs


def norm(line):
    return " ".join(line.split())


def verify_code(d, repo):
    """Check every step's code against the files under `repo`. Returns a list of problems."""
    errs = []
    root = pathlib.Path(repo).resolve()
    for i, s in enumerate(d.get("steps", []), 1):
        code = s.get("code")
        if not isinstance(code, dict) or not text(code.get("file")):
            continue
        w = f"step {i} code {code['file']}"
        path = (root / code["file"]).resolve()
        if root != path and root not in path.parents:
            errs.append(f"{w}: path is outside --repo")
            continue
        if not path.is_file():
            errs.append(f"{w}: file not found under {root}")
            continue
        src = [norm(l) for l in path.read_text(encoding="utf-8", errors="replace").splitlines()]
        span = parse_lines(code.get("lines", "")) if "lines" in code else None
        if span and span[1] > len(src):
            errs.append(f"{w}: lines {code['lines']} go past the end of the file ({len(src)} lines)")
            continue
        lo, hi = (max(0, span[0] - 1 - LINE_SLACK), min(len(src), span[1] + LINE_SLACK)) if span else (0, len(src))
        pos = lo
        for line in (norm(l) for l in str(code.get("snippet", "")).splitlines()):
            if not line or ELISION.match(line):
                continue
            hit = next((j for j in range(pos, hi) if src[j] == line), None)
            if hit is None:
                where = f"lines {code['lines']}" if span else "the file"
                errs.append(f"{w}: snippet line not found in order in {where}: {line[:80]!r}")
                break
            pos = hit + 1
    return errs


def render(data, template):
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return template.replace("__TITLE__", html.escape(data["title"])).replace("__FLOW_DATA__", payload)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build an explain-flow HTML walkthrough.")
    ap.add_argument("data", help="flow data JSON file")
    ap.add_argument("out", help="HTML file to write")
    ap.add_argument("--repo", help="root of the studied project; checks every code snippet against it")
    a = ap.parse_args(argv)

    try:
        data = json.loads(pathlib.Path(a.data).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        sys.exit(f"explain-flow build error: cannot read {a.data}: {e}")
    errs = validate(data)
    if not errs and a.repo:
        errs = verify_code(data, a.repo)
    if errs:
        sys.exit("explain-flow build error:\n" + "\n".join(f"  - {e}" for e in errs))

    tpl = (pathlib.Path(__file__).parent.parent / "assets" / "template.html").read_text(encoding="utf-8")
    p = pathlib.Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render(data, tpl), encoding="utf-8", newline="\n")
    fails = [f for s in data["steps"] for f in s.get("failures", [])]
    checked = "code checked against --repo" if a.repo else "code NOT checked (no --repo)"
    print(f"built {p} : {len(data['steps'])} steps, {len(fails)} failures "
          f"({sum(f['status'] == 'gap' for f in fails)} gaps), {checked}")


if __name__ == "__main__":
    main()
