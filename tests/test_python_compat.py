"""Guard: the CI runners use Python 3.11 (pyproject allows >=3.10). Newer interpreters accept f-string
constructs that older ones reject (PEP 701). This test finds them when run on a newer Python."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def offenders():
    out = []
    for folder in ("src", "scripts", "tests"):
        for p in sorted((ROOT / folder).rglob("*.py")):
            src = p.read_text()
            for node in ast.walk(ast.parse(src)):
                if not isinstance(node, ast.JoinedStr):
                    continue
                seg = (ast.get_source_segment(src, node) or "").lstrip("fFrRbBuU")
                quote = seg[:3] if seg[:3] in ('"""', "'''") else seg[:1]
                for v in node.values:
                    if isinstance(v, ast.FormattedValue):
                        expr = ast.get_source_segment(src, v.value) or ""
                        if "\\" in expr or "#" in expr or (quote and quote[0] in expr) or ("\n" in expr and len(quote) == 1):
                            out.append(f"{p.relative_to(ROOT)}:{node.lineno}: {expr[:60]!r}")
    return out


def test_no_python_312_only_fstrings():
    assert offenders() == []


def test_all_python_files_compile():
    for folder in ("src", "scripts", "tests"):
        for p in (ROOT / folder).rglob("*.py"):
            compile(p.read_text(), str(p), "exec")
