import { useCallback, useEffect, useState } from "react";

import { getUserId } from "../lib/userId.js";

export default function Insights() {
  const [correlation, setCorrelation] = useState(null);
  const [stress, setStress] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const userId = getUserId();

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [corrRes, stressRes] = await Promise.all([
        fetch(`/api/insights/correlation?user_id=${userId}`),
        fetch(`/api/insights/stress-signal?user_id=${userId}&days=7`)
      ]);
      if (!corrRes.ok || !stressRes.ok) {
        throw new Error("Could not load insights");
      }
      setCorrelation(await corrRes.json());
      setStress(await stressRes.json());
    } catch (err) {
      setError(err.message || "Could not load insights");
    } finally {
      setLoading(false);
    }
  }, [userId]);

  useEffect(() => {
    load();
  }, [load]);

  const points = correlation?.points ?? [];
  const maxDeep = Math.max(10, ...points.map((p) => p.deep_sleep_pct));
  const maxRecovery = Math.max(10, ...points.map((p) => p.recovery_score));

  return (
    <section className="dashboard-panel page-grid">
      <article className="panel-card">
        <h2>Sleep &times; recovery correlation</h2>
        <p className="muted">
          Deep-sleep percentage vs. next HRV recovery score, across days that have both
          logged.
        </p>

        {loading && <p className="muted">Loading...</p>}
        {error && <p className="error-text">{error}</p>}

        {!loading && correlation && (
          <>
            <div className="dashboard-metrics compact">
              <article>
                <p className="stat-label">Correlation (r)</p>
                <h3>
                  {correlation.correlation != null
                    ? correlation.correlation.toFixed(2)
                    : "-"}
                </h3>
                <p className="stat-foot">{points.length} overlapping day(s)</p>
              </article>
            </div>
            <p className="insight-explanation">{correlation.explanation}</p>

            {points.length > 0 && (
              <div className="scatter-chart">
                {points.map((p) => (
                  <div className="scatter-row" key={p.date}>
                    <span className="scatter-label">{p.date}</span>
                    <div className="scatter-bar-track">
                      <div
                        className="scatter-bar deep-sleep"
                        style={{ width: `${(p.deep_sleep_pct / maxDeep) * 100}%` }}
                        title={`Deep sleep ${p.deep_sleep_pct}%`}
                      />
                    </div>
                    <div className="scatter-bar-track">
                      <div
                        className="scatter-bar recovery"
                        style={{ width: `${(p.recovery_score / maxRecovery) * 100}%` }}
                        title={`Recovery ${p.recovery_score}`}
                      />
                    </div>
                  </div>
                ))}
                <div className="scatter-legend">
                  <span>
                    <i className="legend-dot deep-sleep" /> Deep sleep %
                  </span>
                  <span>
                    <i className="legend-dot recovery" /> Recovery score
                  </span>
                </div>
              </div>
            )}
          </>
        )}
      </article>

      <article className="panel-card">
        <h2>Stress signal</h2>
        <p className="muted">
          Flags when low sleep efficiency, low HRV recovery, and low mood show up together
          across the last 7 days.
        </p>

        {!loading && stress && (
          <>
            <div className={`stress-badge ${stress.signal}`}>
              {stress.signal === "high" ? "Elevated stress pattern" : "Normal"}
            </div>
            <p className="insight-explanation">{stress.explanation}</p>
            <div className="dashboard-metrics compact">
              <article>
                <p className="stat-label">Low-efficiency days</p>
                <h3>{stress.low_efficiency_days}</h3>
              </article>
              <article>
                <p className="stat-label">Low-recovery days</p>
                <h3>{stress.low_recovery_days}</h3>
              </article>
              <article>
                <p className="stat-label">Low-mood days</p>
                <h3>{stress.low_mood_days}</h3>
              </article>
            </div>
          </>
        )}
      </article>
    </section>
  );
}
