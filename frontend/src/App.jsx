import { useEffect, useState } from "react";
import { useApi } from "./api.js";
import { Load } from "./components.jsx";
import Jobs from "./Jobs.jsx";
import { Dashboard, Insights, Locations, Salaries, Skills } from "./Analytics.jsx";

const PAGES = {
  dashboard: "Dashboard",
  jobs: "Job Seeker",
  skills: "Skills",
  salary: "Salary & Location",
  insights: "Market Insights",
};

export const EMPTY_JOB_FILTERS = {
  search: "",
  role: "",
  skill: "",
  company: "",
  source: "",
  city: "",
  experience: "",
  work_mode: "",
  job_type: "",
  min_salary: "",
  max_salary: "",
  ordering: "newest",
};

export default function App() {
  const [hash, setHash] = useState(location.hash.slice(1));
  const [market, setMarket] = useState({ role: "", city: "" });
  const [jobFilters, setJobFilters] = useState(EMPTY_JOB_FILTERS);
  const [jobPage, setJobPage] = useState(1);
  const [theme, setTheme] = useState(() => localStorage.getItem("jp-theme") || "");

  useEffect(() => {
    if (theme) document.documentElement.setAttribute("data-theme", theme);
    else document.documentElement.removeAttribute("data-theme");
    if (theme) localStorage.setItem("jp-theme", theme);
    else localStorage.removeItem("jp-theme");
  }, [theme]);

  useEffect(() => {
    const update = () => setHash(location.hash.slice(1));
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  }, []);

  const toggleTheme = () => {
    const prefersDark = window.matchMedia?.("(prefers-color-scheme: dark)").matches;
    const isDark = theme ? theme === "dark" : prefersDark;
    setTheme(isDark ? "light" : "dark");
  };

  const openJobs = (patch = {}) => {
    setJobFilters({ ...EMPTY_JOB_FILTERS, ...patch });
    setJobPage(1);
    location.hash = "jobs";
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const onPickSkill = (skill) => openJobs({ skill });
  const onPickCity = (city) => openJobs({ city: city === "Unknown" ? "__unknown__" : city });
  const onPickCompany = (company) => openJobs({ company });
  const onPickSource = (source) => openJobs({ source });

  const jobId = hash.match(/^job-(\d+)$/)?.[1];
  const page = jobId ? "jobs" : PAGES[hash] ? hash : "dashboard";
  const summary = useApi("/analytics/summary/");
  const isMarketPage = page !== "jobs";

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand-row">
            <a href="#dashboard" className="brand">
              <span className="brand-mark" aria-hidden="true">
                <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M3 13h4l3-7 4 12 3-5h4" />
                </svg>
              </span>
              <span className="brand-text">
                <h1>JobPulse</h1>
                <p>Live job discovery &amp; hiring market intelligence</p>
              </span>
            </a>

            <div className="header-actions">
              {summary.data && (
                <span className="live-pill" title="Total live listings across all connected sources">
                  <span className="live-dot" aria-hidden="true" />
                  {summary.data.total_listings.toLocaleString("en-IN")} live jobs
                </span>
              )}
              <button
                className="icon-btn"
                onClick={toggleTheme}
                aria-label="Toggle color theme"
                title="Switch light / dark theme"
              >
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                </svg>
              </button>
            </div>
          </div>

          <nav className="nav-tabs" aria-label="Main navigation">
            {Object.entries(PAGES).map(([id, name]) => (
              <a key={id} href={`#${id}`} aria-current={page === id ? "page" : undefined}>
                {name}
              </a>
            ))}
          </nav>
        </div>
      </header>

      <main className="container">
        {isMarketPage && (
          <div className="page-head">
            <div>
              <h2>{PAGES[page]}</h2>
              <p>
                {page === "dashboard" && "Real-time snapshot across Indian cities and India-eligible remote roles."}
                {page === "skills" && "Click any technology to inspect matching open roles across India."}
                {page === "salary" && "Transparent INR salary benchmarks and city-wise hiring volume in India."}
                {page === "insights" && "Key patterns and company representation across Indian job listings."}
              </p>
            </div>
            {summary.data?.last_successful_collection && (
              <span className="meta-stamp">
                Updated {new Date(summary.data.last_successful_collection).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}
              </span>
            )}
          </div>
        )}

        {isMarketPage && (
          <div className="panel" style={{ padding: "14px 18px" }}>
            <div className="filter-row">
              <label className="field">
                Filter by role
                <input
                  value={market.role}
                  placeholder="e.g. Software Engineer, Data Analyst"
                  onChange={(e) => setMarket({ ...market, role: e.target.value })}
                />
              </label>
              <label className="field">
                Filter by city
                <input
                  value={market.city}
                  placeholder="e.g. Bengaluru, Pune, Remote"
                  onChange={(e) => setMarket({ ...market, city: e.target.value })}
                />
              </label>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn" onClick={() => setMarket({ role: "", city: "" })}>
                  Clear
                </button>
                <button className="btn btn-primary" onClick={() => openJobs({ role: market.role, city: market.city })}>
                  Browse matching jobs →
                </button>
              </div>
            </div>
          </div>
        )}

        {page === "dashboard" && (
          <Dashboard
            filters={market}
            onPickSkill={onPickSkill}
            onPickCity={onPickCity}
            onPickSource={onPickSource}
            onOpenAll={() => openJobs({})}
          />
        )}
        {page === "jobs" && (
          <Jobs
            jobId={jobId}
            filters={jobFilters}
            setFilters={setJobFilters}
            page={jobPage}
            setPage={setJobPage}
            sources={summary.data?.sources || []}
            onPickSkill={onPickSkill}
            onPickCompany={onPickCompany}
          />
        )}
        {page === "skills" && <Skills filters={market} onPickSkill={onPickSkill} />}
        {page === "salary" && (
          <>
            <Salaries filters={market} onPickCity={onPickCity} />
            <Locations filters={market} onPickCity={onPickCity} />
          </>
        )}
        {page === "insights" && (
          <Insights
            filters={market}
            onPickSkill={onPickSkill}
            onPickCity={onPickCity}
            onPickCompany={onPickCompany}
          />
        )}
      </main>

      <footer className="site-footer">
        <div className="footer-inner">
          <strong style={{ fontSize: "0.9rem" }}>Data Sources &amp; Attribution</strong>
          <Load state={summary}>
            {(d) =>
              d.datasets.length === 0 ? (
                <p className="note">No datasets imported yet.</p>
              ) : (
                <div className="source-grid">
                  {d.datasets.map((s) => (
                    <div key={s.id} className="source-card">
                      <strong>{s.source_name}</strong>
                      <div>{s.coverage}</div>
                      <div>Collected {s.collection_date} · {s.licence}</div>
                    </div>
                  ))}
                </div>
              )
            }
          </Load>
          <p className="note">
            JobPulse aggregates publicly listed openings and always links back to the original source for applications.
            Salary benchmarks include only listings with explicit annual/monthly INR ranges (minimum 5 records per group).
            Verify availability directly at the original listing before applying.
          </p>
        </div>
      </footer>
    </>
  );
}
