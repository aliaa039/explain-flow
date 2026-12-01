---
name: explain-flow
description: Turn a PR, branch, diff, feature folder or file into an interactive, step-by-step HTML walkthrough for a beginner learning system design. Each step highlights one component on a diagram, explains what it does and why it is built that way, names the system-design ideas it uses (single responsibility, idempotency key, encapsulation, caching, retries, dead-letter queue...), lists how it can fail and how the code handles each failure, and ends with a quiz question. Prev/Next buttons move through the flow; a final summary lists every idea and every unhandled gap. Use when the user says explain-flow, "walk me through this PR/feature", "interactive flow", "explain this code step by step", "what system design ideas are used here", or "how does this fail".
---

# explain-flow: interactive system-design walkthroughs

**Reader:** a beginner who wants to learn system design. They know basic programming. They do **not** know words like "idempotent", "DLQ" or "visibility timeout" yet. Every step must teach, not just describe.

**Output:** one self-contained `.html` file (no build step, no external scripts), made from `assets/template.html` plus a JSON data file. Default output folder: the user's working directory, `explain-flow/<slug>.html`. After building, offer once to publish it as a private Artifact page.

## Hard rules

1. **Real code only.** Every step cites a real file (and line range when you can). If a fact is not in the code or docs you read, write "Not found in the files I read". Never invent behaviour, config values or alerting.
2. **Read-only** on the studied project.
3. **Beginner language first, the term second.** Explain in plain words with an everyday analogy, *then* give the proper name. Example: "Each email carries a unique ticket number, so if the same email arrives twice we can tell and skip it. This is called an **idempotency key**."
4. **Every jargon word is defined** the first time it appears, either inline or in `glossary`.
5. **Be honest about failures.** Trace the code path for each failure. Mark it `handled`, `partial` or `gap`. Real gaps are the most valuable part, so don't hide them and don't exaggerate them.
6. **5–12 steps.** One step per component in the order data/control actually moves. Group tiny helpers into their caller.

## Workflow

1. **Get the target.**
   - PR number or URL → `gh pr view <n> --json title,body,files` + `gh pr diff <n>`.
   - Branch → `git diff <base>...<branch>`.
   - Folder or file → read it directly.
   - Also read the code the changed code calls or is called by, because a flow needs both ends (e.g. a queue producer and its consumer).
2. **Map the flow.** List the components (at most 10 nodes) and the order a request passes through them. Find the entry point (HTTP handler, queue listener, scheduled job, UI event).
3. **For each step**, collect the facts from the code: what it does, why it's built that way, which ideas it uses (look them up in `references/ideas-catalog.md` for beginner wording), and every way it can fail. For each failure, trace what the code actually does next.
4. **Write the data file** (`<slug>.json`) following the schema below.
5. **Build:** `python <skill-dir>/scripts/build.py <slug>.json <out>.html --repo <studied project root>`. The script checks the data against the rules in this file and lists every problem at once. `--repo` also checks that each `code.file` exists, that `lines` is inside the file, and that every snippet line appears there in order; `code.file` is relative to `--repo`. Fix every error and build again; never weaken a snippet just to pass. If you studied code that isn't checked out locally (e.g. a PR you only read with `gh pr diff`), check out the PR head first (`gh pr checkout <n>` in a separate worktree), or build without `--repo` and tell the user the snippets were not verified.
6. **Check it:** open the HTML in the browser pane, click through every step, and check the console has no errors. Then tell the user the path, how many steps there are, and the top 1–3 gaps you found.

## Data schema (JSON)

```json
{
  "title": "How a Chagaf email gets sent",
  "subtitle": "One sentence: what this flow does for the user",
  "source": "notification-system/ + autoapply-api SqsNotificationMailer",
  "bigPicture": {
    "plain": "The whole flow in 2–3 beginner sentences.",
    "analogy": "An everyday comparison (post office, restaurant kitchen...).",
    "whyItMatters": "What would go wrong for real users without this design."
  },
  "nodes": [
    {"id": "producer", "label": "Mailer", "sub": "autoapply-api", "kind": "app", "col": 0, "row": 0}
  ],
  "edges": [
    {"from": "producer", "to": "queue", "label": "JSON message"}
  ],
  "steps": [
    {
      "node": "producer",
      "title": "The API drops a letter in the mailbox",
      "plain": "Beginner explanation of what happens here (2–4 sentences).",
      "analogy": "Everyday comparison.",
      "why": "Why it is built this way, and what the simpler/naive alternative would break.",
      "code": {"file": "path/To/File.java", "lines": "28-38", "snippet": "short real excerpt, at most ~15 lines"},
      "ideas": [
        {"name": "Asynchronous messaging", "plain": "Beginner definition", "here": "How THIS code uses it, concretely"}
      ],
      "failures": [
        {"what": "SQS is down", "effect": "What the user/system sees", "handling": "What the code actually does (trace it)", "status": "handled|partial|gap", "fix": "Only for partial/gap: a concrete improvement"}
      ],
      "quiz": {"q": "Question that checks understanding", "options": ["A", "B", "C"], "answer": 1, "explain": "Why that answer is right"}
    }
  ],
  "glossary": [{"term": "DLQ", "def": "Dead-letter queue: ..."}],
  "takeaways": ["3–6 lessons a beginner should keep from this flow"]
}
```

- `kind` sets the colour: `edge` (entry point), `app` (our code), `data` (database/queue/cache), `ext` (outside service), `risk` (failure path, e.g. DLQ).
- `col`/`row` is a small grid (col 0–4, row 0–2) used to place nodes. Lay the main path out left→right, and put failure paths (DLQ, retries) on a lower row.
- `answer` is the 0-based index into `options`.
- `code.lines` is `"28"` or `"28-38"`. In `code.snippet`, copy lines exactly (indentation may differ) and use a line containing only `...` for skipped code.
- Every `partial` or `gap` failure needs a `fix`. `takeaways` has 3–6 items. `examples/welcome-email/welcome-email.json` in the repo is a complete, valid example.
- The summary page (every idea with the steps that use it, every failure by status) is generated automatically from the steps. Don't write it by hand.
- Optional per step: `tables` (a list of `{"title", "note"?, "cols": [...], "rows": [[...]]}`; every row has as many cells as `cols`; backticks in a cell render as code) and `trees` (one or a list of `{"title", "text"}`, an ASCII decision tree shown as preformatted text). Use them for question lists, check lists, config values and decision trees.
- Optional top level: `appendix`, a list of tables in the same shape, shown on the summary page (e.g. every question a flow asks, with its source line).

## Writing quality checklist

- Can a beginner read `plain` without knowing any jargon? If not, rewrite it.
- Does each idea's `here` point at a real line or behaviour, not a generic textbook sentence?
- For each failure, did you trace the code, including what happens when the *error handler itself* fails (e.g. the DB is down while recording the failure)?
- Does at least one failure per flow look at **duplicates** (retries, two instances, producer re-sending) and at least one at **lost work** (crash mid-step, poison message)?
- Does the quiz test *why* rather than *what*?
