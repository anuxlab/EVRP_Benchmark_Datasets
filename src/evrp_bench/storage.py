"""Lossless storage of large data files, so that a dataset is never stored incompletely.

GitHub warns above 50 MB and rejects files above 100 MB. Instead of skipping a large file, ``store_file``

1. copies it unchanged when it is at most ``compress_above`` bytes;
2. otherwise stores it gzip-compressed as ``<name>.gz`` (deterministic: no timestamp, so re-runs give identical bytes);
3. when the compressed file is still larger than ``part_size``, splits it into ``<name>.gz.part001``, ``.part002`` ...

``open_data`` / ``read_bytes`` read all three forms; joining the parts with ``cat`` and running ``gunzip`` also restores the original.
Standard library only.
"""
from __future__ import annotations

import gzip
import io
import re
import shutil
from pathlib import Path
from typing import BinaryIO

MB = 1048576
PART_RE = re.compile(r"^(?P<base>.+\.gz)\.part(?P<n>\d{3,})$")
CHUNK = 1 << 20


def is_extra_part(name: str) -> bool:
    """True for ``x.gz.part002`` and later: they belong to the file that starts at ``x.gz.part001``."""
    m = PART_RE.match(name)
    return bool(m and int(m.group("n")) > 1)


def logical_name(name: str) -> str:
    """Name of the original file: ``a.xml.gz.part001`` -> ``a.xml``; ``a.xml.gz`` -> ``a.xml``; ``a.xml`` -> ``a.xml``."""
    m = PART_RE.match(name)
    if m:
        name = m.group("base")
    return name[:-3] if name.lower().endswith(".gz") else name


def part_paths(path: Path) -> list:
    """All parts of a split file, given any one path of it (or the ``.gz`` name it would have had)."""
    m = PART_RE.match(path.name)
    base = m.group("base") if m else path.name
    return sorted(p for p in path.parent.glob(base + ".part*") if PART_RE.match(p.name))


def open_data(path) -> BinaryIO:
    """Open a data file for reading, whether it is plain, gzip-compressed or split into parts (returns a binary file object)."""
    path = Path(path)
    if PART_RE.match(path.name) or (not path.exists() and part_paths(path)):
        data = b"".join(p.read_bytes() for p in part_paths(path))
        return gzip.GzipFile(fileobj=io.BytesIO(data))
    if path.name.lower().endswith(".gz"):
        return gzip.open(path, "rb")
    return open(path, "rb")


def read_bytes(path) -> bytes:
    with open_data(path) as f:
        return f.read()


def store_file(src: Path, dest: Path, compress_above: int = 50 * MB, part_size: int = 90 * MB) -> list:
    """Store ``src`` as ``dest`` (or ``dest.gz`` / ``dest.gz.partNNN``). Returns the paths written. Never drops data."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.stat().st_size <= compress_above:
        shutil.copy2(src, dest)
        return [dest]
    gz = dest.with_name(dest.name + ".gz")
    with open(src, "rb") as fin, open(gz, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0) as fout:
        shutil.copyfileobj(fin, fout, CHUNK)
    if gz.stat().st_size <= part_size:
        return [gz]
    parts = []
    with open(gz, "rb") as f:
        n = 1
        while True:
            block = f.read(part_size)
            if not block:
                break
            p = gz.with_name(f"{gz.name}.part{n:03d}")
            p.write_bytes(block)
            parts.append(p)
            n += 1
    gz.unlink()
    return parts


def xml_problem(path: Path) -> str | None:
    """Well-formedness check that streams the file (for XML too large to load as a tree). Returns the error text or None."""
    import xml.etree.ElementTree as ET
    try:
        for _event, elem in ET.iterparse(str(path), events=("end",)):
            elem.clear()
    except ET.ParseError as e:
        return f"XML_PARSE_ERROR: {e}"
    return None
