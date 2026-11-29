# Python stages of the sMRI pipeline (registration, post-processing, QC, metadata).
# SynthStrip/FreeSurfer, dcm2niix and holoscan/ are not included; see the
# "Container" section of the README.
FROM python:3.10.21-slim-bookworm

WORKDIR /opt/smri

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./

CMD ["python", "reg.py", "--help"]
