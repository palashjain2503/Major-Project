import { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";

<<<<<<< Updated upstream
import { getUserId } from "../lib/userId.js";
=======
import { getUserId, DEMO_USER_ID } from "../lib/userId.js";
>>>>>>> Stashed changes

const navItems = [
  { to: "/dashboard/sleep", label: "Sleep" },
  { to: "/dashboard/circadian", label: "Circadian" },
  { to: "/dashboard/fitness", label: "Fitness" },
  { to: "/dashboard/mental", label: "Mental Wellness" },
  { to: "/dashboard/insights", label: "Insights" }
];

export default function DashboardLayout() {
  const [isCollapsed, setIsCollapsed] = useState(false);
  const [summary, setSummary] = useState({
    efficiency: null,
    recovery: null,
    rmssd: null,
    moodScore: null,
    sentiment: null
  });
  const navigate = useNavigate();
  const userId = getUserId();

  const loadSummary = useCallback(async () => {
    try {
      const [sleepRes, fitnessRes, moodRes] = await Promise.all([
        fetch(`/api/sleep/sessions?user_id=${userId}&limit=1`),
        fetch(`/api/fitness/workouts?user_id=${userId}&limit=1`),
        fetch(`/api/mental/moods?user_id=${userId}&limit=1`)
      ]);
      const [sleepData, fitnessData, moodData] = await Promise.all([
        sleepRes.ok ? sleepRes.json() : [],
        fitnessRes.ok ? fitnessRes.json() : [],
        moodRes.ok ? moodRes.json() : []
      ]);
      let sleep = sleepData[0];
      let fitness = fitnessData[0];
      let mood = moodData[0];

      // Fallback: if the user has no personal logs, try to show a recent demo
      if (!sleep) {
        try {
<<<<<<< Updated upstream
          const fallback = await fetch(`/api/sleep/sessions?limit=1`);
=======
          const fallback = await fetch(`/api/sleep/sessions?user_id=${DEMO_USER_ID}&limit=1`);
>>>>>>> Stashed changes
          const fallbackData = fallback.ok ? await fallback.json() : [];
          sleep = fallbackData[0];
        } catch {}
      }
      if (!fitness) {
        try {
<<<<<<< Updated upstream
          const fallback = await fetch(`/api/fitness/workouts?limit=1`);
=======
          const fallback = await fetch(`/api/fitness/workouts?user_id=${DEMO_USER_ID}&limit=1`);
>>>>>>> Stashed changes
          const fallbackData = fallback.ok ? await fallback.json() : [];
          fitness = fallbackData[0];
        } catch {}
      }
      if (!mood) {
        try {
<<<<<<< Updated upstream
          const fallback = await fetch(`/api/mental/moods?limit=1`);
=======
          const fallback = await fetch(`/api/mental/moods?user_id=${DEMO_USER_ID}&limit=1`);
>>>>>>> Stashed changes
          const fallbackData = fallback.ok ? await fallback.json() : [];
          mood = fallbackData[0];
        } catch {}
      }
      setSummary({
        efficiency: sleep?.metrics?.efficiency ?? null,
        recovery: fitness?.hrv?.recovery_score ?? null,
        rmssd: fitness?.hrv?.rmssd ?? null,
        moodScore: mood?.mood_score ?? null,
        sentiment: mood?.sentiment_score ?? null
      });
    } catch {
      // Leave defaults (dashes) if the backend/db isn't reachable yet.
    }
  }, [userId]);

  useEffect(() => {
    loadSummary();
    const handler = () => loadSummary();
    window.addEventListener("dashboard-data-updated", handler);
    return () => window.removeEventListener("dashboard-data-updated", handler);
  }, [loadSummary]);

  return (
    <div className={`dashboard-shell${isCollapsed ? " collapsed" : ""}`}>
      <aside className="sidebar">
        <div className="sidebar-header">
          <p className="eyebrow">Dashboard</p>
          <button
            className="ghost icon-button"
            type="button"
            onClick={() => setIsCollapsed((value) => !value)}
          >
            {isCollapsed ? "Expand" : "Collapse"}
          </button>
        </div>
        <nav className="sidebar-nav">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `sidebar-link${isActive ? " sidebar-link-active" : ""}`
              }
            >
              <span className="link-dot"></span>
              <span className="link-label">{item.label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-footer">
          <p className="muted">Sleep + Fitness + Mind</p>
          {import.meta.env && import.meta.env.DEV && (
            <button
              className="ghost"
              type="button"
              onClick={async () => {
                if (!window.confirm("Clear all demo history? This will delete all demo data.")) return;
                try {
                  const res = await fetch("/api/debug/clear-all", { method: "POST" });
                  if (!res.ok) throw new Error("Failed to clear demo data");
                  // refresh summary after clearing
                  await loadSummary();
                  window.alert("Demo history cleared.");
                } catch (err) {
                  window.alert(err.message || "Could not clear demo data.");
                }
              }}
            >
              Clear history
            </button>
          )}
        </div>
      </aside>

      <div className="dashboard">
        <header className="dashboard-header">
          <div>
            <p className="eyebrow">Unified Dashboard</p>
            <h1>Today at a glance</h1>
          </div>
          <div className="dashboard-actions">
<<<<<<< Updated upstream
            <button className="primary">Generate weekly report</button>
=======
            <button className="primary" type="button" disabled title="Coming soon">
              Generate weekly report
            </button>
>>>>>>> Stashed changes
            {import.meta.env && import.meta.env.DEV && (
              <button
                className="ghost"
                type="button"
                onClick={async () => {
                  if (!window.confirm("Clear all demo history? This will delete all demo data.")) return;
                  try {
                    const res = await fetch("/api/debug/clear-all", { method: "POST" });
                    if (!res.ok) throw new Error("Failed to clear demo data");
                    await loadSummary();
                    window.alert("Demo history cleared.");
                  } catch (err) {
                    window.alert(err.message || "Could not clear demo data.");
                  }
                }}
              >
                Clear history
              </button>
            )}
          </div>
        </header>
        <section className="dashboard-metrics">
          <article>
            <p className="stat-label">Sleep efficiency</p>
            <h3>{summary.efficiency != null ? `${summary.efficiency}%` : "-"}</h3>
            <p className="stat-foot">Latest logged session</p>
          </article>
          <article>
            <p className="stat-label">HRV recovery</p>
            <h3>{summary.recovery ?? "-"}</h3>
            <p className="stat-foot">
              {summary.rmssd != null ? `RMSSD ${summary.rmssd}ms` : "No workout logged"}
            </p>
          </article>
          <article>
            <p className="stat-label">Mood balance</p>
            <h3>{summary.moodScore ?? "-"}</h3>
            <p className="stat-foot">
              {summary.sentiment != null
                ? `Sentiment ${summary.sentiment >= 0 ? "+" : ""}${summary.sentiment.toFixed(2)}`
                : "No mood logged"}
            </p>
          </article>
        </section>
        <section className="dashboard-strip">
          <div>
            <h4>Next best action</h4>
            <p>Schedule a 20-minute recovery workout after a low deep-sleep night.</p>
          </div>
          <button className="ghost" onClick={() => navigate("/dashboard/insights")}>
            View insights
          </button>
        </section>
        <main className="dashboard-body">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
