"""Smoke tests: no imaging data and no external neuroimaging tools needed.

holoscan/ is not covered (it needs the NVIDIA Holoscan SDK).
"""

import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PY_FILES = sorted(REPO.glob("*.py"))
ENTRY_POINTS = [
    "dicom_to_nifti.py",
    "skullstrip.py",
    "reg.py",
    "postprocess_mni_mask_zscore_crop.py",
    "structural_qc.py",
]


@pytest.mark.parametrize("path", PY_FILES, ids=lambda p: p.name)
def test_python_syntax(path):
    py_compile.compile(str(path), doraise=True)


@pytest.fixture
def repo_copy(tmp_path):
    """Copy of the scripts whose config.py reads and writes inside tmp_path."""
    for path in PY_FILES:
        shutil.copy(path, tmp_path)
    config = tmp_path / "config.py"
    text = config.read_text()
    text = re.sub(r'^INPUT_DIR = .*$', f'INPUT_DIR = "{tmp_path / "in"}"', text, flags=re.M)
    text = re.sub(r'^OUTPUT_DIR = .*$', f'OUTPUT_DIR = "{tmp_path / "out"}"', text, flags=re.M)
    config.write_text(text)
    return tmp_path


@pytest.mark.parametrize("script", ENTRY_POINTS)
def test_help(script, repo_copy):
    if script == "dicom_to_nifti.py" and shutil.which("dcm2niix") is None:
        pytest.skip("dicom_to_nifti.py checks for dcm2niix before parsing arguments")
    result = subprocess.run([sys.executable, script, "--help"], cwd=repo_copy,
                            capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "usage:" in result.stdout.lower()
