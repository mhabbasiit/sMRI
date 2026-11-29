

https://github.com/user-attachments/assets/714218f0-5ed3-46a6-9db5-d1777e91f46f

https://stai.stanford.edu/smri-qc-sample/

# Structural MRI Processing Pipeline
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.17503175.svg)](https://doi.org/10.5281/zenodo.17503175)
[![CI](https://github.com/mhabbasiit/sMRI/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/mhabbasiit/sMRI/actions/workflows/ci.yml)

Developed at the [Stanford Translational AI Lab (STAI)](https://stai.stanford.edu)  
**Lead Developer:** Mohammad H. Abbasi  
**Supervisor:** Ehsan Adeli 

-----
A lightweight, end‑to‑end pipeline for **brain extraction**, **registration to MNI**, **post‑processing (N4 + masked Z‑score + cropping)**, **QC visualization**, and **CSV metadata** generation.

The structure of this README mirrors the DTI project style: **Prerequisites → Configuration → Processing Steps (numbered) → Quick Start → Outputs/QC → Authors/Version/Cite**.

---

## Requirements

- **Python 3.10** and the package versions pinned in `requirements.txt`: these are the versions the tests run against, taken from the `smri` conda environment (Python 3.10.21). Install with `pip install -r requirements.txt`.
- **Supplied by the user** (not included in this repository or its container):
  - **SynthStrip** via one of:
    - **Singularity** image: `freesurfer/synthstrip:latest` (recommended)
    - **Docker** image: `freesurfer/synthstrip:latest`
    - **FreeSurfer** installation with `mri_synthstrip` in `$FREESURFER_HOME/bin`
  - **dcm2niix** in `PATH`, only for `dicom_to_nifti.py`
  - (Optional) GPU with CUDA drivers, only for the `holoscan/` variant
- (Optional) **TemplateFlow** cache (auto‑downloads `MNI152NLin2009cAsym` template)
- (Optional) **conda** for environment management
> Example env setup
```bash
conda create -y -n smri python=3.10
conda activate smri
pip install -r requirements.txt
```

## Tests

Smoke tests check that every script compiles, that the entry points print `--help`, and the path helpers in `structure_resolver.py`. They need no imaging data and no external tools. `holoscan/` is not covered.

```bash
pip install -r requirements.txt pytest==8.3.3
python -m pytest tests
```

GitHub Actions runs these tests and builds the Docker image on every push and pull request.

## Container

The `Dockerfile` builds an image with the Python stages only: the scripts in this repository and the packages in `requirements.txt` (Python 3.10.21). It does **not** contain SynthStrip, FreeSurfer, dcm2niix or `holoscan/`. `skullstrip.py` therefore needs SynthStrip on the host, and `dicom_to_nifti.py` needs dcm2niix. Use the image for registration (`reg.py`), post-processing (`postprocess_mni_mask_zscore_crop.py`), QC (`structural_qc.py`) and `generate_csv_metadata.py`.

```bash
docker build -t smri-pipeline .

# Mount your config.py, and the input and output directories it refers to at the same path
docker run --rm \
  -v /path/to/config.py:/opt/smri/config.py:ro \
  -v /path/to/input:/path/to/input:ro \
  -v /path/to/output:/path/to/output \
  smri-pipeline python reg.py
```

---

## Configuration

Paths and behavior are controlled by **`config.py`** (shared by all scripts). The scripts are primarily **config‑driven**; minimal CLI flags are provided for convenience.

> **Privacy‑safe release**: publish `config.example.py` with placeholders; keep your real `config.py` untracked.

**Key items in `config.py`:**
- Paths: `INPUT_DIR`, `OUTPUT_DIR`, `STAGE_ROOTS`
- Unified structure pattern: `STRUCTURE = "{root}/{subject}/{session}/anat"`
- Patterns: `SKULLSTRIP_T1_FILE_PATTERN`, `SKULLSTRIP_T2_FILE_PATTERN`
- Processing: `MODALITIES`, `SUBJECTS`, `SESSIONS`, `FORCE_REPROCESSING`
- QC thresholds, logging, CPU threads
- Registration: `MNI_TEMPLATE_VERSION`, `MNI_TEMPLATE_RESOLUTION`
- Post‑process: `POSTPROCESS_APPLY_N4`, `POSTPROCESS_CROP_MARGIN`
- CSV metadata: output dir, columns, demographics encoders

---

## Processing Steps

### 1) Brain Extraction, `skullstrip.py`
Removes non‑brain tissue using **SynthStrip**. The script tries **Singularity → Docker → FreeSurfer binary** (in this order). Generates brain, mask, and QC images.

**Inputs**
- NIfTI files discovered via `STRUCTURE` and patterns:
  - `*acq-MPRAGE_T1w.nii.gz`
  - `*acq-CUBE_T2w.nii.gz`

**Outputs (per subject/session in `STAGE_ROOTS["skullstrip"]`)**
- `*_brain.nii.gz`, `*_brain_mask.nii.gz`
- `*_desc-qc.png` overlay montage
- Global CSV: `QC/qc_summary.csv` with brain volume (ml) and PASS/FAIL

**CLI**
```bash
python skullstrip.py                  # process all
python skullstrip.py --subject sub-ON12345
```

---

### 2) Registration to MNI (Rigid → Affine), `reg.py`
Registers **T1w** to **MNI152NLin2009cAsym (1mm)** using **SimpleITK** (Mattes MI; multi‑resolution). Applies the **same transforms** to **T2w** of the same session.

**Method**
- Rigid: Euler3D, shrink [4,2,1], linear
- Affine: 12‑DOF, shrink [2,1], linear
- Final resampling: **composite transform** (rigid+affine) for single interpolation
- Saves `*.mat` transforms

**Outputs (per subject/session in `STAGE_ROOTS["registration"]`)**
- `*_mni_rigid_warped.nii.gz` (QC/ref)
- `*_mni_warped.nii.gz` (final)
- `other/*_rigid.mat`, `other/*_affine.mat`

**CLI**
```bash
python reg.py
python reg.py --subject sub-ON12345
```

---

### 3) Post‑processing, `postprocess_mni_mask_zscore_crop.py`
Warp masks to MNI, run **N4 bias correction** (optional), compute **masked Z‑score**, **crop** around the brain, and save a **multi‑slice visualization**.

**Steps**
1. Warp native masks → MNI with **nearest‑neighbor** using composite transform (rigid+affine)
2. N4 bias correction (if `POSTPROCESS_APPLY_N4 = True`)
3. Masked Z‑score: μ/σ computed **within mask**; background kept at 0
4. Crop: tight bounding box (+ `POSTPROCESS_CROP_MARGIN`), affine updated (qform/sform set)
5. Save multi‑slice PNG montage

**Outputs (per subject/session; under the same registration `anat/`)**
- `T1w_mni_mask.nii.gz`
- `T1w_mni_warped_n4.nii.gz` (if N4 enabled)
- `T1w_mni_zscore_fixed.nii.gz`
- `T1w_mni_zscore_fixed_cropped.nii.gz`
- `multislice_visualization_<subj>.png`
- (T2 equivalents when available; falls back to T1 mask if T2 mask missing)

**CLI**
```bash
python postprocess_mni_mask_zscore_crop.py
python postprocess_mni_mask_zscore_crop.py --subject sub-ON12345
```

---

### 4) Quality Control & Reports, `skullstrip.py`, `structural_qc.py`
- `skullstrip.py` writes **per‑subject QC montages** and a global **QC CSV** with brain volume.
- `structural_qc.py` (optional helpers) can be used for extended validations (e.g., Dice vs reference).

**Outputs**
- `QC/qc_summary.csv` (columns: input_file, output_file, modality, qc_status, brain_volume_ml, qc_image_path, error_message)

---

### 5) CSV Metadata, `generate_csv_metadata.py`
Scans registration outputs and builds CSVs listing **MNI warped**, **Z‑score**, and **cropped** paths, with optional demographics (`participants.tsv`) and encodings (`sex`, `handedness`).

**Outputs**
- `metadata/T1_metadata.csv`
- `metadata/T2_metadata.csv`

**CLI**
```bash
python generate_csv_metadata.py
```

---

## Quick Start

```bash
# 0) (optional) create environment
conda create -y -n smri python=3.10
conda activate smri
pip install -r requirements.txt

# 1) configure
# open the existing config.py and set the paths for your environment

# 2) brain extraction
python skullstrip.py

# 3) registration
python reg.py

# 4) post-process
python postprocess_mni_mask_zscore_crop.py

# 5) metadata tables
python generate_csv_metadata.py
```

---

## Outputs (Where to Find Things)

- **Skullstrip** → `STAGE_ROOTS["skullstrip"]`  
  `*_brain.nii.gz`, `*_brain_mask.nii.gz`, `*_desc-qc.png`, global `QC/qc_summary.csv`

- **Registration** → `STAGE_ROOTS["registration"]`  
  `*_mni_rigid_warped.nii.gz`, `*_mni_warped.nii.gz`, `other/*_rigid.mat`, `other/*_affine.mat`

- **Post‑process** → same `anat/` under `registration`  
  `T1w_mni_mask.nii.gz`, `T1w_mni_zscore_fixed.nii.gz`, `T1w_mni_zscore_fixed_cropped.nii.gz`, `multislice_visualization_<subj>.png` (and T2 analogs)

- **CSV metadata** → `CSV_METADATA_DIR`  
  `T1_metadata.csv`, `T2_metadata.csv`

---

## Authors / Version

- **Author**: Mohammad H. Abbasi (mabbasi [at] stanford.edu)  
- **Lab**: Stanford University, STAI Lab (https://stai.stanford.edu)  
- **Created**: 2025 &nbsp;|&nbsp; **Version**: 1.0.0
---

## Acknowledgements

Thanks to the open‑source neuroimaging community (FreeSurfer, TemplateFlow, SimpleITK, nibabel) and dataset providers.

---
## Citation (short version)

> Abbasi, M.H., & Adeli, E. (2025). *sMRI Processing Pipeline.* Zenodo.  
> DOI: [10.5281/zenodo.17503175](https://doi.org/10.5281/zenodo.17503175)

---

## How to Cite This Work

If you use this pipeline in your research, please cite it as follows:

> Abbasi, M.H., & Adeli, E. (2025). *sMRI Processing Pipeline: A lightweight, end-to-end framework for BIDS-compatible structural MRI preprocessing and quality control.*  
> Stanford Translational AI Lab, Stanford University. *Zenodo.*  
> [https://doi.org/10.5281/zenodo.17503175](https://doi.org/10.5281/zenodo.17503175)

---

```bibtex
@software{abbasi2025smri,
  author       = {Mohammad Hassan Abbasi and Ehsan Adeli},
  title = {{sMRI} Processing Pipeline: A lightweight, end-to-end workflow for structural brain {MRI} preprocessing and quality control},
  year         = {2025},
  institution  = {Stanford Translational AI Lab, Stanford University},
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.17503175},
  url          = {https://doi.org/10.5281/zenodo.17503175}
}
```

---

## License

This project is licensed under the MIT License; see the [LICENSE](LICENSE) file for details.
