from __future__ import annotations

import io
import json
import os
from datetime import datetime

from flask import Blueprint, current_app, jsonify, request, send_file
from bson import ObjectId

from ..utils import parse_limit, require_db, serialize_doc, utcnow_iso

try:
    import numpy as np
except Exception:  # pragma: no cover - handled lazily at runtime
    np = None

try:
    from ..edf_utils import read_edf_signal
except Exception:  # pragma: no cover - dataset features are optional at startup
    read_edf_signal = None

try:
    from ..reports import build_sleep_report_pdf
except Exception:  # pragma: no cover - optional when report libs are absent
    build_sleep_report_pdf = None

try:
    from ..scoring import SLEEP_STAGE_TARGETS, compute_sleep_score
except Exception:  # pragma: no cover - fallback handled by route errors
    SLEEP_STAGE_TARGETS = ()
    compute_sleep_score = None

try:
    from ..sleep_inference import (
        DEFAULT_EPOCH_LENGTH,
        predict_sleep_recording,
        predict_sleep_sequence,
    )
except Exception:  # pragma: no cover - lets the app start even without torch/numpy available
    DEFAULT_EPOCH_LENGTH = 3000
    predict_sleep_recording = None
    predict_sleep_sequence = None

try:
    from ..sleep_timing import (
        analyze_multiple_nights,
        analyze_sleep_sequence,
    )
except Exception:  # pragma: no cover - optional analysis functions are loaded on demand
    analyze_multiple_nights = None
    analyze_sleep_sequence = None

sleep_bp = Blueprint("sleep", __name__)


@sleep_bp.post("/api/sleep/predict")
def predict_sleep_stage():
    payload = request.get_json(silent=True) or {}
    sequence = payload.get("sequence")
    if sequence is None:
        return jsonify(error="sequence is required in request body"), 400

    model_path = payload.get("model_path") or current_app.config.get("SLEEP_MODEL_PATH") or None

    try:
        prediction = predict_sleep_sequence(sequence, model_path=model_path)
    except FileNotFoundError as exc:
        return jsonify(error=str(exc)), 503
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception as exc:
        return jsonify(error=f"inference failed: {exc}"), 500

    return jsonify(prediction)


@sleep_bp.post("/api/sleep/pattern")
def predict_sleep_pattern():
    payload = request.get_json(silent=True) or {}
    recording = payload.get("recording")
    if recording is None:
        return jsonify(error="recording is required in request body"), 400

    model_path = payload.get("model_path") or current_app.config.get("SLEEP_MODEL_PATH") or None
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


@sleep_bp.post("/api/sleep/analyze")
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


@sleep_bp.post("/api/sleep/analyze-recording")
def analyze_sleep_recording():
    app = current_app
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


@sleep_bp.post("/api/sleep/upload-edf")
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


@sleep_bp.post("/api/sleep/report-edf")
def report_edf():
    app = current_app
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
        "targets": SLEEP_STAGE_TARGETS,
        "stage_order": ["Wake", "N1", "N2", "N3", "REM"],
    }

    try:
        pdf_bytes = build_sleep_report_pdf(report)
    except Exception as exc:
        current_app.logger.exception("failed to build sleep report PDF")
        return jsonify(error=f"report rendering failed: {exc}"), 500

    return send_file(
        pdf_bytes,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="sleep_report.pdf",
    )


@sleep_bp.post("/api/sleep/sessions")
def create_sleep_session():
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    payload = request.get_json(silent=True) or {}
    if not payload.get("user_id") or not payload.get("sleep_date"):
        return jsonify(error="user_id and sleep_date are required"), 400
    payload.setdefault("created_at", utcnow_iso())
    result = app.db.sleep_sessions.insert_one(payload)
    doc = app.db.sleep_sessions.find_one({"_id": result.inserted_id})
    return jsonify(serialize_doc(doc)), 201


@sleep_bp.get("/api/sleep/sessions")
def list_sleep_sessions():
    app = current_app
    db_error = require_db(app)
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


@sleep_bp.get("/api/sleep/sessions/<session_id>")
def get_sleep_session(session_id):
    app = current_app
    db_error = require_db(app)
    if db_error:
        return db_error
    try:
        doc = app.db.sleep_sessions.find_one({"_id": ObjectId(session_id)})
    except Exception:
        return jsonify(error="invalid session id"), 400
    if not doc:
        return jsonify(error="not found"), 404
    return jsonify(serialize_doc(doc))
