"""Tests of the path helpers in structure_resolver.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from structure_resolver import discover, make_path  # noqa: E402

STRUCTURE = "{root}/{subject}/{session}/anat"


def make_tree(root):
    for subject, session in [("sub-01", "ses-01"), ("sub-01", "ses-02"), ("sub-02", "ses-01")]:
        (root / subject / session / "anat").mkdir(parents=True)
    (root / "sub-03" / "ses-01").mkdir(parents=True)  # no anat folder


def test_discover_finds_subject_session_folders(tmp_path):
    make_tree(tmp_path)
    found = [(subj, sess) for subj, sess, _ in discover(STRUCTURE, str(tmp_path))]
    assert found == [("sub-01", "ses-01"), ("sub-01", "ses-02"), ("sub-02", "ses-01")]


def test_discover_filters_by_subject(tmp_path):
    make_tree(tmp_path)
    found = list(discover(STRUCTURE, str(tmp_path), subjects=["sub-02"]))
    assert [(subj, sess) for subj, sess, _ in found] == [("sub-02", "ses-01")]
    assert found[0][2] == f"{tmp_path}/sub-02/ses-01/anat"


def test_make_path(tmp_path):
    out = make_path(STRUCTURE, f"{tmp_path}/", "sub-01", "ses-01", mkdirs=True)
    assert out == f"{tmp_path}/sub-01/ses-01/anat"
    assert Path(out).is_dir()
    assert make_path("{root}/{subject}/{session}/anat", "/data", "sub-01", None) == "/data/sub-01/anat"
