import { useCallback, useEffect, useState } from "react";

import { getUserId } from "../lib/userId.js";

function sentimentLabel(score) {
  if (score == null) return "-";
  if (score > 0.3) return "Positive";
  if (score < -0.3) return "Negative";
  return "Neutral";
}

export default function Mental() {
  const [moods, setMoods] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [moodScore, setMoodScore] = useState(3);
  const [journalText, setJournalText] = useState("");
  const [sentimentPreview, setSentimentPreview] = useState(null);
  const [submitting, setSubmitting] = useState(false);

  const userId = getUserId();

  const loadMoods = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`/api/mental/moods?user_id=${userId}&limit=20`);
      if (!response.ok) throw new Error("Could not load mood entries");
      setMoods(await response.json());
    } catch (err) {
      setError(err.message || "Could not load mood entries");
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    loadMoods();
  }, [loadMoods]);

  useEffect(() => {
    if (!journalText.trim()) {
      setSentimentPreview(null);
      return undefined;
    }
    const timeout = setTimeout(async () => {
      try {
        const response = await fetch("/api/mental/sentiment/preview", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ journal_text: journalText })
        });
        if (!response.ok) throw new Error("preview failed");
        setSentimentPreview(await response.json());
      } catch {
        setSentimentPreview(null);
      }
    }, 400);
    return () => clearTimeout(timeout);
  }, [journalText]);

  async function handleSubmit(event) {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const response = await fetch("/api/mental/moods", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: userId,
          mood_score: Number(moodScore),
          journal_text: journalText || null
        })
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.error || "Could not save mood entry");
      }
      setJournalText("");
      setMoodScore(3);
      setSentimentPreview(null);
      await loadMoods();
    } catch (err) {
      setError(err.message || "Could not save mood entry");
    } finally {
      setSubmitting(false);
    }
  }

  const latest = moods[0];
  const avgSentiment = (() => {
    const scored = moods.filter((m) => typeof m.sentiment_score === "number");
    if (!scored.length) return null;
    return scored.reduce((sum, m) => sum + m.sentiment_score, 0) / scored.length;
  })();

  return (
    <section className="dashboard-panel page-grid">
      <article className="panel-card">
        <h2>Log how you're feeling</h2>
        <p className="muted">
          Journal text is scored automatically so you can see a sentiment trend over time,
          alongside your self-reported mood.
        </p>
        <form className="form-grid" onSubmit={handleSubmit}>
          <label className="field field-wide">
            <span>Mood (1 = low, 5 = great): {moodScore}</span>
            <input
              type="range"
              min="1"
              max="5"
              step="1"
              value={moodScore}
              onChange={(e) => setMoodScore(e.target.value)}
            />
          </label>
          <label className="field field-wide">
            <span>Journal entry (optional)</span>
            <textarea
              className="textarea-input"
              rows={4}
              placeholder="How was your day?"
              value={journalText}
              onChange={(e) => setJournalText(e.target.value)}
            />
          </label>

          {sentimentPreview && sentimentPreview.sentiment_score !== null && (
            <div className="preview-card">
              <div>
                <p className="stat-label">Detected sentiment</p>
                <h4>{sentimentLabel(sentimentPreview.sentiment_score)}</h4>
              </div>
              <div>
                <p className="stat-label">Score</p>
                <h4>{sentimentPreview.sentiment_score.toFixed(2)}</h4>
              </div>
            </div>
          )}

          {error && <p className="error-text">{error}</p>}

          <button className="primary" type="submit" disabled={submitting}>
            {submitting ? "Saving..." : "Save entry"}
          </button>
        </form>
      </article>

      <article className="panel-card">
        <h2>Recent entries</h2>
        {loading && <p className="muted">Loading...</p>}
        {!loading && moods.length === 0 && (
          <p className="muted">No mood entries yet - log one to see your trend here.</p>
        )}

        {latest && (
          <div className="dashboard-metrics compact">
            <article>
              <p className="stat-label">Latest mood</p>
              <h3>{latest.mood_score}</h3>
              <p className="stat-foot">
                {latest.sentiment_score != null
                  ? `Sentiment ${latest.sentiment_score.toFixed(2)}`
                  : "No journal text"}
              </p>
            </article>
            <article>
              <p className="stat-label">Avg sentiment</p>
              <h3>{avgSentiment != null ? avgSentiment.toFixed(2) : "-"}</h3>
              <p className="stat-foot">{sentimentLabel(avgSentiment)}</p>
            </article>
          </div>
        )}

        <ul className="entry-list">
          {moods.map((m) => (
            <li key={m.id}>
              <div>
                <strong>Mood {m.mood_score}/5</strong>
                <span className="muted"> - {sentimentLabel(m.sentiment_score)}</span>
              </div>
              {m.journal_text && <p className="entry-note">{m.journal_text}</p>}
            </li>
          ))}
        </ul>
      </article>
    </section>
  );
}
