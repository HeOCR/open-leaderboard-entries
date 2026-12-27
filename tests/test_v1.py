"""Leaderboard v1: entry paths, the PR check from Git objects and the board rows, with an invented scorer."""
import json
from pathlib import Path
import subprocess
import sys
import types

import pytest

from openlb import v1
from openlb.v1 import Refused

READER = {"name": "Example OCR", "version": "1.2", "license": "MIT", "weights": "open", "type": "open"}


def entry(**changes):
    value = {"schema": "heocr.submission.v1", "set": "p-mod-open-v0", "reader": dict(READER),
             "settings": "example-ocr 1.2 defaults: example-ocr run IMAGE", "text_format": "plain", "predictions": {"p1": "x"}}
    value.update(changes)
    return json.dumps(value).encode()


class FakeBench(types.SimpleNamespace):
    def __init__(self):
        super().__init__()
        self.cer = {"Example OCR": 0.2, "Other": 0.1}

    def load(self, path):
        return json.loads(Path(path).read_text()), "d" * 64

    def check(self, value, units=None):
        if value["set"] != "p-mod-open-v0":
            raise ValueError("does not accept")

    def score(self, path, data_dir=None):
        value = json.loads(Path(path).read_text())
        return {"set": value["set"], "reader": value["reader"], "submission_sha256": "d" * 64,
                "headline": {"metric": "micro_page_cer", "view": "filtered", "value": self.cer[value["reader"]["name"]]},
                "scorer": {"package": "heocr-bench", "version": "0.1.0"}}


@pytest.fixture(autouse=True)
def fake(monkeypatch):
    monkeypatch.setattr(v1, "bench", lambda: FakeBench())


def run(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(cwd)})


def head(cwd):
    return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=cwd, text=True).strip()


def test_slug():
    assert v1.slug(READER) == "example-ocr-1.2"
    assert v1.slug({"name": "  עברית OCR!! ", "version": "2"}) == "ocr-2"


def test_good_entry_is_scored():
    row = v1.check_file("entries/p-mod-open-v0/example-ocr-1.2.json", entry())
    assert row["headline"]["value"] == 0.2


@pytest.mark.parametrize("path,data,message", [
    ("entries/p-mod-open-v0/Example.json", entry(), "Expected the path"),
    ("entries/p-mod-open-v0/wrong-name.json", entry(), "file name must be example-ocr-1.2.json"),
    ("entries/dictarashi-test/example-ocr-1.2.json", entry(), "is under dictarashi-test"),
    ("entries/p-mod-open-v0/example-ocr-1.2.json", entry(set="a-set-not-listed"), "does not accept"),
    ("entries/p-mod-open-v0/example-ocr-1.2.json", b"not json", "Expecting|not|JSON|Extra"),
])
def test_bad_entries_are_refused(path, data, message):
    with pytest.raises((Refused, ValueError, json.JSONDecodeError)):
        v1.check_file(path, data)


def test_pr_must_add_exactly_one_file(tmp_path):
    run("init", "-q", "-b", "main", cwd=tmp_path)
    (tmp_path / "README.md").write_text("x")
    run("add", "-A", cwd=tmp_path)
    run("commit", "-qm", "base", cwd=tmp_path)
    base = head(tmp_path)
    (tmp_path / "entries/p-mod-open-v0").mkdir(parents=True)
    (tmp_path / "entries/p-mod-open-v0/example-ocr-1.2.json").write_bytes(entry())
    run("add", "-A", cwd=tmp_path)
    run("commit", "-qm", "add", cwd=tmp_path)
    good = head(tmp_path)
    relative, row = v1.check_pr(base, good, cwd=tmp_path)
    assert relative.endswith("example-ocr-1.2.json") and row["headline"]["value"] == 0.2
    (tmp_path / "other.txt").write_text("y")
    (tmp_path / "entries/p-mod-open-v0/other-1.json").write_bytes(entry(reader={**READER, "name": "Other", "version": "1"}))
    run("add", "-A", cwd=tmp_path)
    run("commit", "-qm", "two", cwd=tmp_path)
    with pytest.raises(Refused, match="exactly one entry"):
        v1.check_pr(base, head(tmp_path), cwd=tmp_path)


def test_board_rows_sorted_lowest_error_first(tmp_path):
    folder = tmp_path / "entries/p-mod-open-v0"
    folder.mkdir(parents=True)
    (folder / "example-ocr-1.2.json").write_bytes(entry())
    (folder / "other-1.json").write_bytes(entry(reader={**READER, "name": "Other", "version": "1"}))
    rows = v1.build_rows(tmp_path)
    assert [r["reader"]["name"] for r in rows["rows"]] == ["Other", "Example OCR"]
    assert rows["rows"][0]["entry"] == "entries/p-mod-open-v0/other-1.json"
    assert rows["schema"] == "heocr.board-rows.v1" and rows["scorers"] == [("heocr-bench", "0.1.0")]


def test_make_entry_from_a_bench_directory(tmp_path):
    from openlb import make_entry

    folder = tmp_path / "out"
    folder.mkdir()
    (folder / "p1.txt").write_text("שלום", encoding="utf-8")
    (folder / "metadata.json").write_text(json.dumps({"reader": "Example OCR", "version": "1.2", "license": "MIT", "weights": "open",
                                                      "params": {}, "text_format": "plain"}))
    value = make_entry.make(folder, "p-mod-open-v0", "open", "example-ocr 1.2 defaults: example-ocr run IMAGE", "https://example.org/x")
    assert value["predictions"] == {"p1": "שלום"} and value["reader"]["url"] == "https://example.org/x"
    make_entry.main(["--dir", str(folder), "--set", "p-mod-open-v0", "--type", "open", "--root", str(tmp_path),
                     "--settings", "example-ocr 1.2 defaults: example-ocr run IMAGE"])
    assert (tmp_path / "entries/p-mod-open-v0/example-ocr-1.2.json").is_file()
