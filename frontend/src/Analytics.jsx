import { useApi } from "./api.js";
import { Chart, Load, money } from "./components.jsx";

export function Dashboard({ filters, onPickSkill, onPickCity, onPickSource, onOpenAll }) {
  const summary = useApi("/analytics/summary/", filters);
  return (
    <>
      <Load state={summary}>
        {(d) => (
          <>
            <div className="stats-grid">
              <button className="stat-card clickable" onClick={onOpenAll}>
                <div className="stat-label">Live Listings</div>
                <div className="stat-value">{d.total_listings.toLocaleString("en-IN")}</div>
                <div className="stat-sub">Across {d.sources?.length || d.datasets?.length || 0} sources · click to browse</div>
              </button>

              <div className="stat-card">
                <div className="stat-label">Companies</div>
                <div className="stat-value">{d.companies_represented.toLocaleString("en-IN")}</div>
                <div className="stat-sub">Unique hiring organizations</div>
              </div>

              <button className="stat-card clickable" onClick={() => onPickCity?.("Remote")}>
                <div className="stat-label">Remote Friendly</div>
                <div className="stat-value">{(d.remote_listings ?? 0).toLocaleString("en-IN")}</div>
                <div className="stat-sub">{d.cities_represented} locations · click for remote</div>
              </button>

              <div className="stat-card">
                <div className="stat-label">Median INR Salary</div>
                <div className="stat-value">
                  {d.median_advertised_salary_inr == null ? "—" : money(d.median_advertised_salary_inr)}
                </div>
                <div className="stat-sub">From {d.salary_records_used} INR salary listings</div>
              </div>

              <button
                className="stat-card clickable"
                disabled={!d.top_skill}
                onClick={() => d.top_skill && onPickSkill?.(d.top_skill.skill)}
              >
                <div className="stat-label">Top Skill</div>
                <div className="stat-value" style={{ fontSize: "1.4rem" }}>{d.top_skill?.skill ?? "None"}</div>
                <div className="stat-sub">
                  {d.top_skill ? `${d.top_skill.count} listings (${d.top_skill.percentage}%)` : "No skill data"}
                </div>
              </button>
            </div>

            {d.sources?.length > 1 && (
              <section className="panel" style={{ padding: "14px 18px" }}>
                <div className="chip-group" style={{ marginTop: 0 }}>
                  <div className="chip-group-label">Live listings by source</div>
                  <div className="chips">
                    {d.sources.map((s) => (
                      <button key={s.name} className="chip" onClick={() => onPickSource?.(s.name)}>
                        {s.name} <span className="chip-count">{s.count}</span>
                      </button>
                    ))}
                  </div>
                </div>
              </section>
            )}
          </>
        )}
      </Load>

      <div className="grid-2">
        <Skills filters={filters} onPickSkill={onPickSkill} compact />
        <Locations filters={filters} onPickCity={onPickCity} compact />
      </div>
    </>
  );
}

export function Skills({ filters, onPickSkill, compact = false }) {
  const state = useApi("/analytics/skills/", filters);
  return (
    <Load state={state}>
      {(d) => {
        const rows = compact ? d.results.slice(0, 12) : d.results;
        return (
          <div>
            {onPickSkill && d.results.length > 0 && !compact && (
              <section className="panel">
                <div className="panel-header">
                  <h3>Explore jobs by technology</h3>
                  <span className="panel-subtitle">Click any skill to view all matching listings</span>
                </div>
                <div className="chips" role="group" aria-label="Filter jobs by technology">
                  {d.results.map((r) => (
                    <button key={r.skill} className="chip" onClick={() => onPickSkill(r.skill)}>
                      {r.skill} <span className="chip-count">{r.count}</span>
                    </button>
                  ))}
                </div>
              </section>
            )}
            <Chart
              title="Most mentioned skills"
              subtitle={`% of ${d.records_used} matching listings · click a bar to browse`}
              rows={rows}
              label="skill"
              value="percentage"
              unit="% of listings"
              onSelect={onPickSkill ? (r) => onPickSkill(r.skill) : undefined}
            />
          </div>
        );
      }}
    </Load>
  );
}

export function Locations({ filters, onPickCity, compact = false }) {
  const state = useApi("/analytics/locations/", filters);
  return (
    <Load state={state}>
      {(d) => {
        const rows = compact ? d.results.slice(0, 12) : d.results;
        return (
          <Chart
            title="Listings by Indian city"
            subtitle="Click any city to view all listings there"
            rows={rows}
            label="city"
            onSelect={onPickCity ? (r) => onPickCity(r.city) : undefined}
          />
        );
      }}
    </Load>
  );
}

export function Salaries({ filters, onPickCity }) {
  const state = useApi("/analytics/salaries/", filters);
  return (
    <Load state={state}>
      {(d) => (
        <section className="panel">
          <div className="panel-header">
            <h3>Advertised annual INR salary benchmarks</h3>
            <span className="panel-subtitle">
              {d.records_used} of {d.records_matched} listings report comparable INR pay (min {d.minimum_sample} per group)
            </span>
          </div>
          {[["By city", d.by_city, true], ["By role", d.by_role, false]].map(([title, groups, isCity]) => (
            <div key={title} className="table-wrap" style={{ marginTop: 14 }}>
              <h4 style={{ margin: "0 0 8px", fontSize: "0.95rem" }}>{title}</h4>
              {groups.length === 0 ? (
                <p className="note">No INR salary records match these filters.</p>
              ) : (
                <table>
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Records</th>
                      <th>Median midpoint</th>
                      <th>Range (low to high)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {groups.map((g) => (
                      <tr key={g.name}>
                        <td>
                          {isCity && onPickCity && g.name !== "Unknown" ? (
                            <button className="link-btn" onClick={() => onPickCity(g.name)}>{g.name}</button>
                          ) : (
                            g.name
                          )}
                        </td>
                        <td>{g.records_used}</td>
                        <td>{g.sufficient ? money(g.median) : "Insufficient data"}</td>
                        <td>{g.sufficient ? `${money(g.lowest)} – ${money(g.highest)}` : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          ))}
        </section>
      )}
    </Load>
  );
}

export function Insights({ filters, onPickSkill, onPickCity, onPickCompany }) {
  const companies = useApi("/analytics/companies/", filters);
  const insights = useApi("/analytics/insights/", filters);
  return (
    <>
      <section className="panel">
        <div className="panel-header">
          <h3>Automated market observations</h3>
          <span className="panel-subtitle">Computed directly from matching database records</span>
        </div>
        <Load state={insights}>
          {(d) =>
            d.limitation ? (
              <p className="warn">{d.limitation}</p>
            ) : (
              <ul className="insights-list">
                {d.results.map((t) => <li key={t}>{t}</li>)}
              </ul>
            )
          }
        </Load>
      </section>

      <Salaries filters={filters} onPickCity={onPickCity} />

      <div className="grid-2">
        <Skills filters={filters} onPickSkill={onPickSkill} compact />
        <Locations filters={filters} onPickCity={onPickCity} compact />
      </div>

      <Load state={companies}>
        {(d) => (
          <Chart
            title="Top hiring companies in this dataset"
            subtitle="Click any company bar to view all its open roles"
            rows={d.results}
            label="company"
            onSelect={onPickCompany ? (r) => onPickCompany(r.company) : undefined}
          />
        )}
      </Load>
    </>
  );
}
