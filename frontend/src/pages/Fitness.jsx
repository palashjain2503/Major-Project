import { useCallback, useEffect, useState } from "react";

<<<<<<< Updated upstream
import { getUserId } from "../lib/userId.js";
=======
import { getUserId, DEMO_USER_ID } from "../lib/userId.js";
>>>>>>> Stashed changes

const emptyForm = {
  activity_type: "Run",
  workout_date: new Date().toISOString().slice(0, 10),
  duration_min: "",
  calories: "",
  raw_ibi_ms: ""
};

function parseIbiInput(value) {
  if (!value.trim()) return [];
  return value
    .split(/[,\s]+/)
    .map((v) => Number(v))
    .filter((v) => Number.isFinite(v) && v > 0);
}

export default function Fitness() {
  const [workouts, setWorkouts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [form, setForm] = useState(emptyForm);
  const [preview, setPreview] = useState(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const userId = getUserId();

  const loadWorkouts = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`/api/fitness/workouts?user_id=${userId}&limit=20`);
      if (!response.ok) throw new Error("Could not load workouts");
      const data = await response.json();
      if (!data || data.length === 0) {
        try {
<<<<<<< Updated upstream
          const fallback = await fetch(`/api/fitness/workouts?limit=20`);
=======
          const fallback = await fetch(`/api/fitness/workouts?user_id=${DEMO_USER_ID}&limit=20`);
>>>>>>> Stashed changes
          const fallbackData = fallback.ok ? await fallback.json() : [];
          setWorkouts(fallbackData);
        } catch {
          setWorkouts([]);
        }
      } else {
        setWorkouts(data);
      }
    } catch (err) {
      setError(err.message || "Could not load workouts");
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    loadWorkouts();
  }, [loadWorkouts]);

  const runPreview = useCallback(async (nextForm) => {
    const ibi = parseIbiInput(nextForm.raw_ibi_ms);
    if (ibi.length < 3) {
      setPreview(null);
      return;
    }
    setPreviewLoading(true);
    try {
      const response = await fetch("/api/fitness/hrv/preview", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_ibi_ms: ibi,
          duration_min: Number(nextForm.duration_min) || null,
          calories: Number(nextForm.calories) || null
        })
      });
      if (!response.ok) throw new Error("preview failed");
      setPreview(await response.json());
    } catch {
      setPreview(null);
    } finally {
      setPreviewLoading(false);
    }
  }, []);

  function updateField(field, value) {
    const next = { ...form, [field]: value };
    setForm(next);
    if (field === "raw_ibi_ms" || field === "duration_min" || field === "calories") {
      runPreview(next);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!form.duration_min || !form.workout_date) return;
    setSubmitting(true);
    setError("");
    try {
      const ibi = parseIbiInput(form.raw_ibi_ms);
      const response = await fetch("/api/fitness/workouts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId,
          activity_type: form.activity_type,
          workout_date: form.workout_date,
          duration_min: Number(form.duration_min),
          calories: form.calories ? Number(form.calories) : null,
          raw_ibi_ms: ibi.length >= 3 ? ibi : undefined
        })
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.error || "Could not save workout");
      }
      setForm(emptyForm);
      setPreview(null);
      await loadWorkouts();
      // Notify other UI parts (dashboard summary) that data changed.
      window.dispatchEvent(new CustomEvent("dashboard-data-updated"));
    } catch (err) {
      setError(err.message || "Could not save workout");
    } finally {
      setSubmitting(false);
    }
  }

  const latest = workouts[0];

  return (
    <section className="dashboard-panel page-grid">
      <article className="panel-card">
        <h2>Log a workout</h2>
        <p className="muted">
          Paste raw beat-to-beat intervals (ms) from a chest strap/wearable to get real
          RMSSD, SDNN, and an intensity label - otherwise we'll classify intensity from
          duration and calories alone.
        </p>
        <p className="muted">
<<<<<<< Updated upstream
          How HRV recovery works: paste a short series (>= 30) of inter-beat
=======
          How HRV recovery works: paste a short series ({"\u2265"} 30) of inter-beat
>>>>>>> Stashed changes
          intervals in milliseconds (e.g. "800, 810, 790, ..."). The app computes
          RMSSD and SDNN from those IBIs and derives a recovery score (0-100)
          and an intensity label. Use chest-strap or validated sensor exports
          for best results.
        </p>
        <form className="form-grid" onSubmit={handleSubmit}>
          <label className="field">
            <span>Activity</span>
            <select
              className="text-input"
              value={form.activity_type}
              onChange={(e) => updateField("activity_type", e.target.value)}
            >
              <option>Run</option>
              <option>Cycle</option>
              <option>Strength</option>
              <option>Yoga</option>
              <option>Swim</option>
              <option>Walk</option>
              <option>Other</option>
            </select>
          </label>
          <label className="field">
            <span>Date</span>
            <input
              className="text-input"
              type="date"
              value={form.workout_date}
              onChange={(e) => updateField("workout_date", e.target.value)}
            />
          </label>
          <label className="field">
            <span>Duration (min)</span>
            <input
              className="text-input"
              type="number"
              min="1"
              value={form.duration_min}
              onChange={(e) => updateField("duration_min", e.target.value)}
              required
            />
          </label>
          <label className="field">
            <span>Calories</span>
            <input
              className="text-input"
              type="number"
              min="0"
              value={form.calories}
              onChange={(e) => updateField("calories", e.target.value)}
            />
          </label>
          <label className="field field-wide">
            <span>Raw IBI series (ms, comma or space separated - optional)</span>
            <textarea
              className="textarea-input"
              rows={3}
              placeholder="812, 798, 830, 805, 790 ..."
              value={form.raw_ibi_ms}
              onChange={(e) => updateField("raw_ibi_ms", e.target.value)}
            />
          </label>

          {previewLoading && <p className="muted">Computing HRV preview...</p>}
          {preview && (
            <div className="preview-card">
              <div>
                <p className="stat-label">RMSSD</p>
                <h4>{preview.rmssd ?? "-"} ms</h4>
              </div>
              <div>
                <p className="stat-label">SDNN</p>
                <h4>{preview.sdnn ?? "-"} ms</h4>
              </div>
              <div>
                <p className="stat-label">Recovery</p>
                <h4>{preview.recovery_score ?? "-"}</h4>
              </div>
              <div>
                <p className="stat-label">Intensity</p>
                <h4>{preview.activity_class ?? "-"}</h4>
              </div>
            </div>
          )}

          {error && <p className="error-text">{error}</p>}

          <button className="primary" type="submit" disabled={submitting}>
            {submitting ? "Saving..." : "Save workout"}
          </button>
        </form>
      </article>

      <article className="panel-card">
        <h2>Recent workouts</h2>
        {loading && <p className="muted">Loading...</p>}
        {!loading && workouts.length === 0 && (
          <p className="muted">No workouts logged yet - add one to see HRV trends here.</p>
        )}

        {latest && (
          <div className="dashboard-metrics compact">
            <article>
              <p className="stat-label">Latest recovery</p>
              <h3>{latest.hrv?.recovery_score ?? "-"}</h3>
              <p className="stat-foot">
                RMSSD {latest.hrv?.rmssd ?? "-"}ms / SDNN {latest.hrv?.sdnn ?? "-"}ms
              </p>
            </article>
            <article>
              <p className="stat-label">Latest intensity</p>
              <h3>{latest.activity_class ?? "-"}</h3>
              <p className="stat-foot">{latest.activity_type}</p>
            </article>
          </div>
        )}

        <ul className="entry-list">
          {workouts.map((w) => (
            <li key={w.id}>
              <div>
                <strong>{w.activity_type}</strong>
                <span className="muted"> - {w.workout_date}</span>
              </div>
              <div className="entry-meta">
                <span>{w.duration_min} min</span>
                {w.calories != null && <span>{w.calories} cal</span>}
                {w.activity_class && <span className="tag">{w.activity_class}</span>}
                {w.hrv?.recovery_score != null && (
                  <span>Recovery {w.hrv.recovery_score}</span>
                )}
              </div>
            </li>
          ))}
        </ul>
      </article>
    </section>
  );
}
