import { Link } from "react-router-dom";

const features = [
  {
    title: "Pillar 1: Sleep Intelligence",
    text:
      "EDF upload, CNN stage classification, hypnogram, raw EEG viewer, and clinical PDF export."
  },
  {
    title: "Pillar 2: Fitness Analytics",
    text:
      "Workout logging, HRV metrics (RMSSD/SDNN), recovery score, and activity classification."
  },
  {
    title: "Pillar 3: Mental Wellness",
    text:
      "Mood journaling, NLP sentiment scoring, stress pattern alerts, and guided breathing."
  }
];

const insights = [
  "Cross-pillar correlations and trend analytics",
  "Unified dashboard with explainable insights",
  "Weekly AI report with recommendations"
];

export default function Landing() {
  return (
    <div className="page">
      <header className="hero">
        <div className="hero-content">
          <p className="eyebrow">Major Project</p>
          <div className="hero-badges">
            <span>Research-grade</span>
            <span>Explainable AI</span>
            <span>Clinician-ready exports</span>
          </div>
          <h1>Human Performance Intelligence Platform</h1>
          <p className="lead">
            A unified system that connects sleep staging, fitness recovery, and
            mental wellness to produce actionable, explainable insights.
          </p>
          <div className="hero-actions">
            <Link className="primary" to="/dashboard">
              Open Dashboard
            </Link>
            <Link className="ghost" to="/dashboard/insights">
              View Research Notes
            </Link>
          </div>
          <div className="hero-stats">
            <div>
              <p className="stat-label">Sleep coverage</p>
              <h3>94%</h3>
              <p className="stat-foot">Nightly classifier confidence</p>
            </div>
            <div>
              <p className="stat-label">Recovery lift</p>
              <h3>+18</h3>
              <p className="stat-foot">HRV-based readiness score</p>
            </div>
            <div>
              <p className="stat-label">Mood stability</p>
              <h3>3.7</h3>
              <p className="stat-foot">7-day rolling average</p>
            </div>
          </div>
        </div>
        <div className="hero-panel">
          <div className="panel-card">
            <h3>Weekly Signal</h3>
            <p>Deep sleep +14%, recovery +8, mood steady.</p>
            <div className="signal-bar">
              <span style={{ width: "72%" }}></span>
            </div>
            <p className="panel-foot">Updated 6 mins ago</p>
          </div>
          <div className="panel-card">
            <h3>Correlation Explorer</h3>
            <p>Deep sleep % vs HRV recovery</p>
            <div className="signal-grid"></div>
            <div className="sparkline">
              <span style={{ height: "45%" }}></span>
              <span style={{ height: "70%" }}></span>
              <span style={{ height: "55%" }}></span>
              <span style={{ height: "85%" }}></span>
              <span style={{ height: "62%" }}></span>
            </div>
          </div>
        </div>
      </header>

      <section className="section">
        <div className="section-head">
          <h2>The three pillars</h2>
          <p>Each pillar is deep on its own, but stronger together.</p>
        </div>
        <div className="card-grid">
          {features.map((item) => (
            <article className="card" key={item.title}>
              <h3>{item.title}</h3>
              <p>{item.text}</p>
              <div className="card-meta">
                <span>Clinical signals</span>
                <span>Model insights</span>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="section dark">
        <div className="section-head">
          <h2>Cross-pillar intelligence</h2>
          <p>
            Real-time correlations, personalized weekly reports, and model
            explainability built into every view.
          </p>
        </div>
        <div className="insight-list">
          {insights.map((text) => (
            <div className="insight" key={text}>
              <span className="dot"></span>
              <p>{text}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="section">
        <div className="cta">
          <div>
            <h2>Ready to build the research demo?</h2>
            <p>
              Start with the data pipelines, then light up the UI as models come
              online.
            </p>
          </div>
          <div className="cta-actions">
            <Link className="primary" to="/dashboard">
              Start development
            </Link>
            <Link className="ghost" to="/dashboard/sleep">
              Review sleep pipeline
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
