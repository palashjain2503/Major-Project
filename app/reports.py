from __future__ import annotations

import io
import os
from tempfile import TemporaryDirectory

from fpdf import FPDF

from .plotting import (
    plot_sleep_score,
    plot_stage_deviation,
    plot_stage_distribution,
    plot_sleep_wake_share,
)


def build_sleep_report_pdf(report: dict):
    try:
        pdf = FPDF(orientation="P", unit="mm", format="A4")
    except Exception as exc:
        raise RuntimeError(f"failed to initialize PDF generator: {exc}")
    pdf.set_margins(15, 15, 15)
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    content_width = pdf.w - pdf.l_margin - pdf.r_margin

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "Sleep Report", ln=True)

    # Safely render header fields, converting unknown types to strings
    pdf.set_font("Helvetica", "", 11)
    pdf.set_x(pdf.l_margin)
    try:
        gen = report.get("generated_at")
        gen_text = str(gen) if gen is not None else "unknown"
        pdf.multi_cell(content_width, 6, f"Generated: {gen_text} UTC")
    except Exception:
        pdf.multi_cell(content_width, 6, "Generated: unknown UTC")
    pdf.set_x(pdf.l_margin)
    try:
        fname = report.get("file_name")
        pdf.multi_cell(content_width, 6, f"File: {str(fname) if fname is not None else 'unknown'}")
    except Exception:
        pdf.multi_cell(content_width, 6, "File: unknown")
    pdf.set_x(pdf.l_margin)
    try:
        channel = report.get("channel")
        pdf.multi_cell(content_width, 6, f"Channel: {str(channel) if channel is not None else 'unknown'}")
    except Exception:
        pdf.multi_cell(content_width, 6, "Channel: unknown")
    sampling_rate = report.get("sampling_rate")
    try:
        if sampling_rate is not None:
            sampling_rate_val = float(sampling_rate)
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(content_width, 6, f"Sampling rate: {sampling_rate_val:.2f} Hz")
        else:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(content_width, 6, "Sampling rate: unknown")
    except Exception:
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(content_width, 6, "Sampling rate: unknown")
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
    sleep_score = report.get("sleep_score") or 0
    sleep_category = report.get("sleep_category") or "Unknown"
    pdf.multi_cell(
        content_width,
        6,
        f"Sleep score: {sleep_score}/100 ({sleep_category}). "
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
    stage_order = report.get("stage_order", ["Wake", "N1", "N2", "N3", "REM"])
    stage_percentages = report.get("stage_percentages", {}) or {}
    targets = report.get("targets") or {s: (0, 100) for s in stage_order}
    deviations = report.get("deviations") or {s: {"status": "within", "diff": 0.0} for s in stage_order}

    for stage in stage_order:
        try:
            percent = float(stage_percentages.get(stage, 0.0))
        except Exception:
            percent = 0.0
        low, high = targets.get(stage, (0, 100))
        dev = deviations.get(stage, {"status": "within", "diff": 0.0})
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
        # Run plotting but guard against failures — include notes instead of crashing
        try:
            plot_sleep_score(sleep_score, score_plot_path)
        except Exception:
            score_plot_path = None
        try:
            plot_stage_distribution(
                stage_percentages,
                targets,
                stage_plot_path,
            )
        except Exception:
            stage_plot_path = None
        try:
            plot_stage_deviation(
                stage_percentages,
                targets,
                deviation_plot_path,
            )
        except Exception:
            deviation_plot_path = None
        try:
            plot_sleep_wake_share(stage_percentages, sleep_wake_plot_path)
        except Exception:
            sleep_wake_plot_path = None

        try:
            pdf.add_page()
        except Exception:
            pass
        content_width = pdf.w - pdf.l_margin - pdf.r_margin
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "Visual Summary", ln=True)
        pdf.ln(2)
        # Insert images if they were successfully created
        if score_plot_path and os.path.exists(score_plot_path):
            try:
                pdf.image(score_plot_path, w=content_width)
            except Exception:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(content_width, 6, "(Could not render score plot)")
        else:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(content_width, 6, "(Score plot not available)")
        pdf.ln(4)
        if sleep_wake_plot_path and os.path.exists(sleep_wake_plot_path):
            try:
                pdf.image(sleep_wake_plot_path, w=content_width)
            except Exception:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(content_width, 6, "(Could not render sleep/wake chart)")
        else:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(content_width, 6, "(Sleep/wake chart not available)")

        try:
            pdf.add_page()
        except Exception:
            pass
        content_width = pdf.w - pdf.l_margin - pdf.r_margin
        pdf.set_font("Helvetica", "B", 13)
        pdf.cell(0, 8, "Stage Charts", ln=True)
        pdf.ln(2)
        if stage_plot_path and os.path.exists(stage_plot_path):
            try:
                pdf.image(stage_plot_path, w=content_width)
            except Exception:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(content_width, 6, "(Could not render stage distribution)")
        else:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(content_width, 6, "(Stage distribution not available)")
        pdf.ln(4)
        if deviation_plot_path and os.path.exists(deviation_plot_path):
            try:
                pdf.image(deviation_plot_path, w=content_width)
            except Exception:
                pdf.set_x(pdf.l_margin)
                pdf.multi_cell(content_width, 6, "(Could not render deviation chart)")
        else:
            pdf.set_x(pdf.l_margin)
            pdf.multi_cell(content_width, 6, "(Deviation chart not available)")

        output = pdf.output(dest="S")
        if isinstance(output, str):
            output_bytes = output.encode("latin-1")
        else:
            output_bytes = bytes(output)

    return io.BytesIO(output_bytes)
