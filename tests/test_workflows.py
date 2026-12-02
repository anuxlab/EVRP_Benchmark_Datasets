"""Workflow files must be valid for GitHub: duplicate keys are rejected there but silently accepted by many YAML
loaders (PyYAML keeps the last one), so check for them explicitly."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def duplicate_keys(text: str) -> list:
    """Indentation-based scan for repeated keys inside one mapping (ignores block-scalar bodies such as `run: |`)."""
    problems, stack, block_indent = [], [], None          # stack: [(indent, set_of_keys)]
    for n, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        if block_indent is not None:
            if indent > block_indent:
                continue                                   # inside a `|` / `>` block scalar
            block_indent = None
        line = raw.strip()
        if line.startswith("- "):                          # a list item starts a fresh mapping at the key's column
            indent += 2
            line = line[2:].strip()
            while stack and stack[-1][0] >= indent:
                stack.pop()
        if ":" not in line:
            continue
        key = line.split(":", 1)[0].strip().strip("\"'")
        if not key or " " in key.replace("${{", "").replace("}}", "").strip() and not key.startswith("${{"):
            continue
        while stack and stack[-1][0] > indent:
            stack.pop()
        if not stack or stack[-1][0] < indent:
            stack.append((indent, set()))
        if key in stack[-1][1]:
            problems.append(f"line {n}: duplicate key {key!r}")
        stack[-1][1].add(key)
        if line.split(":", 1)[1].strip() in ("|", ">", "|-", ">-", "|+", ">+"):
            block_indent = indent
    return problems


def test_no_duplicate_keys_in_any_workflow():
    for f in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        assert duplicate_keys(f.read_text()) == [], f.name


def test_detector_catches_the_error_github_reported():
    broken = (
        "on:\n  workflow_dispatch:\n    inputs:\n      a:\n        type: string\n      b:\n        type: string\n      a:\n        type: choice\n"
        "jobs:\n  j:\n    steps:\n      - name: x\n        env:\n          P: 1\n          P: 2\n        run: |\n          echo hi\n          echo hi\n")
    found = duplicate_keys(broken)
    assert any("'a'" in p for p in found) and any("'P'" in p for p in found) and len(found) == 2
    ok = "steps:\n  - name: a\n    run: |\n      x: 1\n      x: 2\n  - name: a\n    run: y\n"
    assert duplicate_keys(ok) == []                        # block scalars and repeated keys in separate list items are fine


def test_workflows_load_and_have_no_duplicates_by_strict_yaml_loader():
    try:
        import yaml
    except ImportError:
        return                                             # optional; the text scan above always runs

    class Strict(yaml.SafeLoader):
        pass

    def mapping(loader, node, deep=False):
        keys = [loader.construct_object(k, deep=deep) for k, _ in node.value]
        dups = {k for k in keys if keys.count(k) > 1}
        if dups:
            raise ValueError(f"duplicate keys {sorted(dups)}")
        return yaml.SafeLoader.construct_mapping(loader, node, deep)

    Strict.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)
    for f in sorted((ROOT / ".github" / "workflows").glob("*.yml")):
        yaml.load(f.read_text(), Loader=Strict)
