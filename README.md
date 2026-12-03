# domain-language-check

Keep every AIBoxTPS repo's domain language aligned with the platform **source of
truth** — the glossary in [`AIBoxTPS/docs`](https://github.com/AIBoxTPS/docs)
(`CONTEXT.md`). This repo is two things:

1. **A composite GitHub Action** — a fast, deterministic CI gate.
2. **A harness skill** (`skill/SKILL.md`) — the on-demand, LLM-driven audit that
   *fixes* what the gate finds (and more).

CI **finds**; the skill **fixes**. The split is deliberate: the gate is cheap and
never wrong, and the judgment work stays with a human driving an agent.

## The rule the gate enforces

**`_Avoid_` superset rule.** Other repos carry *sub-context* glossaries (their own
`CONTEXT.md`) that declare they follow the source. For every term a sub-context
shares with the source, its `_Avoid_` list must be a **superset** of the source's
— it may *add* avoided synonyms, never *drop* one. Dropping one hides a conflict.

That is the *whole* gate. It is a structural set-comparison, not a prose linter —
it does not read code, judge usage in prose, or detect definition drift. Those
need judgment; that's the skill's job, below.

## Use it in CI

In a consumer repo's workflow:

```yaml
name: Domain language check
on:
  pull_request:
    paths: ["**/*.md"]
permissions:
  contents: read
jobs:
  domain-language-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: AIBoxTPS/domain-language-check@v1
        with:
          docs-token: ${{ secrets.DOCS_GLOSSARY_TOKEN }}
```

### Inputs

| Input | Required | Default | Purpose |
|---|---|---|---|
| `docs-token` | yes | — | Token with **Contents: Read** on the private `AIBoxTPS/docs`, to check out the glossary at run time. |
| `source-repo` | no | `AIBoxTPS/docs` | Repo holding the source-of-truth `CONTEXT.md`. |
| `source-ref` | no | `main` | Ref to check against (source of truth is always latest). |
| `source-path` | no | `CONTEXT.md` | Path to the glossary within `source-repo`. |

### The token (one-time setup)

`AIBoxTPS/docs` is private, so the gate needs read access to it. Create a
**fine-grained PAT** (or GitHub App token) with **Contents: Read** scoped to
`AIBoxTPS/docs`, and store it in the consumer repo (or org) as an Actions secret
named **`DOCS_GLOSSARY_TOKEN`**. This action itself is public, so referencing it
needs no token — only the private glossary does.

## Fix what it finds — the harness skill

The gate fails a PR on a superset drop; it doesn't fix it, and it can't see the
things that need judgment (definition drift, prose usage, code cross-referencing,
term promotion). Run the **`domain-language-check` skill** for that. It:

1. resolves the inputs (the diff + the source-of-truth `CONTEXT.md`),
2. runs the gate for the free mechanical findings,
3. **drives the vetted `domain-modeling` skill** for the judgment, and
4. commits fixes onto the PR's own branch (a *separate* PR only when a term is
   promoted into `AIBoxTPS/docs`).

Install it by copying [`skill/`](skill) into a `.claude/skills/domain-language-check/`
on your path. It leans on the `domain-modeling` skill; if that isn't installed,
the skill carries a compact fallback of its formats so it still works.

## Local / manual use

```bash
# Check a repo's sub-contexts against a source glossary:
python glossary_lint.py --source /path/to/docs/CONTEXT.md --repo /path/to/consumer

# Validate that a glossary parses (structure the gate relies on):
python glossary_lint.py --source CONTEXT.md --validate-source-only
```

Avoided phrases compare case-insensitively, ignoring a leading article (`the
control plane` matches `control plane`) and trailing line-break markup (`<br/>`,
`<br>`, `<br />`, a trailing `\`).

Zero dependencies (Python 3.8+ stdlib). Exit codes: `0` clean · `1` superset
violation(s) · `2` config error. `tests/` holds pass/fail fixtures exercised by
the self-test workflow.

## Versioning

Consumers pin `@v1`. The gate logic is versioned by tag; the *glossary* is always
fetched fresh from `source-ref` (default `main`), so the source of truth stays
current without a re-tag.
