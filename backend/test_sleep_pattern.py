import argparse
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
import mne

from app.sleep_inference import predict_sleep_recording


def read_edf_rec(path: Path, **kwargs):
    """Read .rec files by copying to a temporary .edf for MNE."""
    with tempfile.NamedTemporaryFile(suffix=".edf", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    shutil.copy2(path, tmp_path)
    try:
        raw = mne.io.read_raw_edf(str(tmp_path), **kwargs)
    finally:
        tmp_path.unlink(missing_ok=True)
    return raw


def load_recording_samples(rec_path: Path, target_sfreq: int) -> np.ndarray:
    raw = read_edf_rec(rec_path, preload=True, verbose=False)
    eeg_channels = [ch for ch in raw.ch_names if "EEG" in ch.upper()]
    if not eeg_channels:
        eeg_channels = [raw.ch_names[0]]

    raw_eeg = raw.copy().pick_channels(eeg_channels[:1])
    if int(raw_eeg.info["sfreq"]) != target_sfreq:
        raw_eeg.resample(target_sfreq, verbose=False)

    signal = raw_eeg.get_data()[0].astype(np.float32)
    return signal


def resolve_default_recording(data_dir: Path) -> Path:
    rec_files = sorted(data_dir.glob("*.rec"))
    if not rec_files:
        raise FileNotFoundError(f"No .rec files found in {data_dir}")
    return rec_files[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Test sleep pattern inference on a Sleep-EDF recording.")
    parser.add_argument(
        "--rec-path",
        type=str,
        default="",
        help="Path to a .rec file (default: first .rec in sleep-edf-database-1.0.0)",
    )
    parser.add_argument(
        "--model-path",
        type=str,
        default="",
        help="Optional path to a model checkpoint (.pth).",
    )
    parser.add_argument("--sfreq", type=int, default=100, help="Sampling frequency (Hz).")
    parser.add_argument("--epoch-seconds", type=int, default=30, help="Epoch length in seconds.")
    parser.add_argument(
        "--include-predictions",
        action="store_true",
        help="Include per-window predictions in output.",
    )
    parser.add_argument("--batch-size", type=int, default=64, help="Inference batch size.")

    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    data_dir = repo_root / "sleep-edf-database-1.0.0"
    rec_path = Path(args.rec_path) if args.rec_path else resolve_default_recording(data_dir)

    if not rec_path.exists():
        raise FileNotFoundError(f"Recording not found at {rec_path}")

    print(f"Using recording: {rec_path}")
    samples = load_recording_samples(rec_path, target_sfreq=args.sfreq)

    model_path = args.model_path or None
    result = predict_sleep_recording(
        samples,
        model_path=model_path,
        sampling_frequency=args.sfreq,
        epoch_seconds=args.epoch_seconds,
        include_predictions=args.include_predictions,
        batch_size=args.batch_size,
    )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
