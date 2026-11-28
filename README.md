# explain-flow

> A Claude skill that turns a pull request, branch, diff, feature folder or file into an **interactive, step-by-step HTML walkthrough** for beginners learning system design.

Point Claude at some code and say *"explain-flow this PR"*. You get back a single self-contained `.html` page: a diagram of the components, and Prev/Next buttons that walk you through the flow one component at a time. Each step explains what happens, why it is built that way, which system-design ideas it uses, how it can fail, and ends with a quiz question.

---

## Why

Most code explanations either describe *what* the code does or drown a beginner in jargon. explain-flow is built around three rules:

- **Teach, don't just describe.** Plain words and an everyday analogy come first, then the proper term ("each email carries a unique ticket number… this is called an **idempotency key**").
- **Real code only.** Every step cites a real file and line range. If something isn't in the code, the page says *"Not found in the files I read"* instead of guessing.
- **Be honest about failures.** Every failure path is traced through the code and marked `handled`, `partial` or `gap`. The real gaps are often the most useful part of the page.

## What a walkthrough contains

| Section | What it shows |
|---|---|
| **Big picture** | The whole flow in 2–3 beginner sentences, an analogy, and why the design matters for real users |
| **Diagram** | Up to 10 components, coloured by kind (entry point, our code, data store, external service, failure path); the current step is highlighted |
| **Steps (5–12)** | One per component, in the order data actually moves: plain explanation, analogy, the *why*, a real code snippet with file and lines |
| **Ideas** | System-design concepts used in that step (single responsibility, caching, retries, dead-letter queue…), each with a beginner definition and how *this* code uses it |
| **Failures** | What can go wrong, what the user sees, what the code actually does, a `handled` / `partial` / `gap` status and a suggested fix |
| **Quiz** | One question per step that checks *why*, not *what* |
| **Summary** | Generated automatically: every idea with the steps that use it, every failure grouped by status, glossary and key takeaways |

## Repository layout

```
explain-flow/
├── SKILL.md                     # Skill definition: rules, workflow and JSON data schema Claude follows
├── assets/
│   └── template.html            # Self-contained page (HTML/CSS/JS, no external scripts)
├── references/
│   └── ideas-catalog.md         # ~25 system-design ideas in beginner wording
└── scripts/
    └── build.py                 # Validates the JSON data and injects it into the template
```

## Installation

explain-flow is a standard [Claude skill](https://docs.claude.com/en/docs/claude-code/skills): a folder with a `SKILL.md`.

**Claude Code (personal skill, available in every project):**

```bash
git clone https://github.com/aliaa039/explain-flow.git
cp -r explain-flow/explain-flow ~/.claude/skills/
```

On Windows (PowerShell):

```powershell
git clone https://github.com/aliaa039/explain-flow.git
Copy-Item -Recurse explain-flow\explain-flow "$env:USERPROFILE\.claude\skills\"
```

**Project skill (shared with your team):** copy the inner `explain-flow/` folder into `.claude/skills/` in your repository.

**Claude.ai / Claude desktop:** zip the inner `explain-flow/` folder and upload it under *Settings → Capabilities → Skills*.

### Requirements

- Python 3.8+ (standard library only) for `build.py`
- [GitHub CLI](https://cli.github.com/) (`gh`) if you want to explain pull requests by number

## Usage

Just ask Claude in natural language. Any of these trigger the skill:

```
explain-flow PR #42
Walk me through this feature: src/notifications/
Explain this code step by step and show how it fails
What system design ideas are used in this branch?
```

Claude will:

1. **Gather the code**: `gh pr view` / `gh pr diff` for a PR, `git diff base...branch` for a branch, or read the folder/file directly. It also reads the code on both ends of the flow (e.g. a queue producer *and* its consumer).
2. **Map the flow**: find the entry point and list the components in order.
3. **Analyse each step**: what it does, why, which ideas it uses, and trace every failure path.
4. **Write a JSON data file** following the schema in `SKILL.md`.
5. **Build the page** with `build.py`, open it, and click through every step to check it works.
6. **Report back** the file path, the number of steps, and the top 1–3 gaps it found.

The studied project is never modified. The skill is read-only.

### Building a page by hand

If you already have a data file, you can build the page yourself:

```bash
python explain-flow/scripts/build.py my-flow.json out/my-flow.html
# built out/my-flow.html : 7 steps, 15 failures (3 gaps)
```

`build.py` checks the schema and stops with a clear message when something is wrong: missing fields, unknown node ids, two nodes in the same grid cell, invalid failure status, quiz answer out of range, and so on.

## Data format (short version)

```json
{
  "title": "How a welcome email gets sent",
  "subtitle": "What this flow does for the user",
  "bigPicture": { "plain": "...", "analogy": "...", "whyItMatters": "..." },
  "nodes": [
    { "id": "api",   "label": "Mailer", "sub": "api service", "kind": "app",  "col": 0, "row": 0 },
    { "id": "queue", "label": "Queue",  "sub": "SQS",         "kind": "data", "col": 1, "row": 0 }
  ],
  "edges": [ { "from": "api", "to": "queue", "label": "JSON message" } ],
  "steps": [
    {
      "node": "api",
      "title": "The API drops a letter in the mailbox",
      "plain": "...", "analogy": "...", "why": "...",
      "code": { "file": "src/Mailer.java", "lines": "28-38", "snippet": "..." },
      "ideas": [ { "name": "Asynchronous messaging", "plain": "...", "here": "..." } ],
      "failures": [ { "what": "Queue is down", "effect": "...", "handling": "...", "status": "gap", "fix": "..." } ],
      "quiz": { "q": "...", "options": ["A", "B", "C"], "answer": 1, "explain": "..." }
    }
  ],
  "glossary": [ { "term": "DLQ", "def": "Dead-letter queue: ..." } ],
  "takeaways": [ "..." ]
}
```

- `kind` sets the node colour: `edge` (entry point), `app` (your code), `data` (database / queue / cache), `ext` (outside service), `risk` (failure path such as a DLQ).
- `col` (0–4) and `row` (0–2) place nodes on a small grid. Main path left to right, failure paths on a lower row.
- `answer` is the 0-based index into `options`.

See [`explain-flow/SKILL.md`](explain-flow/SKILL.md) for the full schema and the writing-quality checklist.

## The ideas catalog

[`references/ideas-catalog.md`](explain-flow/references/ideas-catalog.md) gives Claude beginner-friendly wording for common concepts, each with the failure it protects against. It includes single responsibility, encapsulation, strategy pattern, dependency injection, queues, producer/consumer, at-least-once delivery, idempotency, retries and backoff, dead-letter queues, poison messages, caching and cache invalidation, upserts, check-then-act races, graceful shutdown, feature flags, observability, circuit breakers, rate limiting, the transactional outbox, and more.

You can add your own rows to teach the patterns your team uses.

## Contributing

Issues and pull requests are welcome, especially new entries for the ideas catalog, template improvements (accessibility, keyboard navigation, print view) and stricter checks in `build.py`.

## License

Released under the [MIT License](LICENSE).
