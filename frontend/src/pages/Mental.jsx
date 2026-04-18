export default function Mental() {
  return (
    <section className="dashboard-panel">
      <h2>Mental Wellness</h2>
      <p className="muted">
        Track mood trends, journal entries, and breathing exercises.
      </p>
      <div className="panel-grid">
        <article className="panel-card">
          <h3>Sentiment Trend</h3>
          <p>Weekly sentiment +0.22, mood average 3.6.</p>
          <div className="chip-row">
            <span>Stress signal: normal</span>
            <span>Streak: 5 days</span>
          </div>
        </article>
        <article className="panel-card">
          <h3>Breathing Session</h3>
          <p>Box breathing: 4-4-4 cycle ready to start.</p>
          <div className="breath-ring">
            <span></span>
          </div>
        </article>
      </div>
    </section>
  );
}
