import io
import json
import math
import os
from datetime import datetime
from tempfile import NamedTemporaryFile, TemporaryDirectory

import matplotlib
import matplotlib.pyplot as plt
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mne
import numpy as np
from fpdf import FPDF
from bson import ObjectId
from flask import Blueprint, jsonify, request, send_file

from .sleep_inference import (
    DEFAULT_EPOCH_LENGTH,
    predict_sleep_recording,
    predict_sleep_sequence,
)
from .sleep_timing import (
    analyze_multiple_nights,
    analyze_sleep_sequence,
    build_interpretation,
    circular_mean_time,
    circular_std_minutes,
    minutes_to_time,
    plot_hypnogram,
    plot_multi_night_midpoint,
    plot_multi_night_timing,
    plot_sleep_architecture,
    plot_sleep_metrics_dashboard,
    plot_sleep_stage_distribution,
    time_to_minutes,
)


def register_routes(app) -> None:
    api = Blueprint("api", __name__)

    def require_db():
        if app.db is None:
            return jsonify(error="MongoDB is not configured"), 503
        return None

    def serialize_doc(doc):
        if not doc:
            return doc
        doc["id"] = str(doc.pop("_id"))
        return doc

    def parse_iso_date(value: str):
        try:
            return datetime.fromisoformat(value).date()
        except (TypeError, ValueError):
            return None

    def parse_limit(value, default=50, max_value=200):
        try:
            limit = int(value)
        except (TypeError, ValueError):
            return default
        return max(1, min(limit, max_value))

    def pearson(points):
        if len(points) < 2:
            return None
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        mean_x = sum(xs) / len(xs)
        mean_y = sum(ys) / len(ys)
        num = sum((x - mean_x) * (y - mean_y) for x, y in points)
        den_x = math.sqrt(sum((x - mean_x) ** 2 for x in xs))
        den_y = math.sqrt(sum((y - mean_y) ** 2 for y in ys))
        if den_x == 0 or den_y == 0:
            return None
        return num / (den_x * den_y)

    def pick_edf_channel(labels, requested_label):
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

    def read_edf_signal(file, requested_channel, max_minutes=None):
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

    def compute_sleep_score(stage_percentages):
        targets = {
            "Wake": (0.0, 10.0),
            "N1": (5.0, 10.0),
            "N2": (45.0, 55.0),
            "N3": (13.0, 23.0),
            "REM": (20.0, 25.0),
        }
        weights = {
            "Wake": 1.6,
            "N1": 0.7,
            "N2": 1.0,
            "N3": 1.4,
            "REM": 1.2,
        }
        deviations = {}
        total_penalty = 0.0

        for stage, (low, high) in targets.items():
            value = float(stage_percentages.get(stage, 0.0))
            if value < low:
                diff = low - value
                status = "below"
            elif value > high:
                diff = value - high
                status = "above"
            else:
                diff = 0.0
                status = "within"
            deviations[stage] = {
                "value": value,
                "low": low,
                "high": high,
                "diff": diff,
                "status": status,
            }
            total_penalty += diff * weights.get(stage, 1.0)

        score = max(0.0, min(100.0, 100.0 - total_penalty))
        if score >= 85:
            category = "Excellent"
        elif score >= 70:
            category = "Good"
        elif score >= 55:
            category = "Fair"
        else:
            category = "Needs improvement"

        return int(round(score)), category, deviations

    def plot_sleep_score(score, output_path):
        fig, ax = plt.subplots(figsize=(6, 1.8))
        ax.barh(["Sleep score"], [score], color="#ff7a3d")
        ax.set_xlim(0, 100)
        ax.set_xlabel("Score")
        ax.set_title("Sleep score (0-100)")
        ax.text(score + 2, 0, f"{score}", va="center", fontsize=10)
        ax.grid(axis="x", linestyle="--", alpha=0.4)
        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
        plt.close(fig)

    def plot_stage_distribution(stage_percentages, targets, output_path):
        stages = ["Wake", "N1", "N2", "N3", "REM"]
        values = [float(stage_percentages.get(stage, 0.0)) for stage in stages]
        colors = ["#ff7a3d", "#ffb168", "#122c38", "#2d6a4f", "#5aa9e6"]

        fig, ax = plt.subplots(figsize=(6, 2.8))
        ax.bar(stages, values, color=colors)
        ax.set_ylim(0, 100)
        ax.set_ylabel("Percentage")
        ax.set_title("Stage distribution vs targets")
        ax.grid(axis="y", linestyle="--", alpha=0.3)

        for idx, stage in enumerate(stages):
            low, high = targets[stage]
            ax.plot([idx - 0.2, idx + 0.2], [low, low], color="#2f2f2f", lw=1)
            ax.plot([idx - 0.2, idx + 0.2], [high, high], color="#2f2f2f", lw=1)

        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
        plt.close(fig)

    def plot_stage_deviation(stage_percentages, targets, output_path):
        stages = ["Wake", "N1", "N2", "N3", "REM"]
        diffs = []
        colors = []
        for stage in stages:
            value = float(stage_percentages.get(stage, 0.0))
            low, high = targets[stage]
            if value < low:
                diffs.append(value - low)
                colors.append("#5aa9e6")
            elif value > high:
                diffs.append(value - high)
                colors.append("#ff7a3d")
            else:
                diffs.append(0.0)
                colors.append("#2d6a4f")

        fig, ax = plt.subplots(figsize=(6, 2.6))
        ax.bar(stages, diffs, color=colors)
        ax.axhline(0, color="#2f2f2f", lw=1)
        ax.set_ylabel("Deviation (%)")
        ax.set_title("Deviation from target ranges")
        ax.grid(axis="y", linestyle="--", alpha=0.3)
        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
        plt.close(fig)

    def plot_sleep_wake_share(stage_percentages, output_path):
        wake = float(stage_percentages.get("Wake", 0.0))
        sleep = max(0.0, 100.0 - wake)
        fig, ax = plt.subplots(figsize=(4.5, 3.2))
        ax.pie(
            [sleep, wake],
            labels=["Sleep", "Wake"],
            autopct="%1.1f%%",
            startangle=90,
            colors=["#2d6a4f", "#ff7a3d"],
        )
        ax.set_title("Sleep vs Wake share")
        fig.tight_layout()
        fig.savefig(output_path, dpi=150)
        plt.close(fig)

    def build_sleep_report_pdf(report):
        pdf = FPDF(orientation="P", unit="mm", format="A4")
        pdf.set_margins(15, 15, 15)
        pdf.set_auto_page_break(auto=True, margin=15)
        pdf.add_page()
        content_width = pdf.w - pdf.l_margin - pdf.r_margin

        pdf.set_font("Helvetica", "B", 16)
        pdf.cell(0, 10, "Sleep Report", ln=True)

        pdf.set_font("Helvetica", "", 11)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(content_width, 6, f"Generated: {report['generated_at']} UTC")
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(content_width, 6, f"File: {report['file_name']}")
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(content_width, 6, f"Channel: {report['channel']}")
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(content_width, 6, f"Sampling rate: {report['sampling_rate']:.2f} Hz")
        if report.get("epoch_seconds") is not None:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(content_width, 6, f"Epoch length: {report['epoch_seconds']} seconds")
        if report.get("analysis_minutes") is not None and report.get("total_minutes") is not None:
            analysis_minutes = report["analysis_minutes"]
            total_minutes = report["total_minutes"]
            if total_minutes > 0 and analysis_minutes < total_minutes - 0.1:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(
                    content_width,
                    6,
                    (
                        f"Analysis window: first {analysis_minutes:.1f} minutes "
                        f"of {total_minutes:.1f} total"
                    ),
                )
            else:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(content_width, 6, "Analysis window: full recording")

        pdf.ln(2)
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "Sleep Health", ln=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            content_width,
            6,
            f"Sleep score: {report['sleep_score']}/100 ({report['sleep_category']}). "
            "Higher scores indicate stage balance closer to typical healthy ranges.",
        )

        pdf.ln(1)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 7, "Stage Distribution", ln=True)
        pdf.set_font("Helvetica", "B", 10)
        col_stage = 22
        col_pct = 26
        col_target = 34
        col_delta = content_width - (col_stage + col_pct + col_target)
        pdf.set_x(pdf.l_margin)
        pdf.cell(col_stage, 6, "Stage", border=1)
        pdf.cell(col_pct, 6, "% of night", border=1)
        pdf.cell(col_target, 6, "Target", border=1)
        pdf.cell(col_delta, 6, "Delta", border=1, ln=True)

        pdf.set_font("Helvetica", "", 10)
        for stage in report["stage_order"]:
            percent = float(report["stage_percentages"].get(stage, 0.0))
            low, high = report["targets"][stage]
            dev = report["deviations"][stage]
            if dev["status"] == "within":
                delta = 0.0
            elif dev["status"] == "above":
                delta = dev["diff"]
            else:
                delta = -dev["diff"]
            pdf.set_x(pdf.l_margin)
            pdf.cell(col_stage, 6, stage, border=1)
            pdf.cell(col_pct, 6, f"{percent:.1f}%", border=1)
            pdf.cell(col_target, 6, f"{low:.0f}-{high:.0f}%", border=1)
            pdf.cell(col_delta, 6, f"{delta:+.1f}%", border=1, ln=True)

        pdf.ln(1)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 7, "Key Terms", ln=True)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            content_width,
            5,
            "REM: Dream-rich sleep linked to memory and emotion processing.\n"
            "N3: Deep slow-wave sleep important for physical recovery.\n"
            "N2: Light-to-mid sleep that makes up the largest share of the night.\n"
            "N1: Lightest sleep, typically short.\n"
            "Wake: Time awake after sleep onset (lower is usually better).",
        )

        pdf.ln(1)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(0, 7, "Notes", ln=True)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(
            content_width,
            5,
            "Targets are general adult ranges and can vary by individual, age, and context. "
            "This report summarizes model predictions and is not a medical diagnosis.",
        )
        with TemporaryDirectory() as temp_dir:
            score_plot_path = os.path.join(temp_dir, "sleep_score.png")
            stage_plot_path = os.path.join(temp_dir, "stage_distribution.png")
            deviation_plot_path = os.path.join(temp_dir, "stage_deviation.png")
            sleep_wake_plot_path = os.path.join(temp_dir, "sleep_wake_share.png")
            plot_sleep_score(report["sleep_score"], score_plot_path)
            plot_stage_distribution(
                report["stage_percentages"],
                report["targets"],
                stage_plot_path,
            )
            plot_stage_deviation(
                report["stage_percentages"],
                report["targets"],
                deviation_plot_path,
            )
            plot_sleep_wake_share(report["stage_percentages"], sleep_wake_plot_path)

            pdf.add_page()
            content_width = pdf.w - pdf.l_margin - pdf.r_margin
            pdf.set_font("Helvetica", "B", 13)
            pdf.cell(0, 8, "Visual Summary", ln=True)
            pdf.ln(2)
            pdf.image(score_plot_path, w=content_width)
            pdf.ln(4)
            pdf.image(sleep_wake_plot_path, w=content_width)

            pdf.add_page()
            content_width = pdf.w - pdf.l_margin - pdf.r_margin
            pdf.set_font("Helvetica", "B", 13)
            pdf.cell(0, 8, "Stage Charts", ln=True)
            pdf.ln(2)
            pdf.image(stage_plot_path, w=content_width)
            pdf.ln(4)
            pdf.image(deviation_plot_path, w=content_width)

            output = pdf.output(dest="S")
            if isinstance(output, str):
                output_bytes = output.encode("latin-1")
            else:
                output_bytes = bytes(output)

        return io.BytesIO(output_bytes)

    @api.get("/api/health")
    def health():
        return jsonify(status="ok")

    @api.post("/api/sleep/predict")
    def predict_sleep_stage():
        payload = request.get_json(silent=True) or {}
        sequence = payload.get("sequence")
        if sequence is None:
            return jsonify(error="sequence is required in request body"), 400

        model_path = payload.get("model_path") or app.config.get("SLEEP_MODEL_PATH") or None

        try:
            prediction = predict_sleep_sequence(sequence, model_path=model_path)
        except FileNotFoundError as exc:
            return jsonify(error=str(exc)), 503
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        except Exception as exc:
            return jsonify(error=f"inference failed: {exc}"), 500

        return jsonify(prediction)

    @api.post("/api/sleep/pattern")
    def predict_sleep_pattern():
        payload = request.get_json(silent=True) or {}
        recording = payload.get("recording")
        if recording is None:
            return jsonify(error="recording is required in request body"), 400

        model_path = payload.get("model_path") or app.config.get("SLEEP_MODEL_PATH") or None
        sampling_frequency = payload.get("sampling_frequency")
        epoch_seconds = payload.get("epoch_seconds")
        include_predictions = bool(payload.get("include_predictions", False))
        batch_size = int(payload.get("batch_size", 64))

        try:
            pattern = predict_sleep_recording(
                recording,
                model_path=model_path,
                sampling_frequency=sampling_frequency,
                epoch_seconds=epoch_seconds,
                include_predictions=include_predictions,
                batch_size=batch_size,
            )
        except FileNotFoundError as exc:
            return jsonify(error=str(exc)), 503
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        except Exception as exc:
            return jsonify(error=f"inference failed: {exc}"), 500

        return jsonify(pattern)

    @api.post("/api/sleep/analyze")
    def analyze_sleep_sequence_route():
        payload = request.get_json(silent=True) or {}
        if payload.get("nights"):
            try:
                analysis = analyze_multiple_nights(
                    payload.get("nights") or [],
                    epoch_duration_seconds=int(payload.get("epoch_duration_seconds", 30)),
                    sustained_sleep_minutes=int(payload.get("sustained_sleep_minutes", 10)),
                    sustained_wake_minutes=int(payload.get("sustained_wake_minutes", 10)),
                    minimum_sleep_fraction=float(payload.get("minimum_sleep_fraction", 0.8)),
                    minimum_wake_fraction=float(payload.get("minimum_wake_fraction", 0.8)),
                    chronotype_thresholds=payload.get("chronotype_thresholds"),
                    population_mean_minutes=payload.get("population_mean_minutes"),
                    population_std_minutes=payload.get("population_std_minutes"),
                )
            except ValueError as exc:
                return jsonify(error=str(exc)), 400
            return jsonify(analysis)

        stage_sequence = payload.get("stage_sequence") or payload.get("predicted_classes") or payload.get("labels")
        if stage_sequence is None:
            return jsonify(error="stage_sequence is required in request body"), 400

        try:
            analysis = analyze_sleep_sequence(
                stage_sequence,
                epoch_duration_seconds=int(payload.get("epoch_duration_seconds", 30)),
                sustained_sleep_minutes=int(payload.get("sustained_sleep_minutes", 10)),
                sustained_wake_minutes=int(payload.get("sustained_wake_minutes", 10)),
                minimum_sleep_fraction=float(payload.get("minimum_sleep_fraction", 0.8)),
                minimum_wake_fraction=float(payload.get("minimum_wake_fraction", 0.8)),
                recording_start_time=payload.get("recording_start_time") or payload.get("sleep_start_time"),
                start_offset_epochs=int(payload.get("start_offset_epochs", 0)),
                class_names=payload.get("class_names"),
                population_mean_minutes=payload.get("population_mean_minutes"),
                population_std_minutes=payload.get("population_std_minutes"),
                chronotype_thresholds=payload.get("chronotype_thresholds"),
                analysis_type=payload.get("analysis_type", "predicted"),
            )
        except ValueError as exc:
            return jsonify(error=str(exc)), 400

        return jsonify(analysis)

    @api.post("/api/sleep/analyze-recording")
    def analyze_sleep_recording():
        files = request.files.getlist("file") or request.files.getlist("files")
        if not files:
            single_file = request.files.get("file") or request.files.get("files")
            files = [single_file] if single_file is not None else []
        if not files:
            return jsonify(error="file is required as form-data"), 400

        requested_channel = request.form.get("channel")
        model_path = request.form.get("model_path") or app.config.get("SLEEP_MODEL_PATH") or None
        batch_size = int(request.form.get("batch_size", 64))
        sustained_sleep_minutes = int(request.form.get("sustained_sleep_minutes", 10))
        sustained_wake_minutes = int(request.form.get("sustained_wake_minutes", 10))
        minimum_sleep_fraction = float(request.form.get("minimum_sleep_fraction", 0.8))
        minimum_wake_fraction = float(request.form.get("minimum_wake_fraction", 0.8))

        analyses = []
        for index, file in enumerate(files):
            if file is None or not file.filename:
                continue
            try:
                (
                    recording,
                    sample_rate,
                    labels,
                    channel_label,
                    total_samples,
                    analysis_samples,
                    recording_start_time,
                ) = read_edf_signal(file, requested_channel)
                pattern = predict_sleep_recording(
                    recording,
                    model_path=model_path,
                    sampling_frequency=100,
                    epoch_seconds=30,
                    include_predictions=True,
                    batch_size=batch_size,
                )
                analysis = analyze_sleep_sequence(
                    pattern.get("predicted_classes") or [],
                    epoch_duration_seconds=int(round(DEFAULT_EPOCH_LENGTH / sample_rate)) if sample_rate > 0 else 30,
                    sustained_sleep_minutes=sustained_sleep_minutes,
                    sustained_wake_minutes=sustained_wake_minutes,
                    minimum_sleep_fraction=minimum_sleep_fraction,
                    minimum_wake_fraction=minimum_wake_fraction,
                    recording_start_time=recording_start_time,
                    start_offset_epochs=int(pattern.get("skipped_initial_epochs", 0)),
                    class_names=pattern.get("class_names"),
                    analysis_type="predicted",
                )
                analysis.update(
                    {
                        "file_name": file.filename,
                        "channel": channel_label,
                        "sampling_rate": sample_rate,
                        "recording_total_samples": total_samples,
                        "analysis_samples": analysis_samples,
                        "recording_preview": recording[: min(3000, int(recording.size))].tolist(),
                        "predictions": pattern,
                    }
                )
                if index == 0:
                    analysis["analysis_role"] = "primary"
                analyses.append(analysis)
            except FileNotFoundError as exc:
                return jsonify(error=str(exc)), 503
            except ValueError as exc:
                return jsonify(error=str(exc)), 400
            except Exception as exc:
                return jsonify(error=f"analysis failed: {exc}"), 500

        if not analyses:
            return jsonify(error="no valid files were provided"), 400

        if len(analyses) == 1:
            return jsonify(analyses[0])

        batch = analyze_multiple_nights(
            [
                {
                    "stage_sequence": item.get("predictions", {}).get("predicted_classes", []),
                    "recording_start_time": item.get("recording_start_time"),
                    "start_offset_epochs": item.get("skipped_initial_epochs", 0),
                    "class_names": item.get("predictions", {}).get("class_names"),
                    "sleep_date": item.get("sleep_date"),
                    "night_id": item.get("file_name"),
                    "analysis_type": "predicted",
                }
                for item in analyses
            ]
        )
        batch["nights"] = analyses
        return jsonify(batch)

    @api.post("/api/sleep/upload-edf")
    def upload_edf_recording():
        file = request.files.get("file")
        if file is None or not file.filename:
            return jsonify(error="file is required as form-data"), 400

        requested_channel = request.form.get("channel")
        include_recording = request.form.get("include_recording", "false").lower() in (
            "1",
            "true",
            "yes",
        )
        download_full = request.form.get("download", "false").lower() in (
            "1",
            "true",
            "yes",
        )
        preview_samples = int(request.form.get("preview_samples", 3000))
        try:
            (
                recording,
                sample_rate,
                labels,
                channel_label,
                total_samples,
                analysis_samples,
                recording_start_time,
            ) = read_edf_signal(file, requested_channel)

            preview_samples = max(0, min(preview_samples, int(recording.size)))
            recording_preview = recording[:preview_samples].tolist()

            duration_seconds = None
            epoch_seconds = None
            if sample_rate > 0:
                duration_seconds = float(recording.size / sample_rate)
                epoch_value = DEFAULT_EPOCH_LENGTH / sample_rate
                if epoch_value.is_integer():
                    epoch_seconds = int(epoch_value)
                else:
                    epoch_seconds = float(round(epoch_value, 4))

            stats = {
                "min": float(np.min(recording)),
                "max": float(np.max(recording)),
                "mean": float(np.mean(recording)),
                "std": float(np.std(recording)),
            }

            payload = {
                "recording_preview": recording_preview,
                "recording_preview_samples": int(preview_samples),
                "recording_total_samples": int(total_samples),
                "recording_included": include_recording,
                "sampling_frequency": int(sample_rate) if sample_rate.is_integer() else sample_rate,
                "epoch_seconds": epoch_seconds,
                "channel": channel_label,
                "available_channels": labels,
                "samples": int(analysis_samples),
                "duration_seconds": duration_seconds,
                "stats": stats,
                "recording_start_time": recording_start_time.isoformat() if hasattr(recording_start_time, "isoformat") else (str(recording_start_time) if recording_start_time else None),
            }

            if include_recording and download_full:
                payload["recording"] = recording.tolist()
                json_bytes = json.dumps(payload).encode("utf-8")
                return send_file(
                    io.BytesIO(json_bytes),
                    mimetype="application/json",
                    as_attachment=True,
                    download_name="sleep_recording.json",
                )

            if include_recording:
                payload["recording"] = recording.tolist()

            return jsonify(payload)
        except Exception as exc:
            return jsonify(error=f"failed to read EDF: {exc}"), 400

    @api.post("/api/sleep/report-edf")
    def report_edf():
        file = request.files.get("file")
        if file is None or not file.filename:
            return jsonify(error="file is required as form-data"), 400

        requested_channel = request.form.get("channel")
        report_minutes_raw = request.form.get("report_minutes", "120")
        try:
            report_minutes = float(report_minutes_raw)
            if report_minutes <= 0:
                report_minutes = None
        except (TypeError, ValueError):
            report_minutes = 120.0
        model_path = app.config.get("SLEEP_MODEL_PATH") or None
        generated_at = datetime.utcnow().strftime("%Y-%m-%d %H:%M")

        try:
            (
                recording,
                sample_rate,
                labels,
                channel_label,
                total_samples,
                analysis_samples,
                recording_start_time,
            ) = read_edf_signal(file, requested_channel, max_minutes=report_minutes)
            pattern = predict_sleep_recording(
                recording,
                model_path=model_path,
                include_predictions=False,
                batch_size=64,
            )
        except FileNotFoundError as exc:
            return jsonify(error=str(exc)), 503
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        except Exception as exc:
            return jsonify(error=f"report generation failed: {exc}"), 500

        stage_percentages = pattern.get("stage_percentages", {})
        sleep_score, sleep_category, deviations = compute_sleep_score(stage_percentages)

        epoch_seconds = None
        if sample_rate > 0:
            epoch_value = DEFAULT_EPOCH_LENGTH / sample_rate
            if epoch_value.is_integer():
                epoch_seconds = int(epoch_value)

        analysis_minutes = None
        total_minutes = None
        if sample_rate > 0:
            analysis_minutes = analysis_samples / sample_rate / 60.0
            total_minutes = total_samples / sample_rate / 60.0

        report = {
            "generated_at": generated_at,
            "file_name": file.filename,
            "channel": channel_label,
            "sampling_rate": sample_rate,
            "epoch_seconds": epoch_seconds,
            "sleep_score": sleep_score,
            "sleep_category": sleep_category,
            "stage_percentages": stage_percentages,
            "deviations": deviations,
            "analysis_minutes": analysis_minutes,
            "total_minutes": total_minutes,
            "targets": {
                "Wake": (0.0, 10.0),
                "N1": (5.0, 10.0),
                "N2": (45.0, 55.0),
                "N3": (13.0, 23.0),
                "REM": (20.0, 25.0),
            },
            "stage_order": ["Wake", "N1", "N2", "N3", "REM"],
        }

        try:
            pdf_bytes = build_sleep_report_pdf(report)
        except Exception as exc:
            return jsonify(error=f"report rendering failed: {exc}"), 500

        return send_file(
            pdf_bytes,
            mimetype="application/pdf",
            as_attachment=True,
            download_name="sleep_report.pdf",
        )

    @api.post("/api/sleep/sessions")
    def create_sleep_session():
        db_error = require_db()
        if db_error:
            return db_error
        payload = request.get_json(silent=True) or {}
        if not payload.get("user_id") or not payload.get("sleep_date"):
            return jsonify(error="user_id and sleep_date are required"), 400
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        result = app.db.sleep_sessions.insert_one(payload)
        doc = app.db.sleep_sessions.find_one({"_id": result.inserted_id})
        return jsonify(serialize_doc(doc)), 201

    @api.get("/api/sleep/sessions")
    def list_sleep_sessions():
        db_error = require_db()
        if db_error:
            return db_error
        user_id = request.args.get("user_id")
        limit = parse_limit(request.args.get("limit"))
        skip = int(request.args.get("skip", 0))
        query = {"user_id": user_id} if user_id else {}
        cursor = (
            app.db.sleep_sessions.find(query).sort("sleep_date", -1).skip(skip).limit(limit)
        )
        return jsonify([serialize_doc(doc) for doc in cursor])

    @api.get("/api/sleep/sessions/<session_id>")
    def get_sleep_session(session_id):
        db_error = require_db()
        if db_error:
            return db_error
        try:
            doc = app.db.sleep_sessions.find_one({"_id": ObjectId(session_id)})
        except Exception:
            return jsonify(error="invalid session id"), 400
        if not doc:
            return jsonify(error="not found"), 404
        return jsonify(serialize_doc(doc))

    @api.post("/api/fitness/workouts")
    def create_workout():
        db_error = require_db()
        if db_error:
            return db_error
        payload = request.get_json(silent=True) or {}
        if not payload.get("user_id") or not payload.get("workout_date"):
            return jsonify(error="user_id and workout_date are required"), 400
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        result = app.db.fitness_workouts.insert_one(payload)
        doc = app.db.fitness_workouts.find_one({"_id": result.inserted_id})
        return jsonify(serialize_doc(doc)), 201

    @api.get("/api/fitness/workouts")
    def list_workouts():
        db_error = require_db()
        if db_error:
            return db_error
        user_id = request.args.get("user_id")
        limit = parse_limit(request.args.get("limit"))
        skip = int(request.args.get("skip", 0))
        query = {"user_id": user_id} if user_id else {}
        cursor = (
            app.db.fitness_workouts.find(query)
            .sort("workout_date", -1)
            .skip(skip)
            .limit(limit)
        )
        return jsonify([serialize_doc(doc) for doc in cursor])

    @api.get("/api/fitness/workouts/<workout_id>")
    def get_workout(workout_id):
        db_error = require_db()
        if db_error:
            return db_error
        try:
            doc = app.db.fitness_workouts.find_one({"_id": ObjectId(workout_id)})
        except Exception:
            return jsonify(error="invalid workout id"), 400
        if not doc:
            return jsonify(error="not found"), 404
        return jsonify(serialize_doc(doc))

    @api.post("/api/mental/moods")
    def create_mood_entry():
        db_error = require_db()
        if db_error:
            return db_error
        payload = request.get_json(silent=True) or {}
        if not payload.get("user_id") or payload.get("mood_score") is None:
            return jsonify(error="user_id and mood_score are required"), 400
        payload.setdefault("created_at", datetime.utcnow().isoformat())
        result = app.db.mood_entries.insert_one(payload)
        doc = app.db.mood_entries.find_one({"_id": result.inserted_id})
        return jsonify(serialize_doc(doc)), 201

    @api.get("/api/mental/moods")
    def list_mood_entries():
        db_error = require_db()
        if db_error:
            return db_error
        user_id = request.args.get("user_id")
        limit = parse_limit(request.args.get("limit"))
        skip = int(request.args.get("skip", 0))
        query = {"user_id": user_id} if user_id else {}
        cursor = (
            app.db.mood_entries.find(query).sort("created_at", -1).skip(skip).limit(limit)
        )
        return jsonify([serialize_doc(doc) for doc in cursor])

    @api.get("/api/mental/moods/<entry_id>")
    def get_mood_entry(entry_id):
        db_error = require_db()
        if db_error:
            return db_error
        try:
            doc = app.db.mood_entries.find_one({"_id": ObjectId(entry_id)})
        except Exception:
            return jsonify(error="invalid mood id"), 400
        if not doc:
            return jsonify(error="not found"), 404
        return jsonify(serialize_doc(doc))

    @api.get("/api/insights/correlation")
    def correlation_insight():
        db_error = require_db()
        if db_error:
            return db_error
        user_id = request.args.get("user_id")
        if not user_id:
            return jsonify(error="user_id is required"), 400
        sleep_docs = app.db.sleep_sessions.find({"user_id": user_id})
        fitness_docs = app.db.fitness_workouts.find({"user_id": user_id})

        sleep_by_date = {}
        for doc in sleep_docs:
            sleep_date = parse_iso_date(doc.get("sleep_date"))
            if sleep_date and doc.get("metrics", {}).get("deep_sleep_pct") is not None:
                sleep_by_date[sleep_date] = doc["metrics"]["deep_sleep_pct"]

        fitness_by_date = {}
        for doc in fitness_docs:
            workout_date = parse_iso_date(doc.get("workout_date"))
            if workout_date and doc.get("hrv", {}).get("recovery_score") is not None:
                fitness_by_date[workout_date] = doc["hrv"]["recovery_score"]

        points = []
        for date_key, deep_sleep_pct in sleep_by_date.items():
            if date_key in fitness_by_date:
                points.append((deep_sleep_pct, fitness_by_date[date_key], date_key.isoformat()))

        corr_value = pearson([(p[0], p[1]) for p in points])
        payload = [
            {"date": p[2], "deep_sleep_pct": p[0], "recovery_score": p[1]} for p in points
        ]
        return jsonify({"correlation": corr_value, "points": payload})

    @api.get("/api/insights/stress-signal")
    def stress_signal():
        db_error = require_db()
        if db_error:
            return db_error
        user_id = request.args.get("user_id")
        if not user_id:
            return jsonify(error="user_id is required"), 400
        days = int(request.args.get("days", 7))

        sleep_docs = list(app.db.sleep_sessions.find({"user_id": user_id}))
        fitness_docs = list(app.db.fitness_workouts.find({"user_id": user_id}))
        mood_docs = list(app.db.mood_entries.find({"user_id": user_id}))

        sleep_map = {}
        for doc in sleep_docs:
            date_key = parse_iso_date(doc.get("sleep_date"))
            if date_key:
                sleep_map[date_key] = doc.get("metrics", {})

        fitness_map = {}
        for doc in fitness_docs:
            date_key = parse_iso_date(doc.get("workout_date"))
            if date_key:
                fitness_map[date_key] = doc.get("hrv", {})

        mood_map = {}
        for doc in mood_docs:
            date_key = parse_iso_date(doc.get("created_at"))
            if date_key:
                mood_map[date_key] = doc

        all_dates = sorted(set(sleep_map) | set(fitness_map) | set(mood_map), reverse=True)
        window_dates = all_dates[:days]

        low_eff = 0
        low_recovery = 0
        low_mood = 0
        combined = 0
        for date_key in window_dates:
            efficiency = sleep_map.get(date_key, {}).get("efficiency")
            recovery = fitness_map.get(date_key, {}).get("recovery_score")
            mood_score = mood_map.get(date_key, {}).get("mood_score")

            eff_flag = efficiency is not None and efficiency < 85
            rec_flag = recovery is not None and recovery < 50
            mood_flag = mood_score is not None and mood_score < 3

            low_eff += int(eff_flag)
            low_recovery += int(rec_flag)
            low_mood += int(mood_flag)
            if eff_flag and rec_flag and mood_flag:
                combined += 1

        return jsonify(
            {
                "window_days": len(window_dates),
                "low_efficiency_days": low_eff,
                "low_recovery_days": low_recovery,
                "low_mood_days": low_mood,
                "combined_days": combined,
                "signal": "high" if combined >= 3 else "normal",
            }
        )

    app.register_blueprint(api)
