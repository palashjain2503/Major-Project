import { useEffect, useMemo, useState } from "react";

const STORAGE_KEY = "circadian-stage-sequence";
const sampleSequence = [
  "Wake","Wake","Wake","Wake","Wake","Wake","Wake","Wake","Wake","Wake",
  "Wake","Wake","Wake","Wake","Wake","Wake","Wake","Wake","Wake","Wake",
  "Wake","Wake","Wake","Wake","Wake","N1","N1","N1","N1","N1",
  "N1","N1","N1","N1","N1","N1","N1","N1","N1","N1",
  "Wake","Wake","Wake","Wake","Wake","N2","N2","N2","N2","N2",
  "N2","N2","N2","N2","N2","N2","N2","N2","N2","N2",
  "Wake","Wake","Wake","Wake","Wake","N3","N3","N3","N3","N3",
  "N3","N3","N3","N3","N3","N3","N3","N3","N3","N3",
  "Wake","Wake","Wake","Wake","Wake","REM","REM","REM","REM","REM",
  "REM","REM","REM","REM","REM","Wake","Wake","Wake","Wake","Wake"
];

const emptyAnalysis = {
  sleep_onset: null,
  final_awakening: null,
  sleep_midpoint: null,
  chronotype: null,
  sleep_efficiency_percent: null,
  total_sleep_time_minutes: null,
  waso_minutes: null,
  time_in_bed_minutes: null,
  number_of_awakenings: null,
  sleep_midpoint_variability_minutes: null,
  chronotype_method: "habitual_midpoint",
  interpretation: "No sleep timing estimate is available yet."
};

function parseStageSequence(rawInput) {
  const trimmed = String(rawInput ?? "").trim();
  if (!trimmed) return [];

  if (trimmed.startsWith("[") || trimmed.startsWith("{")) {
    try {
      const parsed = JSON.parse(trimmed);
      if (Array.isArray(parsed)) return parsed.map((value) => String(value));
      if (parsed && Array.isArray(parsed.stage_sequence)) return parsed.stage_sequence.map((value) => String(value));
      if (parsed && Array.isArray(parsed.predicted_classes)) return parsed.predicted_classes.map((value) => String(value));
      if (parsed && Array.isArray(parsed.labels)) return parsed.labels.map((value) => String(value));
    } catch (parseError) {
      // Fall through to the comma-split parser below.
    }
  }

  const values = trimmed
    .split(/[\s,\n]+/)
    .map((value) => value.trim())
    .filter(Boolean);

  return values;
}

function readStoredSequence() {
  try {
    const rawValue = localStorage.getItem(STORAGE_KEY);
    if (!rawValue) return [];
    const parsed = JSON.parse(rawValue);
    const sequence = Array.isArray(parsed)
      ? parsed
      : Array.isArray(parsed?.stage_sequence)
        ? parsed.stage_sequence
        : [];
    return sequence.map((value) => String(value));
  } catch (error) {
    return [];
  }
}

