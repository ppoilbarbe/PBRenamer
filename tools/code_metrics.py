#!/usr/bin/env python3
"""
Code metrics report for PBRenamer: complexity, size, maintainability,
duplication.

Three tools, used together, and one check of PBRenamer's own:

- ruff (complexity rules) flags the functions past a threshold: cyclomatic
  complexity (C901, McCabe), branches (PLR0912), return statements
  (PLR0911), statements (PLR0915) and arguments (PLR0913).
- radon measures every function and module: cyclomatic complexity with its
  A-F rank (radon also counts boolean operators and comprehensions, so its
  value can be higher than ruff's), maintainability index (MI, 0-100),
  raw sizes (SLOC, comments) and Halstead metrics.
- lizard adds, per function, the cognitive complexity (SonarSource: how hard
  the code is to follow; nesting weighs more than a flat series of cases)
  and the nesting depth, and finds the duplicated code blocks (token based:
  copies with renamed variables are found too).
- shared keys: the string keys (``cfg["separator"]``, ``{"case": …}``,
  ``"filter" in cfg``, ``cfg.get("mode")``) that two modules both use.  Two
  modules that handle the same set of keys, without one importing the other
  and without a module they both import that holds those keys, each keep
  their own copy of a data format: a field added or renamed on one side is
  easily forgotten on the other.  A copy-paste detector does not see this:
  the code differs, the knowledge is the same.

When available, the git history (commits per file over the period given
by --since) and coverage.xml (line coverage per file, written by
`make test`) are added: a complex function in a file that changes often
or is poorly tested is the riskiest.

Never fails on the findings: the report is information, not a gate.

Usage
-----
    python tools/code_metrics.py                 # report in build/metrics/
    python tools/code_metrics.py --out DIR       # elsewhere
    python tools/code_metrics.py --since 6.months

Output: index.html (readable, sortable tables), metrics.json (raw data),
summary.md (short Markdown summary, used as the CI job summary).
"""

from __future__ import annotations

import argparse
import ast
import html
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime
from itertools import combinations
from pathlib import Path

try:
    import lizard
    from radon.complexity import cc_rank, cc_visit
    from radon.metrics import h_visit, mi_rank, mi_visit
    from radon.raw import analyze
except ImportError:
    sys.exit("radon or lizard is not installed.  Run: make venv")

ROOT = Path(__file__).resolve().parent.parent
RUFF_RULES = ["C901", "PLR0911", "PLR0912", "PLR0913", "PLR0915"]
RUFF_MAX_COMPLEXITY = 10
# Functions listed as hotspots: radon complexity of at least HOTSPOT_CC
# (rank C and worse), cognitive complexity of at least HOTSPOT_COGNITIVE
# (SonarSource's default threshold), or any ruff finding.
HOTSPOT_CC = 11
HOTSPOT_COGNITIVE = 15
# Smallest duplicated block reported, in tokens (lizard's default).
DUPLICATE_TOKENS = 70
# Two modules are reported when they share at least this many keys.
SHARED_KEYS = 5
# A string counts as a key when it looks like an identifier.
_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{2,}$")
RULE_TEXT = {
    "C901": "complexity",
    "PLR0911": "returns",
    "PLR0912": "branches",
    "PLR0913": "arguments",
    "PLR0915": "statements",
}


# ── Collection ───────────────────────────────────────────────────────────────


def ruff_findings(src: Path) -> list[dict]:
    """Return the ruff complexity findings for *src* (never fails on them)."""
    cmd = [
        "ruff",
        "check",
        str(src),
        "--select",
        ",".join(RUFF_RULES),
        "--config",
        f"lint.mccabe.max-complexity={RUFF_MAX_COMPLEXITY}",
        "--output-format",
        "json",
        "--exit-zero",
        "--no-cache",
    ]
    out = subprocess.run(cmd, capture_output=True, text=True, check=True, cwd=ROOT)
    findings = []
    for item in json.loads(out.stdout or "[]"):
        findings.append(
            {
                "file": _rel(Path(item["filename"])),
                "line": item["location"]["row"],
                "rule": item["code"],
                "message": item["message"],
            }
        )
    return findings


