import { useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export function Load({ state, children }) {
  if (state.error) {
    return (
      <p role="alert" className="warn">
        Could not load data: {state.error}. Check that the API server is running and filters are valid.
      </p>
    );
  }
  if (!state.data) {
    return (
      <div className="loading-state" role="status">
        <span className="spinner" aria-hidden="true" /> Loading live data…
      </div>
    );
  }
  return children(state.data);
}

export const money = (v) => {
  if (v == null) return "Not provided";
  const lakhs = Number(v) / 100000;
  return `₹${lakhs >= 10 ? lakhs.toFixed(1) : lakhs.toFixed(2)} L`;
};

export function relativeDate(iso) {
  if (!iso) return "Date unknown";
  const d = new Date(`${iso.slice(0, 10)}T00:00:00`);
  if (Number.isNaN(d.getTime())) return iso;
  const diffDays = Math.floor((Date.now() - d.getTime()) / 86400000);
  if (diffDays <= 0) return "Today";
  if (diffDays === 1) return "Yesterday";
  if (diffDays < 30) return `${diffDays}d ago`;
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

const AVATAR_COLORS = ["#0d9488", "#2563eb", "#7c3aed", "#db2777", "#ea580c", "#16a34a", "#0891b2", "#4f46e5"];

export function CompanyAvatar({ name, logo }) {
  const [failed, setFailed] = useState(false);
  const label = (name || "?").trim();
  const initials = label
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || "")
    .join("") || "?";
  let hash = 0;
  for (let i = 0; i < label.length; i += 1) hash = label.charCodeAt(i) + ((hash << 5) - hash);
  const bg = AVATAR_COLORS[Math.abs(hash) % AVATAR_COLORS.length];

  if (logo && !failed) {
    return (
      <div className="company-avatar" aria-hidden="true">
        <img src={logo} alt="" loading="lazy" onError={() => setFailed(true)} />
      </div>
    );
  }
  return (
    <div className="company-avatar" style={{ background: bg }} aria-hidden="true">
      {initials}
    </div>
  );
}

export function SourceBadge({ source }) {
  const cls = String(source || "").toLowerCase().replace(/[^a-z0-9]/g, "");
  return <span className={`source-badge ${cls}`}>{source || "Unknown"}</span>;
}

export function Chart({ title, subtitle, rows, label, value = "count", unit = "listings", onSelect }) {
  if (!rows.length) {
    return (
      <section className="panel">
        <div className="panel-header"><h3>{title}</h3></div>
        <p className="note">No matching data for these filters.</p>
      </section>
    );
  }
  const height = Math.max(220, rows.length * 32 + 36);
  return (
    <section className="panel">
      <div className="panel-header">
        <h3>{title}</h3>
        {(subtitle || onSelect) && (
          <span className="panel-subtitle">
            {subtitle || "Click any bar to view matching jobs"}
          </span>
        )}
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart
          data={rows}
          layout="vertical"
          margin={{ top: 4, right: 16, left: 6, bottom: 4 }}
          onClick={onSelect ? (e) => e?.activePayload?.[0]?.payload && onSelect(e.activePayload[0].payload) : undefined}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="var(--line)" horizontal={false} />
          <XAxis type="number" allowDecimals={false} axisLine={false} tickLine={false} />
          <YAxis
            type="category"
            dataKey={label}
            width={150}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => (String(v).length > 22 ? `${String(v).slice(0, 21)}…` : v)}
          />
          <Tooltip
            cursor={{ fill: "var(--accent-soft)", opacity: 0.45 }}
            formatter={(v) => [`${v} ${unit}`, title]}
          />
          <Bar
            dataKey={value}
            fill="var(--accent)"
            radius={[0, 6, 6, 0]}
            barSize={20}
            cursor={onSelect ? "pointer" : undefined}
            onClick={onSelect ? (data) => onSelect(data?.payload ?? data) : undefined}
          />
        </BarChart>
      </ResponsiveContainer>
      <ul className="sr-only">
        {rows.map((r) => (
          <li key={r[label]}>{r[label]}: {r[value]} {unit}</li>
        ))}
      </ul>
    </section>
  );
}
