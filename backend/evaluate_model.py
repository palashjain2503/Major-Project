"""Evaluate the CNN-BiLSTM sleep-stage model against ground-truth labels.

There was previously no visible evaluation story for the model beyond
training-notebook loss curves - no confusion matrix, no per-class
metrics, no agreement statistic. This script closes that gap.

Expects a labeled dataset as a single .npz file with two arrays:
  - "epochs": shape (num_epochs, epoch_length) raw/normalized EEG epochs
  - "labels": shape (num_epochs,) ground-truth stage labels, either
    strings ("Wake","N1","N2","N3","REM") or integer class indices

Usage:
    python evaluate_model.py --data-path path/to/labeled_epochs.npz
    python evaluate_model.py --data-path data.npz --model-path models/custom.pth --output-dir eval_out

You can build such an .npz from the Sleep-EDF PSG + hypnogram annotation
files (the same source test_sleep_pattern.py reads from) by pairing each
30s epoch with its scored stage label.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    cohen_kappa_score,
    confusion_matrix,
)

from app.sleep_inference import DEFAULT_CLASS_NAMES, _load_bundle, _prepare_input_array


def _canonical_labels(labels: np.ndarray, class_names: list[str]) -> list[str]:
    if labels.dtype.kind in ("U", "S", "O"):
        return [str(v) for v in labels.tolist()]
    return [class_names[int(v)] for v in labels.tolist()]


def _build_sequences(epochs: np.ndarray, sequence_length: int) -> np.ndarray:
    """Turn a flat (num_epochs, epoch_length) array into overlapping sequences
    of shape (num_windows, sequence_length, 1, epoch_length), matching what
    the model was trained on (it classifies the *last* epoch of each window).
    """
    num_epochs = epochs.shape[0]
    num_windows = num_epochs - sequence_length + 1
    windows = np.stack(
        [epochs[i : i + sequence_length] for i in range(num_windows)], axis=0
    )
    return windows[:, :, None, :]


def evaluate(data_path: Path, model_path: str | None, output_dir: Path, batch_size: int = 64) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)

    dataset = np.load(data_path, allow_pickle=True)
    epochs = np.asarray(dataset["epochs"], dtype=np.float32)
    raw_labels = dataset["labels"]

    resolved_path = str(Path(model_path).resolve()) if model_path else None
    from app.sleep_inference import _default_model_path

    bundle = _load_bundle(resolved_path or str(_default_model_path()))
    class_names = bundle["class_names"]
    sequence_length = bundle["sequence_length"]

    true_labels_full = _canonical_labels(raw_labels, class_names)
    # The model needs `sequence_length - 1` epochs of left-context before it
    # can label the first epoch, so ground truth is offset the same way
    # predict_sleep_recording offsets its own output.
    true_labels = true_labels_full[sequence_length - 1 :]

    windows = _build_sequences(epochs, sequence_length)
    model = bundle["model"]

    predictions: list[str] = []
    for start in range(0, windows.shape[0], batch_size):
        batch = windows[start : start + batch_size]
        mean = batch.mean(axis=-1, keepdims=True)
        std = batch.std(axis=-1, keepdims=True) + 1e-8
        batch = (batch - mean) / std
        x = torch.tensor(batch, dtype=torch.float32)
        with torch.no_grad():
            logits = model(x)
            probs = torch.softmax(logits, dim=1)
            preds = torch.argmax(probs, dim=1)
        predictions.extend(class_names[idx] for idx in preds.cpu().numpy().astype(int).tolist())

    labels_order = [name for name in DEFAULT_CLASS_NAMES if name in class_names] or class_names

    accuracy = accuracy_score(true_labels, predictions)
    kappa = cohen_kappa_score(true_labels, predictions, labels=labels_order)
    report = classification_report(
        true_labels, predictions, labels=labels_order, output_dict=True, zero_division=0
    )
    cm = confusion_matrix(true_labels, predictions, labels=labels_order)

    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=labels_order)
    fig = disp.plot(cmap="Blues", values_format="d").figure_
    fig.suptitle("Sleep-stage confusion matrix")
    fig.tight_layout()
    fig.savefig(output_dir / "confusion_matrix.png", dpi=150)

    summary = {
        "num_evaluated_epochs": len(true_labels),
        "accuracy": accuracy,
        "cohen_kappa": kappa,
        "per_class": {
            name: {
                "precision": report[name]["precision"],
                "recall": report[name]["recall"],
                "f1_score": report[name]["f1-score"],
                "support": report[name]["support"],
            }
            for name in labels_order
            if name in report
        },
        "macro_f1": report["macro avg"]["f1-score"],
        "weighted_f1": report["weighted avg"]["f1-score"],
    }

    with open(output_dir / "evaluation_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    return summary


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate the sleep-stage model against ground-truth labels."
    )
    parser.add_argument("--data-path", type=str, required=True, help="Path to labeled .npz dataset.")
    parser.add_argument("--model-path", type=str, default="", help="Optional model checkpoint path.")
    parser.add_argument("--output-dir", type=str, default="eval_output", help="Where to write results.")
    parser.add_argument("--batch-size", type=int, default=64)
    args = parser.parse_args()

    summary = evaluate(
        Path(args.data_path),
        args.model_path or None,
        Path(args.output_dir),
        batch_size=args.batch_size,
    )

    print(f"Accuracy: {summary['accuracy']:.4f}")
    print(f"Cohen's kappa: {summary['cohen_kappa']:.4f}")
    print(f"Macro F1: {summary['macro_f1']:.4f} | Weighted F1: {summary['weighted_f1']:.4f}")
    for stage, metrics in summary["per_class"].items():
        print(
            f"  {stage:5s} precision={metrics['precision']:.3f} "
            f"recall={metrics['recall']:.3f} f1={metrics['f1_score']:.3f} "
            f"support={metrics['support']}"
        )
    print(f"\nFull results written to {args.output_dir}/")


if __name__ == "__main__":
    main()
