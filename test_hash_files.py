import json

from hash_files import (
    build_snapshot,
    compare_snapshots,
    load_baseline,
    save_baseline,
)


def test_snapshot_includes_files_in_subfolders(tmp_path):
    (tmp_path / "root.txt").write_text("root", encoding="utf-8")
    nested = tmp_path / "subfolder"
    nested.mkdir()
    (nested / "inside.txt").write_text("inside", encoding="utf-8")

    snapshot = build_snapshot(tmp_path)

    assert set(snapshot) == {"root.txt", "subfolder/inside.txt"}


def test_snapshot_is_repeatable_when_files_are_unchanged(tmp_path):
    (tmp_path / "same.txt").write_text("same", encoding="utf-8")

    assert build_snapshot(tmp_path) == build_snapshot(tmp_path)


def test_saved_baseline_can_be_loaded(tmp_path):
    expected = {"a.txt": "abc123"}
    baseline_file = tmp_path / "baseline.json"

    save_baseline(expected, baseline_file)

    assert load_baseline(baseline_file) == expected
    assert json.loads(baseline_file.read_text(encoding="utf-8")) == expected


def test_unchanged_snapshot_has_no_changes():
    snapshot = {"a.txt": "hash-a", "folder/b.txt": "hash-b"}

    assert compare_snapshots(snapshot, snapshot) == {
        "added": [], "modified": [], "deleted": []
    }


def test_added_file_is_reported():
    changes = compare_snapshots({"old.txt": "old"}, {"old.txt": "old", "new.txt": "new"})

    assert changes["added"] == ["new.txt"]
    assert changes["modified"] == []
    assert changes["deleted"] == []


def test_modified_file_is_reported():
    changes = compare_snapshots({"note.txt": "before"}, {"note.txt": "after"})

    assert changes["added"] == []
    assert changes["modified"] == ["note.txt"]
    assert changes["deleted"] == []


def test_deleted_file_is_reported():
    changes = compare_snapshots({"gone.txt": "hash"}, {})

    assert changes["added"] == []
    assert changes["modified"] == []
    assert changes["deleted"] == ["gone.txt"]
