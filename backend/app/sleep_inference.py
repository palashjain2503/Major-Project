from __future__ import annotations

import json
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterator

try:
    import numpy as np
except Exception:  # pragma: no cover - handled when the model path is used
    np = None

try:
    import torch
    import torch.nn as nn
except Exception:  # pragma: no cover - optional for apps that don't use sleep inference
    torch = None
    nn = None


DEFAULT_CLASS_NAMES = ["Wake", "N1", "N2", "N3", "REM"]
DEFAULT_SEQUENCE_LENGTH = 5
DEFAULT_EPOCH_LENGTH = 3000


class EpochCNNFeatureExtractor(nn.Module):
    def __init__(self, epoch_length: int = DEFAULT_EPOCH_LENGTH, dropout: float = 0.3):
        super().__init__()
        self.block1 = nn.Sequential(
            nn.Conv1d(1, 32, kernel_size=25, stride=1, padding=12),
            nn.BatchNorm1d(32),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(kernel_size=2),
            nn.Dropout(dropout),
        )
        self.block2 = nn.Sequential(
            nn.Conv1d(32, 64, kernel_size=15, stride=1, padding=7),
            nn.BatchNorm1d(64),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(kernel_size=2),
            nn.Dropout(dropout),
        )
        self.block3 = nn.Sequential(
            nn.Conv1d(64, 128, kernel_size=9, stride=1, padding=4),
            nn.BatchNorm1d(128),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(kernel_size=2),
            nn.Dropout(dropout),
        )
        self.block4 = nn.Sequential(
            nn.Conv1d(128, 256, kernel_size=5, stride=1, padding=2),
            nn.BatchNorm1d(256),
            nn.ReLU(inplace=True),
            nn.MaxPool1d(kernel_size=2),
            nn.Dropout(dropout),
        )

        with torch.no_grad():
            dummy = torch.zeros(1, 1, epoch_length)
            feat = self._forward_conv(dummy)
            self.feature_dim = feat.shape[1] * feat.shape[2]

    def _forward_conv(self, x: torch.Tensor) -> torch.Tensor:
        x = self.block1(x)
        x = self.block2(x)
        x = self.block3(x)
        x = self.block4(x)
        return x

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        x = self._forward_conv(x)
        x = torch.flatten(x, start_dim=1)
        return x


