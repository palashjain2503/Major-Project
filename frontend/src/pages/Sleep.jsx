import { useCallback, useEffect, useRef, useState } from "react";

import Hypnogram from "../components/Hypnogram.jsx";
import WaveformChart from "../components/WaveformChart.jsx";
<<<<<<< Updated upstream
import { getUserId } from "../lib/userId.js";
=======
import { getUserId, DEMO_USER_ID } from "../lib/userId.js";
>>>>>>> Stashed changes

function countSleepCycles(stages) {
  if (!Array.isArray(stages)) return null;
  let cycles = 0;
  let previous = null;
  for (const stage of stages) {
    if (stage === "REM" && previous !== "REM") cycles += 1;
    previous = stage;
  }
  return cycles;
}

function segmentsFromStages(stages, epochSeconds) {
  if (!Array.isArray(stages) || stages.length === 0) return [];
  const segments = [];
  let startEpoch = 0;
  let current = stages[0];
  for (let index = 1; index <= stages.length; index += 1) {
    if (index === stages.length || stages[index] !== current) {
      segments.push({
        start_sec: startEpoch * epochSeconds,
        end_sec: index * epochSeconds,
        stage: String(current)
      });
      if (index < stages.length) {
        current = stages[index];
        startEpoch = index;
      }
    }
  }
  return segments;
}

