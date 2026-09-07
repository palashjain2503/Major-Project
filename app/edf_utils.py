from __future__ import annotations

import os
from tempfile import NamedTemporaryFile
from typing import Any

try:
    import mne
except Exception:  # pragma: no cover - optional dependency for EDF reading
    mne = None

try:
    import numpy as np
except Exception:  # pragma: no cover - optional dependency for EDF reading
    np = None


def pick_edf_channel(labels: list[str], requested_label: str | None) -> int | None:
    if not labels:
        return None
    if requested_label and requested_label in labels:
        return labels.index(requested_label)
    preferred = ["EEG Fpz-Cz", "EEG Pz-Oz", "EEG", "C3", "C4", "CZ", "PZ", "OZ"]
    lowered = [label.lower() for label in labels]
    for key in preferred:
        key_lower = key.lower()
        for idx, label in enumerate(lowered):
            if key_lower in label:
                return idx
    return 0


def read_edf_signal(
    file,
    requested_channel: str | None,
    max_minutes: float | None = None,
) -> tuple[np.ndarray, float, list[str], str, int, int, Any]:
    """Read a single channel from an uploaded EDF file.

    Returns (recording, sample_rate, all_labels, channel_label,
    total_samples, analysis_samples, recording_start_time).
    """
    temp_path = None
    raw = None
    try:
        with NamedTemporaryFile(suffix=".edf", delete=False) as temp_file:
            file.save(temp_file)
            temp_path = temp_file.name

        raw = mne.io.read_raw_edf(temp_path, preload=False, verbose="error")
        labels = list(raw.ch_names)
        channel_index = pick_edf_channel(labels, requested_channel)
        if channel_index is None:
            raise ValueError("no channels found in EDF file")

        channel_label = labels[channel_index]
        sample_rate = float(raw.info.get("sfreq", 0.0))
        target_sfreq = 100.0
        channel_raw = raw.copy().pick([channel_index])
        if sample_rate != 0 and sample_rate != target_sfreq:
            channel_raw.resample(target_sfreq, verbose="error")
        sample_rate = float(channel_raw.info.get("sfreq", sample_rate))
        recording_start_time = raw.info.get("meas_date")
        total_samples = int(channel_raw.n_times)
        max_samples = None
        if max_minutes and sample_rate > 0:
            max_samples = int(sample_rate * 60 * float(max_minutes))
            if max_samples < 1:
                max_samples = None

        analysis_samples = total_samples
        if max_samples is not None:
            analysis_samples = min(total_samples, max_samples)

        data = channel_raw.get_data(picks=[0], start=0, stop=analysis_samples)

        recording = np.asarray(data, dtype=np.float32).reshape(-1)
        if recording.size == 0:
            raise ValueError("selected channel contains no samples")

        return (
            recording,
            sample_rate,
            labels,
            channel_label,
            total_samples,
            analysis_samples,
            recording_start_time,
        )
    finally:
        if raw is not None:
            raw.close()
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
