import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";

const navItems = [
  { to: "/dashboard/sleep", label: "Sleep" },
  { to: "/dashboard/circadian", label: "Circadian" },
  { to: "/dashboard/fitness", label: "Fitness" },
  { to: "/dashboard/mental", label: "Mental Wellness" }
];

export default function DashboardLayout() {
  const [isCollapsed, setIsCollapsed] = useState(false);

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
        </div>
      </aside>

      <div className="dashboard">
        <header className="dashboard-header">
          <div>
            <p className="eyebrow">Unified Dashboard</p>
            <h1>Today at a glance</h1>
          </div>
          <div className="dashboard-actions">
            <button className="primary">Generate weekly report</button>
          </div>
        </header>
        <section className="dashboard-metrics">
          <article>
            <p className="stat-label">Sleep efficiency</p>
            <h3>86%</h3>
            <p className="stat-foot">+4% vs last week</p>
          </article>
          <article>
            <p className="stat-label">HRV recovery</p>
            <h3>62</h3>
            <p className="stat-foot">RMSSD 46ms</p>
          </article>
          <article>
            <p className="stat-label">Mood balance</p>
            <h3>3.6</h3>
            <p className="stat-foot">Sentiment +0.18</p>
          </article>
        </section>
        <section className="dashboard-strip">
          <div>
            <h4>Next best action</h4>
            <p>Schedule a 20-minute recovery workout after a low deep-sleep night.</p>
          </div>
          <button className="ghost">View insights</button>
        </section>
        <main className="dashboard-body">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