def radon_metrics(src: Path) -> tuple[list[dict], list[dict]]:
    """Return (modules, functions) measured by radon for the files of *src*."""
    modules, functions = [], []
    for path in sorted(src.rglob("*.py")):
        code = path.read_text(encoding="utf-8")
        rel = _rel(path)
        raw = analyze(code)
        blocks = [b for b in cc_visit(code) if b.letter in "FM"]
        mi = mi_visit(code, multi=True)
        hal = h_visit(code).total
        for b in blocks:
            functions.append(
                {
                    "file": rel,
                    "line": b.lineno,
                    "name": b.fullname,
                    "cc": b.complexity,
                    "rank": cc_rank(b.complexity),
                    "length": b.endline - b.lineno + 1,
                }
            )
        ccs = [b.complexity for b in blocks]
        modules.append(
            {
                "file": rel,
                "sloc": raw.sloc,
                "comments": raw.comments + raw.multi,
                "functions": len(blocks),
                "cc_max": max(ccs, default=0),
                "cc_avg": round(sum(ccs) / len(ccs), 1) if ccs else 0,
                "mi": round(mi, 1),
                "mi_rank": mi_rank(mi),
                "h_difficulty": round(hal.difficulty, 1),
                "h_bugs": round(hal.bugs, 2),
            }
        )
    return modules, functions


def lizard_metrics(src: Path) -> tuple[dict, list[list[dict]], float]:
    """Return (functions, duplicates, duplicate rate) measured by lizard.

    *functions* maps (file, line) to the cognitive complexity, nesting depth
    and parameter count of the function defined there; *duplicates* lists
    the duplicated blocks, each as the code ranges that hold a copy."""
    exts = lizard.get_extensions(["cognitive", "ns", "duplicate"])
    dup = exts[-1]
    functions = {}
    for info in lizard.analyze([str(src)], exts=exts):
        rel = _rel(Path(info.filename))
        for f in info.function_list:
            functions[(rel, f.start_line)] = {
                "cognitive": f.cognitive_complexity,
                "nesting": f.max_nested_structures,
                "params": f.parameter_count,
            }
    duplicates = [
        [
            {
                "file": _rel(Path(snippet.file_name)),
                "start": snippet.start_line,
                "end": snippet.end_line,
            }
            for snippet in block
        ]
        for block in dup.get_duplicates(min_duplicate_tokens=DUPLICATE_TOKENS)
    ]
    return functions, duplicates, round((dup.duplicate_rate() or 0) * 100, 2)


def _keys_and_imports(tree: ast.AST) -> tuple[set[str], set[str]]:
    """Return the string keys used in *tree* and the modules it imports."""
    keys: set[str] = set()
    imports: set[str] = set()

    def add(node) -> None:
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and _KEY_RE.match(node.value)
        ):
            keys.add(node.value)

    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript):
            add(node.slice)
        elif isinstance(node, ast.Dict):
            for key in node.keys:
                add(key)
        elif isinstance(node, ast.Compare) and isinstance(
            node.ops[0], (ast.In, ast.NotIn)
        ):
            add(node.left)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in ("get", "pop", "setdefault")
            and node.args
        ):
            add(node.args[0])
        elif isinstance(node, ast.Import):
            imports.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
            imports.update(f"{node.module}.{alias.name}" for alias in node.names)
    return keys, imports


