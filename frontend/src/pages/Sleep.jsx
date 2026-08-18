import { useRef, useState } from "react";

export default function Sleep() {
  const [selectedFile, setSelectedFile] = useState(null);
  const [includeFullRecording, setIncludeFullRecording] = useState(false);
  const [fullReport, setFullReport] = useState(false);
  const [uploadState, setUploadState] = useState("idle");
  const [uploadError, setUploadError] = useState("");
  const [uploadResult, setUploadResult] = useState(null);
  const [reportState, setReportState] = useState("idle");
  const [reportError, setReportError] = useState("");
  const fileInputRef = useRef(null);
  const previewSamples = 3000;
  const reportMinutes = 120;

  const handleFileChange = (event) => {
    const file = event.target.files && event.target.files[0];
    setSelectedFile(file || null);
    setUploadError("");
    setUploadResult(null);
    setUploadState("idle");
    setReportError("");
    setReportState("idle");
  };

  const persistCircadianSequence = (sequence) => {
    if (!Array.isArray(sequence) || sequence.length === 0) return;
    const normalized = sequence.map((value) => String(value));
    localStorage.setItem("circadian-stage-sequence", JSON.stringify(normalized));
    window.dispatchEvent(new CustomEvent("circadian-stage-updated"));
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
        predictionData?.predicted_classes ||
        predictionData?.stage_sequence ||
        predictionData?.labels ||
        predictionData?.predictions?.predicted_classes ||
        [];

      if (Array.isArray(predictedClasses) && predictedClasses.length > 0) {
        persistCircadianSequence(predictedClasses);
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
            Analyze EEG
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
                : "JSON inputs ready."}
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
            <li>Sleep efficiency (TST / TIB)</li>
            <li>Sleep onset latency</li>
            <li>REM onset latency</li>
          </ul>
        </article>
        <article className="panel-card">
          <h3>Architecture</h3>
          <ul>
            <li>NREM→REM cycle count</li>
            <li>% of TST in each stage</li>
            <li>SWS / REM balance</li>
          </ul>
        </article>
        <article className="panel-card">
          <h3>Continuity</h3>
          <ul>
            <li>WASO (minutes)</li>
            <li>Distinct awakenings</li>
            <li>Fragmentation index</li>
          </ul>
        </article>
      </div>
      <div className="panel-grid">
        <article className="panel-card">
          <h3>Hypnogram</h3>
          <div className="chart-placeholder"></div>
        </article>
        <article className="panel-card">
          <h3>Raw EEG + Stage Labels</h3>
          <div className="chart-placeholder"></div>
        </article>
      </div>
      <div className="panel-grid">
        <article className="panel-card">
          <h3>Last Night</h3>
          <p>Efficiency 86%, Deep sleep 21%, REM 18%.</p>
          <div className="chip-row">
            <span>Latency 18m</span>
            <span>Cycles 4</span>
            <span>Wake 6%</span>
          </div>
        </article>
        <article className="panel-card">
          <h3>EEG Review</h3>
          <p>Stage overlay ready for waveform inspection.</p>
          <div className="mini-timeline">
            <span></span>
            <span className="active"></span>
            <span></span>
            <span></span>
            <span></span>
          </div>
        </article>
      </div>
    </section>
  );
}
