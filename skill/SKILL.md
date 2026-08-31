---
name: domain-language-check
description: Audit a branch or PR's domain language against the AIBoxTPS/docs source of truth and fix the conflicts. A harness that wires the inputs and drives the vetted domain-modeling skill. Use for a domain/glossary/terminology review of changes, or when the "Domain language check" CI gate fails.
---

# Domain language check

A **harness**, not a methodology. You do the wiring; the vetted `domain-modeling`
skill does the thinking. The point is to save the manual setup — attaching repos,
finding the source of truth, pointing at the diff — every time you want a domain
review of some changes.

The **source of truth** is `CONTEXT.md` in `AIBoxTPS/docs` (plus `CONTEXT-MAP.md`
there if it ever splits into multiple contexts). Every other repo carries a
*sub-context* glossary — its own `CONTEXT.md` — that must follow the source.

The deterministic slice of this runs in CI as the **Domain language check** gate
(`AIBoxTPS/domain-language-check` → `glossary_lint.py`). It enforces one rule:

> **`_Avoid_` superset rule.** When a sub-context restates a term the source also
> defines, its `_Avoid_` list must be a **superset** of the source's — it may add
> avoided synonyms, never drop one.

This skill covers that rule *and* everything the gate can't: definition drift,
prose usage with judgment, cross-referencing source code, and term promotion.

## Workflow

### 1. Resolve the inputs
- **Source of truth:** read `AIBoxTPS/docs/CONTEXT.md` — the working copy if it's
  attached, otherwise fetch `main`.
- **Target:** the changes under review — this branch's diff against its base, or a
  named PR. Gather the changed files **and the source/comments they touch**, not
  just Markdown. The whole reason to use an LLM here is that it can read code the
  gate can't.

### 2. Run the gate (free, mechanical)
```bash
python glossary_lint.py --source <docs>/CONTEXT.md --repo <this-repo> --format text
```
This returns the superset violations precisely. Don't re-derive them by hand.

### 3. Drive `domain-modeling` (the judgment)
Invoke the `domain-modeling` skill, pointed at the source glossary, the
sub-context, the diff, and the relevant code. Let it do what it's good at —
challenge terms, sharpen fuzzy language, cross-reference the code — and bring it
these specifics on top of the gate's output:
- **Definition drift** — a restated shared term that *narrows* scope or drops a
  load-bearing property (e.g. "never enters git").
- **Usage triage** — avoided synonyms in prose. **Exempt**: verbatim quotes;
  domain-external homographs (a kernel "controller", a literal `apt install`);
  verified-environment / ground-truth records where the concrete name *is* the
  fact; superseded or archived artifacts. **Fix**: genuine prose.
- **Promotion** — a first-class sub-context term absent from the source.

If `domain-modeling` is not installed, follow its conventions directly — the
compact form is in the appendix below so this skill is self-contained.

### 4. Fix — default to the same branch
- **Sub-context conformance** (this repo): restore dropped `_Avoid_` entries as
  supersets, fix drift, conform live-doc usage. For a deprecated synonym you can't
  rename (archived artifact names), add an `_Note_` instead of rewriting history.
  **Commit these onto the PR's own branch** — like a formatter would — with the
  human's ok. No separate PR.
- **Source promotion** (`AIBoxTPS/docs`): the only case that needs a *separate*
  PR, because it's a different repo. Add the term at platform altitude (no impl
  detail).

### 5. Say what you did
State the findings, what changed, and **what you deliberately left** (with the
exemption reason). If you committed to the branch, note the commit; if you opened
a promotion PR, link it.

---

## Appendix — formats (fallback if `domain-modeling` is absent)

**`CONTEXT.md` entry.** Glossary only — no host names, tooling, versions, or other
implementation detail.
```
**Term**:
One or two sentences of canonical meaning. <br/>
_Avoid_: synonym, near-miss, wrong-altitude term
_Note_: (optional) edge case, deprecation, or scope caveat
```

**ADR.** When the audit resolves a genuine trade-off (e.g. deliberately relaxing
an avoidance for ground-truth records), record *why* in an ADR — the glossary
stays a glossary. Only if all three hold: hard to reverse, surprising without
context, a real trade-off with alternatives. Skeleton: Title · Status · Context ·
Decision · Consequences.
