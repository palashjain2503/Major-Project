export default function Sleep() {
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
          <input id="eeg-upload" type="file" accept=".edf" />
          <button className="primary" type="button">
            Analyze EEG
          </button>
        </div>
      </div>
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
