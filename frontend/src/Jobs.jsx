import { useEffect, useState } from "react";
import { useApi } from "./api.js";
import { CompanyAvatar, Load, SourceBadge, money, relativeDate } from "./components.jsx";
import { EMPTY_JOB_FILTERS } from "./App.jsx";

const PAGE_SIZE = 10;

function salaryText(job) {
  if (job.salary_min_inr != null || job.salary_max_inr != null) {
    if (job.salary_min_inr != null && job.salary_max_inr != null) {
      return `${money(job.salary_min_inr)} – ${money(job.salary_max_inr)} / yr`;
    }
    return `${money(job.salary_min_inr ?? job.salary_max_inr)} / yr`;
  }
  return job.original_salary || "";
}

function experienceText(job) {
  if (job.experience_min_years == null && job.experience_max_years == null) return "";
  return `${job.experience_min_years ?? 0}–${job.experience_max_years ?? "+"} yrs`;
}

function Card({ job, onPickSkill, onPickCompany, onPickCity }) {
  const sal = salaryText(job);
  const exp = experienceText(job);
  const loc = [job.city || "Location flexible", job.country && job.country !== "Global" && job.city !== job.country ? job.country : ""].filter(Boolean).join(", ");
  return (
    <article className="job-card">
      <div className="job-card-top">
        <CompanyAvatar name={job.company} logo={job.company_logo} />
        <div className="job-head">
          <div className="job-title-row">
            <h3 className="job-title">
              <a href={`#job-${job.id}`}>{job.title}</a>
            </h3>
            <SourceBadge source={job.source_name} />
          </div>
          <p className="job-company-line">
            {job.company ? (
              <button className="link-btn" onClick={() => onPickCompany?.(job.company)}>{job.company}</button>
            ) : (
              <span>Company not listed</span>
            )}
            <span>·</span>
            <button className="link-btn" style={{ color: "var(--ink-muted)", fontWeight: 500 }} onClick={() => onPickCity?.(job.city || "")}>
              {loc}
            </button>
            {job.company_website && (
              <>
                <span>·</span>
                <a href={job.company_website} target="_blank" rel="noopener noreferrer">Website</a>
              </>
            )}
          </p>
        </div>
      </div>

      <div className="job-meta-pills">
        {sal && <span className="meta-pill salary">{sal}</span>}
        {job.work_mode && job.work_mode !== "Unknown" && <span className="meta-pill">{job.work_mode}</span>}
        {job.job_type && <span className="meta-pill">{job.job_type}</span>}
        {exp && <span className="meta-pill">{exp}</span>}
        <span className="meta-pill">{relativeDate(job.posted_date)}</span>
      </div>

      {job.skills?.length > 0 && (
        <div className="chips" role="group" aria-label="Skills">
          {job.skills.slice(0, 10).map((s) => (
            <button key={s} className="chip" onClick={() => onPickSkill?.(s)}>{s}</button>
          ))}
        </div>
      )}

      <div className="job-footer">
        <span className="note" style={{ margin: 0 }}>
          {job.posted_date ? `Posted ${job.posted_date}` : `Collected ${job.collected_at.slice(0, 10)}`}
        </span>
        <div className="job-actions">
          <a className="btn" href={`#job-${job.id}`}>Details</a>
          {job.source_url && (
            <a className="btn btn-primary" href={job.source_url} target="_blank" rel="noopener noreferrer">
              View original ↗
            </a>
          )}
        </div>
      </div>
    </article>
  );
}

