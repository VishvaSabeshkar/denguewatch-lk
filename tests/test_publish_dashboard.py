"""Unit tests for the publish step: fingerprints and the quality gate."""
import json

import pytest

import publish_dashboard as pub

DATA_FILES = ["latest.json", "history.json", "yearly.json", "meta.json"]


def write_exports(folder, districts=25, broken=None, missing=None):
    """Create a fake export folder with valid files (optionally break or drop one)."""
    content = {
        "latest.json": [{"district": f"D{i}"} for i in range(districts)],
        "history.json": [],
        "yearly.json": [],
        "meta.json": {"latest_week_start": "2026-09-21"},
    }
    for name in DATA_FILES:
        if name == missing:
            continue
        text = "{not valid json" if name == broken else json.dumps(content[name])
        (folder / name).write_text(text, encoding="utf-8")


# --- git_blob_sha: must match git's own fingerprints --------------------------

def test_blob_sha_of_empty_file_matches_git():
    # `git hash-object` of an empty file is always this value
    assert pub.git_blob_sha(b"") == "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"


def test_blob_sha_of_hello_matches_git():
    # `echo hello | git hash-object --stdin`
    assert pub.git_blob_sha(b"hello\n") == "ce013625030ba8dba906f756967f9e9ca394464a"


def test_blob_sha_changes_when_content_changes():
    assert pub.git_blob_sha(b'{"a":1}') != pub.git_blob_sha(b'{"a":2}')


# --- check_exports: the quality gate before anything goes online -------------

def test_valid_exports_pass(tmp_path, monkeypatch):
    write_exports(tmp_path)
    monkeypatch.setattr(pub, "EXPORT_DIR", tmp_path)
    contents = pub.check_exports()
    assert sorted(contents) == sorted(DATA_FILES)


def test_missing_file_is_blocked(tmp_path, monkeypatch):
    write_exports(tmp_path, missing="history.json")
    monkeypatch.setattr(pub, "EXPORT_DIR", tmp_path)
    with pytest.raises(FileNotFoundError):
        pub.check_exports()


def test_broken_json_is_blocked(tmp_path, monkeypatch):
    write_exports(tmp_path, broken="yearly.json")
    monkeypatch.setattr(pub, "EXPORT_DIR", tmp_path)
    with pytest.raises(json.JSONDecodeError):
        pub.check_exports()


@pytest.mark.parametrize("districts", [0, 24, 26])
def test_wrong_number_of_districts_is_blocked(tmp_path, monkeypatch, districts):
    write_exports(tmp_path, districts=districts)
    monkeypatch.setattr(pub, "EXPORT_DIR", tmp_path)
    with pytest.raises(ValueError, match="expected 25"):
        pub.check_exports()