class HybridSleepStageModel(nn.Module):
    def __init__(
        self,
        num_classes: int = 5,
        epoch_length: int = DEFAULT_EPOCH_LENGTH,
        lstm_hidden_size: int = 128,
        lstm_layers: int = 1,
        dropout: float = 0.3,
    ):
        super().__init__()
        self.feature_extractor = EpochCNNFeatureExtractor(epoch_length=epoch_length, dropout=dropout)
        feature_dim = self.feature_extractor.feature_dim

        self.bilstm = nn.LSTM(
            input_size=feature_dim,
            hidden_size=lstm_hidden_size,
            num_layers=lstm_layers,
            dropout=dropout if lstm_layers > 1 else 0.0,
            batch_first=True,
            bidirectional=True,
        )
        self.classifier = nn.Sequential(
            nn.Linear(lstm_hidden_size * 2, 128),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(128, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        b, s, c, t = x.shape
        x = x.view(b * s, c, t)
        features = self.feature_extractor(x)
        seq_features = features.view(b, s, -1)
        lstm_out, _ = self.bilstm(seq_features)
        last_timestep = lstm_out[:, -1, :]
        logits = self.classifier(last_timestep)
        return logits


def _default_model_path() -> Path:
    return Path(__file__).resolve().parents[1] / "models" / "sleep_stage_hybrid_cnn_bilstm.pth"


def _default_meta_path() -> Path:
    return Path(__file__).resolve().parents[1] / "models" / "sleep_stage_hybrid_cnn_bilstm_meta.json"


def _load_meta(meta_path: Path) -> dict[str, Any]:
    if not meta_path.exists():
        return {}
    with meta_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _prepare_input_array(
    sequence: Any,
    expected_sequence_length: int,
    expected_epoch_length: int,
) -> np.ndarray:
    arr = np.asarray(sequence, dtype=np.float32)

    if arr.ndim == 2 and arr.shape == (expected_sequence_length, expected_epoch_length):
        arr = arr[:, None, :]
        arr = arr[None, ...]
    elif arr.ndim == 3 and arr.shape == (expected_sequence_length, 1, expected_epoch_length):
        arr = arr[None, ...]
    elif arr.ndim == 4:
        pass
    else:
        raise ValueError(
            "Invalid sequence shape. Expected (5,3000), (5,1,3000), or (batch,5,1,3000)."
        )

    if arr.shape[-3:] != (expected_sequence_length, 1, expected_epoch_length):
        raise ValueError(
            f"Invalid trailing shape {arr.shape[-3:]}. "
            f"Expected ({expected_sequence_length}, 1, {expected_epoch_length})."
        )

    mean = arr.mean(axis=-1, keepdims=True)
    std = arr.std(axis=-1, keepdims=True) + 1e-8
    arr = (arr - mean) / std
    return arr


@lru_cache(maxsize=4)
def _load_bundle(model_path_str: str) -> dict[str, Any]:
    model_path = Path(model_path_str)
    if not model_path.exists():
        raise FileNotFoundError(
            f"Model checkpoint not found at: {model_path}. "
            "Train and export the notebook checkpoint first."
        )

    if model_path.stat().st_size < 10_000:
        try:
            head = model_path.read_bytes()[:200]
            if head.startswith(b"version https://git-lfs.github.com/spec"):
                raise ValueError(
                    f"Model checkpoint at {model_path} is a Git LFS pointer file "
                    f"({model_path.stat().st_size} bytes), not the actual weights. "
                    "Run 'git lfs install && git lfs pull' in the repo to download "
                    "the real checkpoint, then restart the server."
                )
        except ValueError:
            raise
        except OSError:
            pass

    try:
        checkpoint = torch.load(model_path, map_location="cpu")
    except Exception as exc:
        raise ValueError(
            f"Failed to load model checkpoint at {model_path}: {exc}. "
            "If this is a 'invalid load key' or similar unpickling error, the "
            "file is likely corrupted or truncated (a common cause: it's a Git "
            "LFS pointer file rather than the real weights - run "
            "'git lfs install && git lfs pull' and retry)."
        ) from exc

    config = checkpoint.get("config", {}) if isinstance(checkpoint, dict) else {}
    num_classes = int(config.get("num_classes", 5))
    epoch_length = int(config.get("epoch_length", DEFAULT_EPOCH_LENGTH))
    sequence_length = int(config.get("sequence_length", DEFAULT_SEQUENCE_LENGTH))

    model = HybridSleepStageModel(
        num_classes=num_classes,
        epoch_length=epoch_length,
    )

    if isinstance(checkpoint, dict) and "model_state_dict" in checkpoint:
        state_dict = checkpoint["model_state_dict"]
    elif isinstance(checkpoint, dict):
        state_dict = checkpoint
    else:
        raise ValueError("Unexpected checkpoint format.")

    model.load_state_dict(state_dict, strict=True)
    model.eval()

    meta = _load_meta(_default_meta_path())
    class_names = (
        checkpoint.get("class_names")
        if isinstance(checkpoint, dict) and "class_names" in checkpoint
        else meta.get("class_names", DEFAULT_CLASS_NAMES)
    )

    return {
        "model": model,
        "class_names": class_names,
        "num_classes": num_classes,
        "sequence_length": sequence_length,
        "epoch_length": epoch_length,
    }


def suppress_short_false_wake_runs(sequence: Any, max_wake_run_length: int = 2) -> list[str]:
    if sequence is None:
        return []

    labels = [str(label) for label in sequence]
    if not labels:
        return []

    cleaned = labels[:]
    index = 0
    while index < len(cleaned):
        if cleaned[index] != "Wake":
            index += 1
            continue

        run_start = index
        while index < len(cleaned) and cleaned[index] == "Wake":
            index += 1
        run_end = index
        run_length = run_end - run_start

        if run_length > max_wake_run_length:
            continue

        candidates = []
        for neighbor_index in range(max(0, run_start - 2), min(len(cleaned), run_end + 2)):
            if neighbor_index == run_start or neighbor_index == run_end - 1:
                continue
            label = cleaned[neighbor_index]
            if label != "Wake":
                candidates.append(label)

        if not candidates:
            continue

        replacement = Counter(candidates).most_common(1)[0][0]
        for replacement_index in range(run_start, run_end):
            cleaned[replacement_index] = replacement

    return cleaned


def predict_sleep_sequence(
    sequence: Any,
    model_path: str | None = None,
    min_confidence: float = 0.5,
) -> dict[str, Any]:
    resolved_path = str(Path(model_path).resolve()) if model_path else str(_default_model_path())
    bundle = _load_bundle(resolved_path)

    arr = _prepare_input_array(
        sequence,
        expected_sequence_length=bundle["sequence_length"],
        expected_epoch_length=bundle["epoch_length"],
    )

    x = torch.tensor(arr, dtype=torch.float32)
    model = bundle["model"]

    with torch.no_grad():
        logits = model(x)
        probs = torch.softmax(logits, dim=1)
        pred_indices = torch.argmax(probs, dim=1)
        confidences = torch.max(probs, dim=1).values

    class_names = bundle["class_names"]
    pred_idx_list = pred_indices.cpu().numpy().astype(int).tolist()
    pred_class_list = [class_names[idx] for idx in pred_idx_list]
    cleaned_pred_class_list = suppress_short_false_wake_runs(pred_class_list)
    confidence_list = confidences.cpu().numpy().astype(float).tolist()
    low_confidence_indices = [
        idx for idx, conf in enumerate(confidence_list) if conf < min_confidence
    ]

    return {
        "input_shape": list(arr.shape),
        "predicted_indices": pred_idx_list,
        "predicted_classes": cleaned_pred_class_list,
        "raw_predicted_classes": pred_class_list,
        "logits": logits.cpu().numpy().tolist(),
        "probabilities": probs.cpu().numpy().tolist(),
        "confidence": confidence_list,
        "min_confidence_threshold": min_confidence,
        "low_confidence_indices": low_confidence_indices,
        "class_names": class_names,
        "model_path": resolved_path,
    }


def _iter_sequence_batches(
    epochs: np.ndarray,
    sequence_length: int,
    batch_size: int,
) -> Iterator[np.ndarray]:
    total = epochs.shape[0] - sequence_length + 1
    for start in range(0, total, batch_size):
        end = min(start + batch_size, total)
        batch = np.stack(
            [epochs[idx : idx + sequence_length] for idx in range(start, end)],
            axis=0,
        )
        yield batch[:, :, None, :]


def predict_sleep_recording(
    recording: Any,
    model_path: str | None = None,
    sampling_frequency: int | None = None,
    epoch_seconds: int | None = None,
    include_predictions: bool = False,
    batch_size: int = 64,
    min_confidence: float = 0.5,
) -> dict[str, Any]:
    resolved_path = str(Path(model_path).resolve()) if model_path else str(_default_model_path())
    bundle = _load_bundle(resolved_path)

    if batch_size < 1:
        raise ValueError("batch_size must be >= 1")

    if (sampling_frequency is None) ^ (epoch_seconds is None):
        raise ValueError("sampling_frequency and epoch_seconds must be provided together")

    if sampling_frequency is not None and epoch_seconds is not None:
        expected_epoch_length = int(sampling_frequency) * int(epoch_seconds)
        if expected_epoch_length != bundle["epoch_length"]:
            raise ValueError(
                "Provided sampling_frequency * epoch_seconds does not match the model epoch length. "
                f"Expected {bundle['epoch_length']} samples per epoch."
            )

    arr = np.asarray(recording, dtype=np.float32)
    if arr.ndim == 2 and arr.shape[0] == 1:
        arr = arr.reshape(-1)

    epoch_length = bundle["epoch_length"]
    sequence_length = bundle["sequence_length"]
    discarded_samples = 0

    if arr.ndim == 1:
        total_samples = arr.shape[0]
        num_epochs = total_samples // epoch_length
        if num_epochs < sequence_length:
            raise ValueError(
                f"Recording too short: need at least {sequence_length} epochs of length {epoch_length}."
            )
        usable_samples = num_epochs * epoch_length
        if usable_samples != total_samples:
            discarded_samples = total_samples - usable_samples
            arr = arr[:usable_samples]
        epochs = arr.reshape(num_epochs, epoch_length)
    elif arr.ndim == 2:
        if arr.shape[1] != epoch_length:
            raise ValueError(
                f"Invalid epochs shape {arr.shape}. Expected (num_epochs, {epoch_length})."
            )
        epochs = arr
        num_epochs = epochs.shape[0]
        if num_epochs < sequence_length:
            raise ValueError(
                f"Recording too short: need at least {sequence_length} epochs of length {epoch_length}."
            )
    else:
        raise ValueError("recording must be a 1D samples array or 2D epochs array")

    mean = epochs.mean(axis=1, keepdims=True)
    std = epochs.std(axis=1, keepdims=True) + 1e-8
    epochs = (epochs - mean) / std

    model = bundle["model"]
    pred_indices: list[int] = []
    confidences: list[float] = []

    for batch in _iter_sequence_batches(epochs, sequence_length, batch_size):
        x = torch.tensor(batch, dtype=torch.float32)
        with torch.no_grad():
            logits = model(x)
            probs = torch.softmax(logits, dim=1)
            preds = torch.argmax(probs, dim=1)
            batch_confidence = torch.max(probs, dim=1).values
        pred_indices.extend(preds.cpu().numpy().astype(int).tolist())
        confidences.extend(batch_confidence.cpu().numpy().astype(float).tolist())

    class_names = bundle["class_names"]
    raw_predicted_classes = [class_names[idx] for idx in pred_indices]
    cleaned_predicted_classes = suppress_short_false_wake_runs(raw_predicted_classes)
    total_predicted = len(pred_indices)
    low_confidence_indices = [
        idx for idx, conf in enumerate(confidences) if conf < min_confidence
    ]
    low_confidence_epoch_count = len(low_confidence_indices)
    mean_confidence = float(np.mean(confidences)) if confidences else None
    counts = {name: 0 for name in class_names}
    for label in cleaned_predicted_classes:
        if label in counts:
            counts[label] += 1

    percentages = {
        name: (count / total_predicted) * 100.0 if total_predicted else 0.0
        for name, count in counts.items()
    }

    response = {
        "model_path": resolved_path,
        "epoch_length": epoch_length,
        "sequence_length": sequence_length,
        "epochs_total": int(epochs.shape[0]),
        "epochs_predicted": total_predicted,
        "skipped_initial_epochs": sequence_length - 1,
        "stage_counts": counts,
        "stage_percentages": percentages,
        "class_names": class_names,
        "raw_predicted_classes": raw_predicted_classes,
        "predicted_classes": cleaned_predicted_classes,
        "mean_confidence": mean_confidence,
        "min_confidence_threshold": min_confidence,
        "low_confidence_epoch_count": low_confidence_epoch_count,
    }

    if sampling_frequency is not None and epoch_seconds is not None:
        durations_seconds = {
            name: int(count * int(epoch_seconds)) for name, count in counts.items()
        }
        response.update(
            {
                "sampling_frequency": int(sampling_frequency),
                "epoch_seconds": int(epoch_seconds),
                "stage_durations_seconds": durations_seconds,
            }
        )

    if discarded_samples:
        response["discarded_tail_samples"] = int(discarded_samples)

    if include_predictions:
        response["predicted_indices"] = pred_indices
        response["predicted_classes"] = cleaned_predicted_classes
        response["confidence"] = confidences
        response["low_confidence_indices"] = low_confidence_indices

    return response