function Detail({ id, onPickSkill, onPickCompany }) {
  const state = useApi(`/jobs/${id}/`);
  return (
    <>
      <div style={{ marginBottom: 14 }}>
        <a href="#jobs" className="btn">← Back to job listings</a>
      </div>
      <Load state={state}>
        {(job) => {
          const sal = salaryText(job) || "Not disclosed";
          const exp = experienceText(job) || "Not specified";
          return (
            <div className="detail-grid">
              <section className="panel">
                <div className="job-card-top" style={{ marginBottom: 18 }}>
                  <CompanyAvatar name={job.company} logo={job.company_logo} />
                  <div className="job-head">
                    <div className="job-title-row">
                      <h2 style={{ margin: 0, fontSize: "1.45rem", letterSpacing: "-0.02em" }}>{job.title}</h2>
                      <SourceBadge source={job.source_name} />
                    </div>
                    <p className="job-company-line" style={{ fontSize: "0.95rem" }}>
                      {job.company ? (
                        <button className="link-btn" onClick={() => onPickCompany?.(job.company)}>{job.company}</button>
                      ) : (
                        <span>Company not listed</span>
                      )}
                      <span>·</span>
                      <span>{[job.city, job.state, job.country].filter(Boolean).join(", ") || "Location flexible"}</span>
                    </p>
                  </div>
                </div>

                {job.skills?.length > 0 && (
                  <div className="chips" style={{ marginBottom: 18 }}>
                    {job.skills.map((s) => (
                      <button key={s} className="chip" onClick={() => onPickSkill?.(s)}>{s}</button>
                    ))}
                  </div>
                )}

                <h3 style={{ margin: "12px 0 10px", fontSize: "1.05rem" }}>Job Description</h3>
                <div className="detail-description">
                  {job.description || "No full description provided. Open the original listing for complete details."}
                </div>

                {job.company_about && (
                  <>
                    <h3 style={{ margin: "22px 0 8px", fontSize: "1.05rem" }}>About {job.company}</h3>
                    <p className="detail-description" style={{ margin: 0 }}>{job.company_about}</p>
                  </>
                )}
              </section>

              <aside className="panel detail-sidebar">
                <h3 style={{ margin: "0 0 12px", fontSize: "1rem" }}>Listing snapshot</h3>
                <dl className="kv-list">
                  <div><dt>Salary</dt><dd>{sal}</dd></div>
                  <div><dt>Experience</dt><dd>{exp}</dd></div>
                  <div><dt>Job type</dt><dd>{job.job_type || "Not specified"}</dd></div>
                  <div><dt>Work mode</dt><dd>{job.work_mode || "Unknown"}</dd></div>
                  <div><dt>Posted</dt><dd>{job.posted_date || "Unknown"}</dd></div>
                  <div><dt>Source</dt><dd>{job.source_name}</dd></div>
                </dl>

                <div style={{ display: "grid", gap: 8, marginTop: 18 }}>
                  {job.source_url && (
                    <a className="btn btn-primary" href={job.source_url} target="_blank" rel="noopener noreferrer">
                      Open original listing ↗
                    </a>
                  )}
                  {job.company_website && (
                    <a className="btn" href={job.company_website} target="_blank" rel="noopener noreferrer">
                      Company website ↗
                    </a>
                  )}
                  {job.company_url && (
                    <a className="btn" href={job.company_url} target="_blank" rel="noopener noreferrer">
                      Company profile ↗
                    </a>
                  )}
                </div>

                <p className="note" style={{ marginTop: 14 }}>
                  Confirm availability on the original source before applying. JobPulse does not accept applications.
                </p>
              </aside>
            </div>
          );
        }}
      </Load>
    </>
  );
}

const FILTER_LABELS = {
  search: "Search",
  skill: "Skill",
  role: "Role",
  company: "Company",
  source: "Source",
  city: "City",
  work_mode: "Mode",
  job_type: "Type",
  experience: "Exp (yrs)",
  min_salary: "Min INR",
  max_salary: "Max INR",
};

