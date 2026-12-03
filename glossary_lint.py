#!/usr/bin/env python3
"""Domain-language gate — the deterministic half of a domain-language check.

The platform source of truth is ``CONTEXT.md`` in ``AIBoxTPS/docs``. Other repos
carry *sub-context* glossaries (their own ``CONTEXT.md``) that declare they follow
the source. This gate enforces the one rule that is genuinely mechanical:

  ``_Avoid_`` SUPERSET RULE (fails the run)
    For every term a sub-context shares with the source, the sub-context's
    ``_Avoid_`` list MUST be a superset of the source's. A sub-context may *add*
    avoided synonyms; silently dropping one hides a conflict instead of resolving
    it.

That is all it does. Everything that needs judgment — definition drift, prose
usage with exemptions, cross-referencing source code, term promotion — is the job
of the ``domain-language-check`` harness skill, which drives the ``domain-modeling``
skill (an LLM). Don't grow this file into a prose linter; regex can't do that job,
and pretending it can produces noise.

Zero third-party dependencies — Python 3.8+ standard library only.

Exit codes: 0 = clean, 1 = superset violation(s), 2 = config error (source
unreadable / unparseable, or nothing to check).
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

# A bold term at the start of a line, optionally with a parenthetical, then a
# colon:  **AI Box**:   or   **CCC** (Customer-Config-Controller):
TERM_RE = re.compile(r"^\*\*(?P<name>[^*]+?)\*\*(?:\s*\([^)]*\))?\s*:")
AVOID_RE = re.compile(r"^_Avoid_:\s*(?P<items>.+?)\s*$")
LEADING_ARTICLE_RE = re.compile(r"^(the|a|an)\s+", re.IGNORECASE)
# Markdown line-break markup at the end of an ``_Avoid_`` line (``<br/>``, ``<br>``,
# ``<br />``, a trailing backslash) is layout, not part of the last avoided phrase.
TRAILING_BREAK_RE = re.compile(r"(?:\s*(?:<br\s*/?>|\\))+\s*$", re.IGNORECASE)


def normalize_phrase(phrase: str) -> str:
    """Fold an avoided phrase to a comparable key: lowercase, de-articled, unpunctuated.

    A leading article never matters ("the control plane" == "control plane"), and
    nor does trailing line-break markup ("deployment scripts <br/>").
    """
    p = TRAILING_BREAK_RE.sub("", phrase)
    p = re.sub(r"\s+", " ", p.strip().lower()).strip(" .,;:")
    return LEADING_ARTICLE_RE.sub("", p, count=1)


def normalize_term(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


class Term:
    __slots__ = ("display", "term_line", "avoid_raw", "avoid_norm", "avoid_line")

    def __init__(self, display: str, term_line: int) -> None:
        self.display = display
        self.term_line = term_line
        self.avoid_raw: List[str] = []
        self.avoid_norm: Set[str] = set()
        self.avoid_line: Optional[int] = None


def parse_glossary(text: str) -> "Dict[str, Term]":
    """Parse ``**Term**:`` blocks and their ``_Avoid_:`` lists, keyed by normalized term."""
    terms: Dict[str, Term] = {}
    current: Optional[Term] = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        m = TERM_RE.match(line)
        if m:
            current = Term(m.group("name").strip(), lineno)
            terms[normalize_term(current.display)] = current
            continue
        a = AVOID_RE.match(line)
        if a and current is not None:
            raw = TRAILING_BREAK_RE.sub("", a.group("items"))
            items = [x.strip() for x in raw.split(",") if x.strip()]
            current.avoid_raw.extend(items)
            current.avoid_norm.update(normalize_phrase(x) for x in items)
            current.avoid_line = lineno
    return terms


class Finding:
    def __init__(self, path: str, line: int, message: str) -> None:
        self.path = path
        self.line = line
        self.message = message


def rel(path: Path) -> str:
    s = path.as_posix()
    return s[2:] if s.startswith("./") else s


def check_superset(source: "Dict[str, Term]", ctx_path: Path,
                   ctx_terms: "Dict[str, Term]") -> "List[Finding]":
    findings: List[Finding] = []
    for key, term in ctx_terms.items():
        src = source.get(key)
        if src is None:
            continue  # a term local to this sub-context carries no superset obligation
        missing_norm = src.avoid_norm - term.avoid_norm
        if not missing_norm:
            continue
        dropped = sorted(raw for raw in src.avoid_raw if normalize_phrase(raw) in missing_norm)
        line = term.avoid_line or term.term_line
        findings.append(Finding(
            rel(ctx_path), line,
            f'Term "{term.display}": _Avoid_ list drops source entr'
            f'{"y" if len(dropped) == 1 else "ies"} {", ".join(repr(d) for d in dropped)}. '
            f"A sub-context may add to _Avoid_, never drop from it.",
        ))
    return findings


def discover_contexts(repo: Path, source_file: Path, excludes: "List[Path]") -> "List[Path]":
    exclude_resolved = [e.resolve() for e in excludes]
    source_resolved = source_file.resolve()
    found: List[Path] = []
    for p in sorted(repo.rglob("CONTEXT.md")):
        rp = p.resolve()
        if rp == source_resolved:
            continue
        if any(str(rp).startswith(str(e)) for e in exclude_resolved):
            continue
        found.append(p)
    return found


def emit_text(findings: "List[Finding]", out) -> None:
    if findings:
        out.write("\nSUPERSET VIOLATIONS (fail):\n")
        for f in findings:
            out.write(f"  {f.path}:{f.line}: {f.message}\n")
    else:
        out.write("Domain-language gate: no superset violations.\n")


def emit_github(findings: "List[Finding]", out) -> None:
    for f in findings:
        out.write(f"::error file={f.path},line={f.line}::{f.message}\n")


def write_summary(findings: "List[Finding]", summary_path: Path) -> None:
    lines = ["## Domain-language check", ""]
    if not findings:
        lines.append("No `_Avoid_` superset violations against the source of truth. ✅")
    else:
        lines += [f"### ❌ {len(findings)} superset violation(s)", "",
                  "| File | Line | Detail |", "|---|---|---|"]
        lines += [f"| `{f.path}` | {f.line} | {f.message} |" for f in findings]
        lines += ["", "Run the `domain-language-check` skill to resolve these "
                  "(the mechanical drops here, plus the judgment CI can't make)."]
    with summary_path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv: "Optional[List[str]]" = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic domain-language gate (the _Avoid_ superset rule).")
    ap.add_argument("--source", required=True, help="Path to the source-of-truth CONTEXT.md.")
    ap.add_argument("--repo", default=".", help="Repo root to discover sub-context CONTEXT.md files.")
    ap.add_argument("--context", action="append", default=[],
                    help="Explicit sub-context CONTEXT.md path(s); repeatable. Overrides discovery.")
    ap.add_argument("--exclude", action="append", default=[],
                    help="Directory to skip during discovery (repeatable), e.g. the source checkout.")
    ap.add_argument("--format", choices=["text", "github"], default="text")
    ap.add_argument("--summary", help="Append a Markdown summary to this file (e.g. $GITHUB_STEP_SUMMARY).")
    ap.add_argument("--fail-on", choices=["superset", "none"], default="superset")
    ap.add_argument("--validate-source-only", action="store_true",
                    help="Only parse and validate the source glossary; skip sub-context checks.")
    args = ap.parse_args(argv)

    source_file = Path(args.source)
    try:
        source_terms = parse_glossary(source_file.read_text(encoding="utf-8"))
    except OSError as exc:
        sys.stderr.write(f"error: cannot read source glossary {args.source}: {exc}\n")
        return 2
    if not source_terms:
        sys.stderr.write(f"error: no glossary terms parsed from {args.source}\n")
        return 2

    if args.validate_source_only:
        sys.stdout.write(f"Source glossary OK: {len(source_terms)} terms parsed from {args.source}.\n")
        return 0

    if args.context:
        ctx_files = [Path(c) for c in args.context]
    else:
        ctx_files = discover_contexts(Path(args.repo), source_file, [Path(e) for e in args.exclude])

    if not ctx_files:
        sys.stdout.write("No sub-context CONTEXT.md found; nothing to check against the source.\n")
        return 0

    findings: List[Finding] = []
    for ctx_path in ctx_files:
        try:
            ctx_terms = parse_glossary(ctx_path.read_text(encoding="utf-8"))
        except OSError as exc:
            sys.stderr.write(f"warning: cannot read {ctx_path}: {exc}\n")
            continue
        findings.extend(check_superset(source_terms, ctx_path, ctx_terms))

    if args.format == "github":
        emit_github(findings, sys.stdout)
    else:
        emit_text(findings, sys.stdout)
    if args.summary:
        write_summary(findings, Path(args.summary))

    return 1 if (findings and args.fail_on == "superset") else 0


if __name__ == "__main__":
    raise SystemExit(main())