export default function Circadian() {
  const [stageInput, setStageInput] = useState(() => {
    const storedSequence = readStoredSequence();
    return storedSequence.length ? storedSequence.join(", ") : sampleSequence.join(", ");
  });
  const [analysis, setAnalysis] = useState(emptyAnalysis);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const storedSequence = readStoredSequence();
    if (storedSequence.length) {
      setStageInput(storedSequence.join(", "));
      void handleAnalyze(storedSequence.join(", "));
      return;
    }
    void handleAnalyze(sampleSequence.join(", "));
  }, []);

  useEffect(() => {
    const stages = parseStageSequence(stageInput);
    if (stages.length) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(stages));
    }
  }, [stageInput]);

  useEffect(() => {
    const onSequenceUpdated = () => {
      const storedSequence = readStoredSequence();
      if (storedSequence.length) {
        setStageInput(storedSequence.join(", "));
        void handleAnalyze(storedSequence.join(", "));
      }
    };

    window.addEventListener("circadian-stage-updated", onSequenceUpdated);
    return () => window.removeEventListener("circadian-stage-updated", onSequenceUpdated);
  }, []);

  const hasReliableWindow = Boolean(
    analysis?.sleep_onset || analysis?.final_awakening || analysis?.sleep_midpoint || analysis?.chronotype
  );

  const metrics = useMemo(
    () => {
      const activeAnalysis = analysis ?? emptyAnalysis;
      return [
        { label: "Sleep onset", value: activeAnalysis.sleep_onset || "--" },
        { label: "Final awakening", value: activeAnalysis.final_awakening || "--" },
        { label: "Sleep midpoint", value: activeAnalysis.sleep_midpoint || "--" },
        { label: "Chronotype", value: activeAnalysis.chronotype || "--" },
          {
            label: "Sleep efficiency",
            value:
              activeAnalysis.sleep_efficiency_percent == null
                ? "--%"
                : `${Number(activeAnalysis.sleep_efficiency_percent).toFixed(3)}%`,
          },
        {
          label: "TST",
          value: activeAnalysis.total_sleep_time_minutes == null ? "-- min" : `${activeAnalysis.total_sleep_time_minutes} min`
        }
      ];
    },
    [analysis]
  );

  const stageBreakdown = useMemo(() => {
    const percentMap = analysis?.stage_percentages || {};
    const labels = ["Wake", "N1", "N2", "N3", "REM"];
    const colors = {
      Wake: "#ff9d66",
      N1: "#ffc77d",
      N2: "#5aa9e6",
      N3: "#3b8c74",
      REM: "#7b61ff"
    };

    return labels.map((stage) => ({
      stage,
      percent: Number(percentMap[stage] || 0),
      color: colors[stage] || "#94a3b8"
    }));
  }, [analysis]);

  const insights = useMemo(() => {
    const items = [];

    if (analysis?.chronotype) {
      items.push(`Estimated chronotype: ${analysis.chronotype}.`);
    }
    if (analysis?.sleep_midpoint) {
      items.push(`Sleep midpoint falls around ${analysis.sleep_midpoint}.`);
    }
    if (analysis?.sleep_efficiency_percent != null) {
      try {
        items.push(`Sleep efficiency is ${Number(analysis.sleep_efficiency_percent).toFixed(3)}%.`);
      } catch {
        items.push(`Sleep efficiency is ${analysis.sleep_efficiency_percent}%.`);
      }
    }
    if (analysis?.time_in_bed_minutes != null && analysis?.total_sleep_time_minutes != null) {
      items.push(`Total sleep time is ${analysis.total_sleep_time_minutes} min in ${analysis.time_in_bed_minutes} min in bed.`);
    }
    if (!items.length) {
      items.push("No reliable sustained sleep window is available yet. Upload a valid EEG record or paste a longer stage sequence.");
    }

    return items.slice(0, 4);
  }, [analysis]);

  const handleAnalyze = async (inputOverride = stageInput) => {
    setIsLoading(true);
    setError("");
    try {
      const stages = parseStageSequence(inputOverride);
      if (!stages.length) {
        throw new Error("Enter at least one stage label to analyze.");
      }

      const result = await fetch("/api/sleep/analyze", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          stage_sequence: stages,
          epoch_duration_seconds: 30,
          sustained_sleep_minutes: 10,
          sustained_wake_minutes: 10,
          recording_start_time: "2026-08-18T23:50:00"
        })
      });

      const data = await result.json();
      if (!result.ok) {
        throw new Error(data.error || "Could not analyze the circadian timing.");
      }

      setAnalysis({
        ...emptyAnalysis,
        ...data,
        interpretation:
          data.interpretation ||
          "Sleep timing estimated from the provided stage sequence."
      });
    } catch (loadError) {
      const message = loadError?.message || "Unable to analyze the timing data.";
      const friendlyMessage = message.includes("fetch") || message.includes("Failed to fetch")
        ? "Backend API is not responding. Start the Flask server on localhost:5000 and refresh the page."
        : message;
      setError(friendlyMessage);
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <section className="circadian-page">
      <div className="circadian-header">
        <div>
          <p className="eyebrow">Circadian timing</p>
          <h2>Preliminary chronotype & sleep midpoint</h2>
        </div>
        <button type="button" className="primary" onClick={() => handleAnalyze()} disabled={isLoading}>
          {isLoading ? "Analyzing..." : "Analyze timing"}
        </button>
      </div>

      <div className="circadian-layout">
        <div className="panel-card circadian-panel">
          <h3>Hypnogram input</h3>
          <textarea
            value={stageInput}
            onChange={(event) => setStageInput(event.target.value)}
            className="stage-input"
            rows={10}
            placeholder="Wake, N1, N2, N3, REM"
          />
          <p className="muted">
            Paste a predicted sleep-stage sequence or use the sample sequence to preview the chronotype dashboard.
          </p>
          {error && <p className="error-text">{error}</p>}
        </div>

        <div className="panel-card summary-panel">
          <h3>Timing summary</h3>
          <div className="circadian-metrics">
            {metrics.map((item) => (
              <div key={item.label} className="metric-card">
                <span className="metric-label">{item.label}</span>
                <strong>{item.value}</strong>
              </div>
            ))}
          </div>
          <div className="summary-box">
            <p className="metric-label">Interpretation</p>
            <p>{analysis?.interpretation || emptyAnalysis.interpretation}</p>
          </div>
        </div>
      </div>

      <div className="circadian-visual-grid">
        <div className="panel-card details-panel">
          <h3>Stage breakdown</h3>
          <div className="stage-breakdown">
            {stageBreakdown.map(({ stage, percent, color }) => (
              <div key={stage} className="stage-breakdown-row">
                <div className="stage-breakdown-label-wrap">
                  <span className="stage-pill" style={{ background: color }} />
                  <span>{stage}</span>
                </div>
                <div className="stage-breakdown-bar">
                  <span style={{ width: `${Math.min(percent, 100)}%`, background: color }} />
                </div>
                <strong>{percent.toFixed(1)}%</strong>
              </div>
            ))}
          </div>
        </div>

        <div className="panel-card details-panel">
          <h3>Insights</h3>
          <ul className="insight-list">
            {insights.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      </div>

      <div className="panel-card details-panel">
        <h3>Sleep timing details</h3>
        <div className="detail-grid">
          <div>
            <span className="metric-label">Final awakening</span>
            <strong>{analysis?.final_awakening || "--"}</strong>
          </div>
          <div>
            <span className="metric-label">WASO</span>
            <strong>{analysis?.waso_minutes ?? "--"} min</strong>
          </div>
          <div>
            <span className="metric-label">Time in bed</span>
            <strong>{analysis?.time_in_bed_minutes ?? "--"} min</strong>
          </div>
          <div>
            <span className="metric-label">Awakenings</span>
            <strong>{analysis?.number_of_awakenings ?? "--"}</strong>
          </div>
          <div>
            <span className="metric-label">Midpoint variability</span>
            <strong>{analysis?.sleep_midpoint_variability_minutes ?? "--"} min</strong>
          </div>
          <div>
            <span className="metric-label">Chronotype method</span>
            <strong>{analysis?.chronotype_method || "habitual_midpoint"}</strong>
          </div>
        </div>
      </div>
    </section>
  );
}
