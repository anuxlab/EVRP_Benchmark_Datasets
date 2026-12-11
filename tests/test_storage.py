import gzip
import os

from evrp_bench import storage


def test_names_of_compressed_and_split_files():
    assert storage.logical_name("a.xml") == "a.xml"
    assert storage.logical_name("a.xml.gz") == "a.xml"
    assert storage.logical_name("a.xml.gz.part003") == "a.xml"
    assert storage.is_extra_part("a.xml.gz.part002") and not storage.is_extra_part("a.xml.gz.part001")
    assert not storage.is_extra_part("a.xml.gz") and not storage.is_extra_part("part002.xml")


def test_small_files_are_copied_large_files_gzipped_and_nothing_is_lost(tmp_path):
    small, big = tmp_path / "small.txt", tmp_path / "big.txt"
    small.write_text("hello")
    big.write_bytes(os.urandom(2000) + b"abc" * 5000)
    out = tmp_path / "out"
    assert storage.store_file(small, out / "small.txt", compress_above=1000) == [out / "small.txt"]
    written = storage.store_file(big, out / "big.txt", compress_above=1000, part_size=10**9)
    assert written == [out / "big.txt.gz"] and not (out / "big.txt").exists()
    assert storage.read_bytes(out / "big.txt.gz") == big.read_bytes()


def test_gzip_output_is_deterministic(tmp_path):
    f = tmp_path / "d.txt"
    f.write_bytes(b"0123456789" * 1000)
    a = storage.store_file(f, tmp_path / "a" / "d.txt", compress_above=10)[0].read_bytes()
    b = storage.store_file(f, tmp_path / "b" / "d.txt", compress_above=10)[0].read_bytes()
    assert a == b


def test_split_parts_join_back_to_the_original(tmp_path):
    f = tmp_path / "x.dat"
    data = os.urandom(60_000)                                  # random data does not compress: forces several parts
    f.write_bytes(data)
    written = storage.store_file(f, tmp_path / "o" / "x.dat", compress_above=100, part_size=20_000)
    assert len(written) >= 3 and written[0].name == "x.dat.gz.part001" and not (tmp_path / "o" / "x.dat.gz").exists()
    assert all(p.stat().st_size <= 20_000 for p in written)
    assert storage.read_bytes(written[0]) == data              # from the first part
    assert storage.read_bytes(tmp_path / "o" / "x.dat.gz") == data   # from the logical .gz name
    joined = b"".join(p.read_bytes() for p in written)         # what `cat x.dat.gz.part* | gunzip` does
    assert gzip.decompress(joined) == data


def test_xml_problem_streams_and_reports_errors(tmp_path):
    ok, bad = tmp_path / "ok.xml", tmp_path / "bad.xml"
    ok.write_text("<a><b/></a>")
    bad.write_text("<a><b></a>")
    assert storage.xml_problem(ok) is None
    assert storage.xml_problem(bad).startswith("XML_PARSE_ERROR")