export default function Sleep() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [includeFullRecording, setIncludeFullRecording] = useState(false);
  const [fullReport, setFullReport] = useState(false);
  const [uploadState, setUploadState] = useState("idle");
  const [uploadError, setUploadError] = useState("");
  const [uploadResult, setUploadResult] = useState(null);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [reportState, setReportState] = useState("idle");
  const [reportError, setReportError] = useState("");
  const [sessions, setSessions] = useState([]);
  const [sessionsLoading, setSessionsLoading] = useState(true);
  const [sessionsError, setSessionsError] = useState("");
  const [selectedSessionId, setSelectedSessionId] = useState(null);
  const fileInputRef = useRef(null);
  const previewSamples = 3000;
  const reportMinutes = 120;

  const userId = getUserId();

  const loadSessions = useCallback(async () => {
    setSessionsLoading(true);
    setSessionsError("");
    try {
      const response = await fetch(`/api/sleep/sessions?user_id=${userId}&limit=30`);
      if (!response.ok) throw new Error("Could not load sleep sessions");
      const data = await response.json();
      // If the user has no personal sessions, fall back to any recent session
      if ((!data || data.length === 0)) {
        try {
<<<<<<< Updated upstream
          const fallbackRes = await fetch(`/api/sleep/sessions?limit=30`);
=======
          const fallbackRes = await fetch(`/api/sleep/sessions?user_id=${DEMO_USER_ID}&limit=30`);
>>>>>>> Stashed changes
          const fallbackData = fallbackRes.ok ? await fallbackRes.json() : [];
          setSessions(fallbackData);
        } catch {
          setSessions([]);
        }
      } else {
        setSessions(data);
      }
    } catch (err) {
      setSessionsError(err.message || "Could not load sleep sessions");
    } finally {
      setSessionsLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  const handleFileChange = (event) => {
    const file = event.target.files && event.target.files[0];
    setSelectedFile(file || null);
    setUploadError("");
    setUploadResult(null);
    setAnalysisResult(null);
    setUploadState("idle");
    setReportError("");
    setReportState("idle");
    setSelectedSessionId(null);
  };

  const persistCircadianSequence = (sequence) => {
    if (!Array.isArray(sequence) || sequence.length === 0) return;
    const normalized = sequence.map((value) => String(value));
    localStorage.setItem("circadian-stage-sequence", JSON.stringify(normalized));
    window.dispatchEvent(new CustomEvent("circadian-stage-updated"));
  };

  const persistSession = async (analysis, fileName) => {
    const stages = analysis?.predictions?.predicted_classes;
    const efficiency = analysis?.sleep_efficiency_percent;
    const latencyMinutes = analysis?.sleep_onset_minutes_from_recording_start;
    if (efficiency == null || latencyMinutes == null) return;

    const epochSeconds = analysis?.epoch_duration_seconds || 30;
    const stagePercentages = analysis?.stage_percentages || {};
    const sleepDate = analysis?.recording_start_time
      ? String(analysis.recording_start_time).slice(0, 10)
      : new Date().toISOString().slice(0, 10);

    const payload = {
      user_id: userId,
      sleep_date: sleepDate,
      source: "upload",
      edf_filename: fileName || undefined,
      metrics: {
        efficiency,
        latency_minutes: latencyMinutes,
        deep_sleep_pct: stagePercentages.N3,
        rem_sleep_pct: stagePercentages.REM,
        cycles: countSleepCycles(stages)
      },
      stage_percentages: stagePercentages,
      stage_segments: segmentsFromStages(stages, epochSeconds),
      predicted_classes: stages,
      epoch_seconds: epochSeconds,
      waso_minutes: analysis?.waso_minutes
    };

    try {
      await fetch("/api/sleep/sessions", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      await loadSessions();
      // Notify dashboard to refresh summary when a new session is persisted.
      window.dispatchEvent(new CustomEvent("dashboard-data-updated"));
    } catch {
      // Non-fatal: the analysis is still shown above even if saving history fails.
    }
  };

  const handleUpload = async () => {
    if (!selectedFile) {
      setUploadError("Please select an EDF file first.");
      setUploadState("error");
      return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("include_recording", includeFullRecording ? "true" : "false");
    formData.append("preview_samples", String(previewSamples));

    setUploadState("uploading");
    setUploadError("");
    setAnalysisResult(null);

    try {
      if (includeFullRecording) {
        formData.append("download", "true");
      }
      const response = await fetch("/api/sleep/upload-edf", {
        method: "POST",
        body: formData
      });
      if (includeFullRecording) {
        if (!response.ok) {
          const responseText = await response.text();
          throw new Error(responseText || "Upload failed.");
        }
        const blob = await response.blob();
        const downloadUrl = window.URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = downloadUrl;
        link.download = "sleep_recording.json";
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.URL.revokeObjectURL(downloadUrl);
        setUploadResult(null);
        setUploadState("success");
        return;
      }

      const responseText = await response.text();
      let data = null;
      if (responseText) {
        try {
          data = JSON.parse(responseText);
        } catch (parseError) {
          data = null;
        }
      }
      if (!response.ok) {
        const message = (data && data.error) || responseText || "Upload failed.";
        throw new Error(message);
      }
      if (!data) {
        throw new Error("Upload succeeded but no JSON was returned.");
      }

      const predictionForm = new FormData();
      predictionForm.append("file", selectedFile);
      const predictionResponse = await fetch("/api/sleep/analyze-recording", {
        method: "POST",
        body: predictionForm
      });

      const predictionText = await predictionResponse.text();
      let predictionData = null;
      if (predictionText) {
        try {
          predictionData = JSON.parse(predictionText);
        } catch (parseError) {
          predictionData = null;
        }
      }

      const predictedClasses =
        predictionData?.predictions?.predicted_classes ||
        predictionData?.predicted_classes ||
        predictionData?.stage_sequence ||
        predictionData?.labels ||
        [];

      if (Array.isArray(predictedClasses) && predictedClasses.length > 0) {
        persistCircadianSequence(predictedClasses);
      }

      if (predictionData && predictionResponse.ok) {
        setAnalysisResult(predictionData);
        setSelectedSessionId(null);
        await persistSession(predictionData, selectedFile.name);
      }

      setUploadResult(data);
      setUploadState("success");
    } catch (error) {
      setUploadError(error.message || "Upload failed.");
      setUploadState("error");
    }
  };

  const handleDownloadReport = async () => {
    if (!selectedFile) {
      setReportError("Please select an EDF file first.");
      setReportState("error");
      return;
    }

    const formData = new FormData();
    formData.append("file", selectedFile);
    formData.append("report_minutes", fullReport ? "0" : String(reportMinutes));

    setReportState("generating");
    setReportError("");

    try {
      const response = await fetch("/api/sleep/report-edf", {
        method: "POST",
        body: formData
      });

      if (!response.ok) {
        const responseText = await response.text();
        let message = responseText || "Failed to generate report.";
        try {
          const data = JSON.parse(responseText);
          message = data.error || message;
        } catch (parseError) {
          // Leave message as-is when response is not JSON.
        }
        throw new Error(message);
      }

      const blob = await response.blob();
      const downloadUrl = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = downloadUrl;
      link.download = "sleep_report.pdf";
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(downloadUrl);

      setReportState("success");
    } catch (error) {
      setReportError(error.message || "Failed to generate report.");
      setReportState("error");
    }
  };

  const handleAnalyzeClick = () => {
    if (!selectedFile) {
      if (fileInputRef.current) {
        fileInputRef.current.click();
      } else {
        setUploadError("Please select an EDF file first.");
        setUploadState("error");
      }
      return;
    }
    handleUpload();
  };

  const selectedSession = selectedSessionId
    ? sessions.find((session) => session.id === selectedSessionId)
    : null;
  const latestSession = sessions[0];
  const displaySession = selectedSession || latestSession;

<<<<<<< Updated upstream
  const hypnogramSegments = displaySession?.stage_segments;
=======
  // Same pattern as the raw EEG chart below: when a fresh analysis just
  // ran, pull straight from analysisResult; only fall back to a saved
  // session (segments preferred, else computed from its stages) when
  // there's no fresh analysis to show (e.g. browsing session history).
>>>>>>> Stashed changes
  const hypnogramStages = analysisResult
    ? analysisResult?.predictions?.predicted_classes
    : displaySession?.predicted_classes;
  const hypnogramEpochSeconds = analysisResult
    ? analysisResult?.epoch_duration_seconds || 30
    : displaySession?.epoch_seconds || 30;
<<<<<<< Updated upstream

  // If the stored session lacks explicit `stage_segments` but has a
  // `predicted_classes` array, compute segments client-side so the
  // hypnogram can render reliably.
  const computedSessionSegments =
    !hypnogramSegments && displaySession?.predicted_classes
      ? segmentsFromStages(displaySession.predicted_classes, hypnogramEpochSeconds)
      : hypnogramSegments;
=======
  const hypnogramSegments = analysisResult
    ? null
    : displaySession?.stage_segments ||
      (displaySession?.predicted_classes
        ? segmentsFromStages(displaySession.predicted_classes, hypnogramEpochSeconds)
        : null);
>>>>>>> Stashed changes

  const metrics = displaySession?.metrics;
  const summaryText =
    metrics && metrics.efficiency != null
      ? `Efficiency ${metrics.efficiency}%, Deep sleep ${metrics.deep_sleep_pct ?? "-"}%, REM ${metrics.rem_sleep_pct ?? "-"}%.`
      : "No sessions logged yet - upload an EDF file to get your first hypnogram and metrics.";

  return (
    <section className="dashboard-panel">
      <h2>Sleep Intelligence</h2>
      <p className="muted">
        Upload EDF files, review hypnograms, and track nightly sleep quality.
      </p>
      <div className="panel-card upload-card">
        <div>
          <h3>Upload EEG / EDF</h3>
          <p className="muted">
            Drop an EDF file to generate stage labels, hypnogram, and sleep
            metrics.
          </p>
        </div>
        <div className="upload-actions">
          <input
            id="eeg-upload"
            type="file"
            accept=".edf,.rec"
            onChange={handleFileChange}
            ref={fileInputRef}
          />
          <label className="checkbox-row" htmlFor="include-recording">
            <input
              id="include-recording"
              type="checkbox"
              checked={includeFullRecording}
              onChange={(event) => setIncludeFullRecording(event.target.checked)}
            />
            Download full recording JSON (large)
          </label>
          <label className="checkbox-row" htmlFor="full-report">
            <input
              id="full-report"
              type="checkbox"
              checked={fullReport}
              onChange={(event) => setFullReport(event.target.checked)}
            />
            Full-night report (slower)
          </label>
          <button
            className="primary"
            type="button"
            onClick={handleAnalyzeClick}
            disabled={uploadState === "uploading"}
          >
            {uploadState === "uploading" ? "Analyzing..." : "Analyze EEG"}
          </button>
          <button
            className="ghost"
            type="button"
            onClick={handleDownloadReport}
            disabled={reportState === "generating"}
          >
            Download PDF report
          </button>
        </div>
        <div className="upload-status">
          {selectedFile && uploadState === "idle" && (
            <span className="muted">Selected: {selectedFile.name}</span>
          )}
          {uploadState === "uploading" && (
            <span className="muted">Uploading EEG...</span>
          )}
          {uploadState === "success" && (
            <span className="success-text">
              {includeFullRecording
                ? "Recording JSON downloaded."
                : "Analysis complete - hypnogram and metrics updated below."}
            </span>
          )}
          {uploadState === "error" && uploadError && (
            <span className="error-text">{uploadError}</span>
          )}
          {reportState === "generating" && (
            <span className="muted">Generating PDF report...</span>
          )}
          {reportState === "success" && (
            <span className="success-text">Report downloaded.</span>
          )}
          {reportState === "error" && reportError && (
            <span className="error-text">{reportError}</span>
          )}
        </div>
      </div>
      {uploadResult && (
        <article className="panel-card json-card">
          <h3>EEG JSON Inputs</h3>
          <p className="muted">
            Metadata plus a preview of the recording. Enable full recording to
            include all samples.
          </p>
          <pre className="json-output">
            {JSON.stringify(uploadResult, null, 2)}
          </pre>
        </article>
      )}
      <div className="metric-grid">
        <article className="panel-card">
          <h3>Efficiency</h3>
          <ul>
            <li>
              Sleep efficiency (TST / TIB)
              {metrics?.efficiency != null ? ` - ${metrics.efficiency}%` : ""}
            </li>
            <li>
              Sleep onset latency
              {metrics?.latency_minutes != null ? ` - ${metrics.latency_minutes} min` : ""}
            </li>
            <li>REM onset latency</li>
          </ul>
        </article>
        <article className="panel-card">
          <h3>Architecture</h3>
          <ul>
            <li>
              NREM&rarr;REM cycle count{metrics?.cycles != null ? ` - ${metrics.cycles}` : ""}
            </li>
            <li>
              % of TIB in each stage
              {displaySession?.stage_percentages
                ? ` - ${Object.entries(displaySession.stage_percentages)
                    .map(([stage, pct]) => `${stage} ${pct}%`)
                    .join(", ")}`
                : ""}
            </li>
            <li>
              SWS / REM balance
              {metrics?.deep_sleep_pct != null && metrics?.rem_sleep_pct != null
                ? ` - ${metrics.deep_sleep_pct}% / ${metrics.rem_sleep_pct}%`
                : ""}
            </li>
          </ul>
        </article>
        <article className="panel-card">
          <h3>Continuity</h3>
          <ul>
            <li>
              WASO (minutes){displaySession?.waso_minutes != null ? ` - ${displaySession.waso_minutes}` : ""}
            </li>
            <li>Distinct awakenings</li>
            <li>Fragmentation index</li>
          </ul>
        </article>
      </div>
      <div className="panel-grid">
        <article className="panel-card">
          <h3>Hypnogram</h3>
          <Hypnogram
<<<<<<< Updated upstream
            // Render hypnogram only when there is an analysis result or when
            // there is a display session (latest or selected) that contains
            // stage segments/classes. This avoids showing the empty chart on
            // initial load while still showing valid sessions.
            segments={analysisResult ? hypnogramSegments : computedSessionSegments ?? null}
            stages={analysisResult ? analysisResult?.predictions?.predicted_classes : displaySession?.predicted_classes ?? null}
=======
            segments={hypnogramSegments}
            stages={hypnogramStages}
>>>>>>> Stashed changes
            epochSeconds={hypnogramEpochSeconds}
          />
        </article>
        <article className="panel-card">
          <h3>Raw EEG + Stage Labels</h3>
          <WaveformChart values={uploadResult?.recording_preview || analysisResult?.recording_preview} />
        </article>
      </div>
      <div className="panel-grid">
        <article className="panel-card">
          <h3>{selectedSession ? "Selected session" : "Last night"}</h3>
          <p>{summaryText}</p>
          {metrics && (
            <div className="chip-row">
              <span>Latency {metrics.latency_minutes ?? "-"}m</span>
              <span>Cycles {metrics.cycles ?? "-"}</span>
              <span>
                Wake{" "}
                {displaySession?.stage_percentages?.Wake != null
                  ? `${displaySession.stage_percentages.Wake}%`
                  : "-"}
              </span>
            </div>
          )}
        </article>
        <article className="panel-card">
          <h3>Sleep history</h3>
          {sessionsLoading && <p className="muted">Loading sessions...</p>}
          {sessionsError && <p className="error-text">{sessionsError}</p>}
          {!sessionsLoading && sessions.length === 0 && (
            <p className="muted">No sessions yet - analyze an EDF file to log your first one.</p>
          )}
          <ul className="entry-list session-list">
            {sessions.map((session) => (
              <li
                key={session.id}
                className={session.id === selectedSessionId ? "session-item-active" : ""}
                onClick={() => {
                      setSelectedSessionId(session.id);
                      setAnalysisResult(null);
                      // Persist the selected session's stage sequence so the
                      // Circadian page and other consumers update automatically.
                      if (session && Array.isArray(session.predicted_classes) && session.predicted_classes.length) {
                        persistCircadianSequence(session.predicted_classes);
                      }
                }}
                role="button"
                tabIndex={0}
              >
                <div>
                  <strong>{session.sleep_date}</strong>
                  <span className="muted"> - {session.source || "session"}</span>
                </div>
                <div className="entry-meta">
                  <span>Efficiency {session.metrics?.efficiency ?? "-"}%</span>
                  <span>Deep {session.metrics?.deep_sleep_pct ?? "-"}%</span>
                  <span>REM {session.metrics?.rem_sleep_pct ?? "-"}%</span>
                </div>
              </li>
            ))}
          </ul>
        </article>
      </div>
    </section>
  );
}
