export default function Fitness() {
  return (
    <section className="dashboard-panel">
      <h2>Fitness Analytics</h2>
      <p className="muted">
        Log workouts, compute HRV metrics, and track recovery readiness.
      </p>
      <div className="panel-grid">
        <article className="panel-card">
          <h3>Recovery Score</h3>
          <p>RMSSD 46ms, SDNN 58ms, Recovery 62.</p>
          <div className="chip-row">
            <span>Trend +6</span>
            <span>Sleep link strong</span>
          </div>
        </article>
        <article className="panel-card">
          <h3>Activity Classifier</h3>
          <p>Latest session: running, 42 minutes.</p>
          <div className="mini-bars">
            <span style={{ height: "40%" }}></span>
            <span style={{ height: "65%" }}></span>
            <span style={{ height: "80%" }}></span>
            <span style={{ height: "55%" }}></span>
          </div>
        </article>
      </div>
    </section>
  );
}