export default function Jobs({ jobId, filters, setFilters, page, setPage, sources, onPickSkill, onPickCompany }) {
  const [draft, setDraft] = useState(filters);
  const [showAdvanced, setShowAdvanced] = useState(false);

  const state = useApi("/jobs/", { ...filters, page });
  // Fetch all Indian cities (up to 50) for quick-pick chips and city search autocomplete.
  const topCities = useApi("/analytics/locations/", { limit: 50 });
  const topSkills = useApi("/analytics/skills/", { city: filters.city, source: filters.source });

  useEffect(() => {
    setDraft(filters);
  }, [filters]);

  useEffect(() => {
    const timer = setTimeout(() => {
      if (JSON.stringify(draft) !== JSON.stringify(filters)) {
        setFilters(draft);
        setPage(1);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [draft]);

  if (jobId) {
    return <Detail id={jobId} onPickSkill={onPickSkill} onPickCompany={onPickCompany} />;
  }

  const applyImmediate = (patch) => {
    const updated = { ...draft, ...patch };
    setDraft(updated);
    setFilters(updated);
    setPage(1);
  };

  const toggleSkill = (skill) => {
    const next = filters.skill.toLowerCase() === skill.toLowerCase() ? "" : skill;
    applyImmediate({ skill: next });
  };

  const toggleCity = (city) => {
    const val = city === "Unknown" ? "__unknown__" : city;
    const next = filters.city.toLowerCase() === val.toLowerCase() ? "" : val;
    // Clear skill when jumping to a city so users immediately see ALL jobs in that city.
    applyImmediate({ city: next, skill: "" });
  };

  const clearAll = () => {
    setDraft(EMPTY_JOB_FILTERS);
    setFilters(EMPTY_JOB_FILTERS);
    setPage(1);
  };

  const activeEntries = Object.entries(filters).filter(([k, v]) => k !== "ordering" && v !== "");
  const select = (name, label, options) => (
    <label className="field">
      {label}
      <select value={draft[name]} onChange={(e) => applyImmediate({ [name]: e.target.value })}>
        <option value="">Any</option>
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </label>
  );

  return (
    <>
      <div className="page-head">
        <div>
          <h2>Find jobs</h2>
          <p>Browse live openings by city, technology, company, or source — click any chip for instant results.</p>
        </div>
      </div>

      <section className="panel">
        <div className="search-toolbar">
          <label className="field">
            Search title, company, or keyword
            <input
              value={draft.search}
              placeholder="e.g. Python, Backend, Data Analyst…"
              onChange={(e) => setDraft({ ...draft, search: e.target.value })}
            />
          </label>
          <label className="field">
            Search by city (India)
            <input
              list="indian-city-options"
              value={draft.city === "__unknown__" ? "" : draft.city}
              placeholder="e.g. Bengaluru, Pune, Mumbai…"
              onChange={(e) => setDraft({ ...draft, city: e.target.value })}
            />
            <datalist id="indian-city-options">
              {(topCities.data?.results || [])
                .filter((r) => r.city && r.city !== "Unknown")
                .map((r) => (
                  <option key={r.city} value={r.city}>{r.city} ({r.count})</option>
                ))}
            </datalist>
          </label>
          <label className="field">
            Source
            <select value={draft.source} onChange={(e) => applyImmediate({ source: e.target.value })}>
              <option value="">All sources</option>
              {(sources || []).map((s) => (
                <option key={s.name} value={s.name}>{s.name} ({s.count})</option>
              ))}
            </select>
          </label>
          <label className="field">
            Sort by
            <select value={draft.ordering || "newest"} onChange={(e) => applyImmediate({ ordering: e.target.value })}>
              <option value="newest">Newest first</option>
              <option value="salary_high">Highest INR salary</option>
              <option value="company">Company A–Z</option>
            </select>
          </label>
          <button className="btn" onClick={() => setShowAdvanced((v) => !v)}>
            {showAdvanced ? "Hide filters" : "More filters"}
          </button>
        </div>

        {topCities.data?.results?.length > 0 && (
          <div className="chip-group">
            <div className="chip-group-label">
              <span>Browse by city / location (shows all roles)</span>
              {filters.city && (
                <button className="link-btn" onClick={() => applyImmediate({ city: "" })}>Clear city</button>
              )}
            </div>
            <div className="chips" role="group" aria-label="Browse jobs by city">
              {topCities.data.results.slice(0, 12).map((r) => {
                const target = r.city === "Unknown" ? "__unknown__" : r.city;
                const active = filters.city.toLowerCase() === target.toLowerCase();
                return (
                  <button
                    key={r.city}
                    className={`chip${active ? " active" : ""}`}
                    aria-pressed={active}
                    onClick={() => toggleCity(r.city)}
                  >
                    {r.city} <span className="chip-count">{r.count}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {topSkills.data?.results?.length > 0 && (
          <div className="chip-group">
            <div className="chip-group-label">
              <span>
                Browse by technology
                {filters.city && filters.city !== "__unknown__" ? ` in ${filters.city}` : ""}
              </span>
              {filters.skill && (
                <button className="link-btn" onClick={() => applyImmediate({ skill: "" })}>Clear skill</button>
              )}
            </div>
            <div className="chips" role="group" aria-label="Browse jobs by technology">
              {topSkills.data.results.slice(0, 16).map((r) => {
                const active = filters.skill.toLowerCase() === r.skill.toLowerCase();
                return (
                  <button
                    key={r.skill}
                    className={`chip${active ? " active" : ""}`}
                    aria-pressed={active}
                    onClick={() => toggleSkill(r.skill)}
                  >
                    {r.skill} <span className="chip-count">{r.count}</span>
                  </button>
                );
              })}
            </div>
          </div>
        )}

        {showAdvanced && (
          <div className="advanced-drawer">
            <div className="filter-row">
              <label className="field">
                Role title
                <input value={draft.role} placeholder="e.g. Engineer" onChange={(e) => setDraft({ ...draft, role: e.target.value })} />
              </label>
              <label className="field">
                Skill / technology
                <input value={draft.skill} placeholder="e.g. Python" onChange={(e) => setDraft({ ...draft, skill: e.target.value })} />
              </label>
              <label className="field">
                Company
                <input value={draft.company} placeholder="e.g. Genpact" onChange={(e) => setDraft({ ...draft, company: e.target.value })} />
              </label>
              <label className="field">
                Your experience (years)
                <input type="number" min="0" value={draft.experience} onChange={(e) => setDraft({ ...draft, experience: e.target.value })} />
              </label>
              {select("work_mode", "Work mode", ["Remote", "Hybrid", "Onsite", "Unknown"])}
              {select("job_type", "Job type", ["Full-time", "Internship", "Contract", "Other"])}
              <label className="field">
                Min salary (₹ / year)
                <input type="number" min="0" value={draft.min_salary} onChange={(e) => setDraft({ ...draft, min_salary: e.target.value })} />
              </label>
              <label className="field">
                Max salary (₹ / year)
                <input type="number" min="0" value={draft.max_salary} onChange={(e) => setDraft({ ...draft, max_salary: e.target.value })} />
              </label>
            </div>
          </div>
        )}
      </section>

      {activeEntries.length > 0 && (
        <div className="active-filters" aria-label="Active filters">
          {activeEntries.map(([k, v]) => (
            <button
              key={k}
              className="chip-remove"
              onClick={() => applyImmediate({ [k]: "" })}
              title={`Remove ${FILTER_LABELS[k] || k} filter`}
            >
              {FILTER_LABELS[k] || k}: {v === "__unknown__" ? "Unknown" : v} ×
            </button>
          ))}
          <button className="btn btn-ghost" onClick={clearAll}>Clear all</button>
        </div>
      )}

      <Load state={state}>
        {(d) => {
          const totalPages = Math.max(1, Math.ceil(d.count / PAGE_SIZE));
          const start = d.count === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
          const end = Math.min(d.count, page * PAGE_SIZE);
          return (
            <>
              <div className="results-bar">
                <span aria-live="polite">
                  <strong>{d.count.toLocaleString("en-IN")}</strong> matching listings
                  {d.count > 0 && ` · Showing ${start}–${end}`}
                </span>
                <span>Page {page} of {totalPages}</span>
              </div>

              {d.count === 0 ? (
                <div className="empty-state">
                  <p style={{ margin: "0 0 12px", fontWeight: 600 }}>No listings match these filters.</p>
                  <button className="btn btn-primary" onClick={clearAll}>Reset all filters</button>
                </div>
              ) : (
                d.results.map((job) => (
                  <Card
                    key={job.id}
                    job={job}
                    onPickSkill={toggleSkill}
                    onPickCompany={(c) => applyImmediate({ company: c })}
                    onPickCity={(c) => toggleCity(c)}
                  />
                ))
              )}

              {d.count > 0 && (
                <div className="pagination">
                  <button className="btn" disabled={!d.previous} onClick={() => { setPage(page - 1); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                    ← Previous
                  </button>
                  <span className="note" style={{ margin: 0 }}>
                    Page {page} of {totalPages}
                  </span>
                  <button className="btn" disabled={!d.next} onClick={() => { setPage(page + 1); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                    Next →
                  </button>
                </div>
              )}
            </>
          );
        }}
      </Load>
    </>
  );
}