def shared_keys(src: Path) -> list[dict]:
    """Return the pairs of modules sharing at least SHARED_KEYS keys, most
    first.  ``owner`` names the module that holds the keys for both (one of
    the two when it imports the other, else a module both import), None
    when each keeps its own copy.  The hand-written *_ui.py layouts are
    left out."""
    keys: dict[str, set[str]] = {}
    raw_imports: dict[str, set[str]] = {}
    names: dict[str, str] = {}
    for path in sorted(src.rglob("*.py")):
        if path.name.endswith("_ui.py"):
            continue
        rel = _rel(path)
        parts = list(path.relative_to(src).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        names[".".join([src.name, *parts])] = rel
        tree = ast.parse(path.read_text(encoding="utf-8"))
        keys[rel], raw_imports[rel] = _keys_and_imports(tree)
    imports = {
        f: {names[m] for m in deps if m in names} for f, deps in raw_imports.items()
    }
    pairs = []
    for a, b in combinations(keys, 2):
        shared = keys[a] & keys[b]
        if len(shared) < SHARED_KEYS:
            continue
        if b in imports[a] or a in imports[b]:
            owner = b if b in imports[a] else a
        else:
            common = sorted(imports[a] & imports[b])
            holders = [c for c in common if len(keys[c] & shared) * 2 >= len(shared)]
            owner = holders[0] if holders else None
        pairs.append({"files": [a, b], "keys": sorted(shared), "owner": owner})
    pairs.sort(key=lambda p: (p["owner"] is not None, -len(p["keys"]), p["files"]))
    return pairs


def git_churn(src: Path, since: str) -> dict[str, int] | None:
    """Return the number of commits touching each file since *since*."""
    try:
        out = subprocess.run(
            ["git", "log", f"--since={since}", "--format=", "--name-only", "--", src],
            capture_output=True,
            text=True,
            check=True,
            cwd=ROOT,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    counts = Counter(line for line in out.stdout.splitlines() if line.endswith(".py"))
    return dict(counts) or None


def coverage_by_file(xml_path: Path) -> dict[str, float] | None:
    """Return the line coverage (percent) of each file in a Cobertura report."""
    if not xml_path.is_file():
        return None
    tree = ET.parse(xml_path)
    sources = [Path(s.text or "") for s in tree.iter("source")]
    result = {}
    for cls in tree.iter("class"):
        name = cls.get("filename", "")
        for base in sources or [ROOT]:
            candidate = (base / name).resolve()
            if candidate.is_file():
                name = _rel(candidate)
                break
        result[name] = round(float(cls.get("line-rate", 0)) * 100, 1)
    return result


def _rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


# ── Analysis ─────────────────────────────────────────────────────────────────


def hotspots(
    functions: list[dict],
    findings: list[dict],
    churn: dict[str, int] | None,
    coverage: dict[str, float] | None,
) -> list[dict]:
    """Functions over the radon or cognitive threshold or flagged by ruff,
    hardest to follow first."""
    by_def = {(f["file"], f["line"]): f for f in functions}
    rules: dict[tuple[str, int], list[str]] = {}
    for item in findings:
        rules.setdefault((item["file"], item["line"]), []).append(item["rule"])
    keys = {
        k
        for k, f in by_def.items()
        if f["cc"] >= HOTSPOT_CC or (f["cognitive"] or 0) >= HOTSPOT_COGNITIVE
    } | set(rules)
    result = []
    for key in keys:
        func = by_def.get(key)
        if func is None:  # a ruff finding on something radon does not list
            continue
        result.append(
            {
                **func,
                "rules": sorted(rules.get(key, [])),
                "churn": (churn or {}).get(func["file"]),
                "coverage": (coverage or {}).get(func["file"]),
            }
        )
    result.sort(key=lambda f: (-(f["cognitive"] or 0), -f["cc"], f["file"]))
    return result


def summarize(modules, functions, findings, hot, duplication, pairs) -> dict:
    ranks = Counter(f["rank"] for f in functions)
    return {
        "modules": len(modules),
        "sloc": sum(m["sloc"] for m in modules),
        "functions": len(functions),
        "cc_ranks": {r: ranks.get(r, 0) for r in "ABCDEF"},
        "mi_ranks": dict(Counter(m["mi_rank"] for m in modules)),
        "ruff": dict(sorted(Counter(f["rule"] for f in findings).items())),
        "hotspots": len(hot),
        "duplicate_blocks": len(duplication["blocks"]),
        "duplicate_rate": duplication["rate"],
        "unowned_key_pairs": sum(1 for p in pairs if p["owner"] is None),
    }


# ── Output ───────────────────────────────────────────────────────────────────


def write_markdown(path: Path, summary: dict, hot: list[dict], pairs) -> None:
    ranks = " · ".join(f"{r}: {n}" for r, n in summary["cc_ranks"].items())
    ruff = ", ".join(f"{r} ({RULE_TEXT[r]}): {n}" for r, n in summary["ruff"].items())
    lines = [
        "## Code metrics",
        "",
        f"{summary['modules']} modules, {summary['sloc']} SLOC, "
        f"{summary['functions']} functions.",
        "",
        f"- Complexity ranks (radon): {ranks}",
        f"- Ruff findings: {ruff or 'none'}",
        f"- Hotspots: {summary['hotspots']}",
        f"- Duplicated code: {summary['duplicate_rate']}% "
        f"({summary['duplicate_blocks']} blocks)",
        f"- Modules sharing keys without a common reference: "
        f"{summary['unowned_key_pairs']}",
    ]
    for p in pairs:
        if p["owner"] is None:
            lines.append(
                f"  - `{p['files'][0]}` and `{p['files'][1]}`: "
                + ", ".join(f"`{k}`" for k in p["keys"])
            )
    lines += [
        "",
        "| Function | File | Cognitive | CC | Ruff | Commits | Coverage |",
        "|---|---|---:|---:|---|---:|---:|",
    ]
    for f in hot[:15]:
        lines.append(
            f"| `{f['name']}` | `{f['file']}:{f['line']}` | {_opt(f['cognitive'])} "
            f"| {f['cc']} ({f['rank']}) | {', '.join(f['rules'])} "
            f"| {_opt(f['churn'])} | {_opt(f['coverage'], '%')} |"
        )
    lines += ["", "Full report: `index.html` in the *code-metrics* artifact."]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _opt(value, suffix: str = "") -> str:
    return "–" if value is None else f"{value}{suffix}"


_CSS = """
body { font-family: system-ui, sans-serif; margin: 2em; color: #222; }
h1 { margin-bottom: 0; } .meta { color: #666; margin-top: .3em; }
.cards { display: flex; gap: 1em; flex-wrap: wrap; margin: 1.5em 0; }
.card { border: 1px solid #ddd; border-radius: 6px; padding: .8em 1.2em; }
.card b { display: block; font-size: 1.6em; }
table { border-collapse: collapse; margin: 1em 0 2em; font-size: .9em; }
th, td { border: 1px solid #ddd; padding: .3em .6em; text-align: left; }
th { background: #f4f4f4; cursor: pointer; user-select: none; }
th:hover { background: #e8e8e8; }
td.n { text-align: right; font-variant-numeric: tabular-nums; }
code { font-size: .95em; }
.A, .B { color: #2a7a2a; } .C { color: #b07800; }
.D, .E, .F { color: #c0392b; font-weight: bold; }
.low { color: #c0392b; } .note { color: #666; max-width: 60em; }
"""

_JS = """
document.querySelectorAll("table.sortable th").forEach((th, col) => {
  th.addEventListener("click", () => {
    const body = th.closest("table").tBodies[0];
    const asc = th.dataset.dir !== "asc";
    th.closest("tr").querySelectorAll("th").forEach(h => delete h.dataset.dir);
    th.dataset.dir = asc ? "asc" : "desc";
    const key = td => td.dataset.v ?? td.textContent;
    [...body.rows].sort((a, b) => {
      const x = key(a.cells[col]), y = key(b.cells[col]);
      const nx = parseFloat(x), ny = parseFloat(y);
      const c = isNaN(nx) || isNaN(ny) ? x.localeCompare(y) : nx - ny;
      return asc ? c : -c;
    }).forEach(r => body.appendChild(r));
  });
});
"""


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(r) + "</tr>" for r in rows)
    return (
        f'<table class="sortable"><thead><tr>{head}</tr></thead>'
        f"<tbody>{body}</tbody></table>"
    )


def _td(value, cls: str = "", sort=None) -> str:
    text = "–" if value is None else html.escape(str(value))
    v = "" if sort is None else f' data-v="{sort}"'
    c = f' class="{cls}"' if cls else ""
    return f"<td{c}{v}>{text}</td>"


def _num(value, suffix: str = "", cls: str = "") -> str:
    sort = -1 if value is None else value
    text = None if value is None else f"{value}{suffix}"
    return _td(text, f"n {cls}".strip(), sort)


def _cov(value) -> str:
    return _num(value, "%", "low" if value is not None and value < 80 else "")


def write_html(path: Path, data: dict) -> None:
    s, hot = data["summary"], data["hotspots"]
    cards = [
        ("Modules", s["modules"]),
        ("SLOC", s["sloc"]),
        ("Functions", s["functions"]),
        ("Rank C–F", sum(s["cc_ranks"][r] for r in "CDEF")),
        ("Ruff findings", sum(s["ruff"].values())),
        ("Duplicated", f"{s['duplicate_rate']}%"),
        ("Unshared formats", s["unowned_key_pairs"]),
    ]
    hot_rows = [
        [
            _td(f["name"]),
            _td(f"{f['file']}:{f['line']}"),
            _num(f["cognitive"], cls=_cog_class(f["cognitive"])),
            _num(f["nesting"]),
            _num(f["cc"], cls=f["rank"]),
            _td(f["rank"], f["rank"]),
            _num(f["length"]),
            _td(", ".join(f"{r} ({RULE_TEXT[r]})" for r in f["rules"])),
            _num(f["churn"]),
            _cov(f["coverage"]),
        ]
        for f in hot
    ]
    mod_rows = [
        [
            _td(m["file"]),
            _num(m["sloc"]),
            _num(m["comments"]),
            _num(m["functions"]),
            _num(m["cc_max"], cls=cc_rank(m["cc_max"]) if m["cc_max"] else ""),
            _num(m["cc_avg"]),
            _num(m["mi"], cls=m["mi_rank"]),
            _num(m["h_difficulty"]),
            _num(m["h_bugs"]),
            _num(m["churn"]),
            _cov(m["coverage"]),
        ]
        for m in data["modules"]
    ]
    ruff_rows = [
        [
            _td(f"{f['file']}:{f['line']}"),
            _td(f["rule"]),
            _td(f["message"]),
        ]
        for f in data["ruff"]
    ]
    dup_rows = [
        [
            _num(len(block)),
            _num(block[0]["end"] - block[0]["start"] + 1),
            _td(" · ".join(f"{c['file']}:{c['start']}–{c['end']}" for c in block)),
        ]
        for block in data["duplication"]["blocks"]
    ]
    key_rows = [
        [
            _td(p["files"][0]),
            _td(p["files"][1]),
            _num(len(p["keys"])),
            _td(
                p["owner"] or "none — each keeps its copy", "" if p["owner"] else "low"
            ),
            _td(", ".join(p["keys"])),
        ]
        for p in data["shared_keys"]
    ]
    churn_note = (
        f"Commits: number of commits touching the file since {data['since']}."
        if data["has_churn"]
        else "Commits: no git history available."
    )
    cov_note = (
        "Coverage: line coverage of the file (coverage.xml)."
        if data["has_coverage"]
        else "Coverage: no coverage.xml (run <code>make test</code> first)."
    )
    cards_html = "".join(f'<div class="card"><b>{v}</b>{k}</div>' for k, v in cards)
    hot_table = _table(
        ["Function", "Location", "Cognitive", "Nesting", "CC", "Rank", "Lines"]
        + ["Ruff", "Commits", "Coverage"],
        hot_rows,
    )
    dup_table = _table(["Copies", "Lines", "Locations"], dup_rows)
    key_table = _table(
        ["Module", "Module", "Keys", "Reference", "Shared keys"], key_rows
    )
    mod_table = _table(
        ["File", "SLOC", "Comments", "Functions", "CC max", "CC avg", "MI"]
        + ["Difficulty", "Bugs", "Commits", "Coverage"],
        mod_rows,
    )
    ruff_table = _table(["Location", "Rule", "Message"], ruff_rows)
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>PBRenamer — code metrics</title><style>{_CSS}</style></head><body>
<h1>PBRenamer — code metrics</h1>
<p class="meta">{html.escape(data["generated"])} · radon {data["radon"]} ·
lizard {data["lizard"]} · {html.escape(data["ruff_version"])}</p>
<div class="cards">{cards_html}</div>
<h2>Hotspots</h2>
<p class="note">Functions with a cognitive complexity of {HOTSPOT_COGNITIVE} or
more, a radon complexity of {HOTSPOT_CC} or more (rank C and worse), or flagged
by ruff; hardest to follow first. Cognitive: cognitive complexity (lizard,
SonarSource method: how hard the code is to follow; each nesting level adds to
the cost of a branch). Caution: a long series of <code>if key == …</code>
cases is a dispatch that reads at a glance, yet scores high on both measures:
the method counts a <code>switch</code> (<code>match</code> in Python) once,
but each <code>if</code> of a chain, and each nested
<code>a if c else b</code> for one more per level. Such a function is a
table written as code; a table or a <code>match</code> brings the score down.
Nesting: deepest nesting of control structures. CC:
cyclomatic complexity, the number of paths to test (radon, which also counts
boolean operators: it can exceed ruff's value). Rank: A 1–5, B 6–10, C 11–20,
D 21–30, E 31–40, F 41+. {churn_note} {cov_note}
Click a column header to sort.</p>
{hot_table}
<h2>Shared keys</h2>
<p class="note">Pairs of modules using at least {SHARED_KEYS} of the same string
keys (<code>cfg["separator"]</code>, <code>{{"case": …}}</code>,
<code>"filter" in cfg</code>, <code>cfg.get("mode")</code>). Reference: the
module that holds the keys for both, one of the two when it imports the other,
else a module both import. <b>None</b>: each module keeps its own copy of the
format, and a key added or renamed on one side is easily forgotten on the other
(as the named saves, read in three places until #27). Put the format in
one module that both use. The hand-written <code>*_ui.py</code> layouts are
left out.</p>
{key_table}
<h2>Duplicated code</h2>
<p class="note">Blocks of at least {DUPLICATE_TOKENS} tokens found more than
once (lizard; names and literals are ignored, so copies with renamed variables
count). {data["duplication"]["rate"]}% of the code is duplicated. Lines: size
of the first copy.</p>
{dup_table}
<h2>Modules</h2>
<p class="note">SLOC: source lines of code. MI: maintainability index (radon,
0–100; A ≥ 20, B 10–19, C &lt; 10). Difficulty and Bugs: Halstead metrics
(difficulty to write or understand the code, estimated number of delivered
bugs); compare modules, the absolute values mean little.</p>
{mod_table}
<h2>Ruff findings</h2>
<p class="note">Rules {", ".join(RUFF_RULES)}, McCabe threshold
{RUFF_MAX_COMPLEXITY}, pylint defaults for the others.</p>
{ruff_table}
<script>{_JS}</script>
</body></html>
"""
    path.write_text(page, encoding="utf-8")


def _cog_class(value) -> str:
    if value is None or value < HOTSPOT_COGNITIVE:
        return ""
    return "F" if value >= 2 * HOTSPOT_COGNITIVE else "C"


def print_summary(summary: dict, hot: list[dict], pairs, out: Path) -> None:
    ranks = "  ".join(f"{r}:{n}" for r, n in summary["cc_ranks"].items())
    print(
        f"{summary['modules']} modules, {summary['sloc']} SLOC, "
        f"{summary['functions']} functions"
    )
    print(f"Complexity ranks (radon): {ranks}")
    print(f"Ruff findings: {sum(summary['ruff'].values())} {summary['ruff']}")
    print(
        f"Duplicated code: {summary['duplicate_rate']}% "
        f"({summary['duplicate_blocks']} blocks)"
    )
    print(
        "Modules sharing keys without a common reference: "
        f"{summary['unowned_key_pairs']}"
    )
    for p in pairs:
        if p["owner"] is None:
            print(f"  {p['files'][0]} / {p['files'][1]}: {', '.join(p['keys'])}")
    print(f"Hotspots: {summary['hotspots']} (top 10, cognitive / cyclomatic)")
    for f in hot[:10]:
        rules = ",".join(f["rules"])
        print(
            f"  {_opt(f['cognitive']):>3} {f['cc']:>3}  {f['file']}:{f['line']}  "
            f"{f['name']}  {rules}"
        )
    print(f"Report: {out / 'index.html'}")


# ── Main ─────────────────────────────────────────────────────────────────────


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--src", type=Path, default=ROOT / "src" / "pbrenamer")
    parser.add_argument("--out", type=Path, default=ROOT / "build" / "metrics")
    parser.add_argument("--coverage", type=Path, default=ROOT / "coverage.xml")
    parser.add_argument(
        "--since", default="6.months", help="git history period (default 6.months)"
    )
    args = parser.parse_args(argv)

    import radon

    findings = ruff_findings(args.src)
    modules, functions = radon_metrics(args.src)
    by_lizard, blocks, rate = lizard_metrics(args.src)
    for f in functions:
        extra = by_lizard.get((f["file"], f["line"]), {})
        f["cognitive"] = extra.get("cognitive")
        f["nesting"] = extra.get("nesting")
    duplication = {"rate": rate, "blocks": blocks}
    pairs = shared_keys(args.src)
    churn = git_churn(args.src, args.since)
    coverage = coverage_by_file(args.coverage)
    for m in modules:
        m["churn"] = (churn or {}).get(m["file"])
        m["coverage"] = (coverage or {}).get(m["file"])
    hot = hotspots(functions, findings, churn, coverage)
    summary = summarize(modules, functions, findings, hot, duplication, pairs)
    ruff_version = subprocess.run(
        ["ruff", "--version"], capture_output=True, text=True, check=False
    ).stdout.strip()
    data = {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "radon": radon.__version__,
        "lizard": lizard.version,
        "ruff_version": ruff_version,
        "since": args.since,
        "has_churn": churn is not None,
        "has_coverage": coverage is not None,
        "summary": summary,
        "hotspots": hot,
        "modules": modules,
        "functions": functions,
        "ruff": findings,
        "duplication": duplication,
        "shared_keys": pairs,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "metrics.json").write_text(json.dumps(data, indent=2), "utf-8")
    write_markdown(args.out / "summary.md", summary, hot, pairs)
    write_html(args.out / "index.html", data)
    print_summary(summary, hot, pairs, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
