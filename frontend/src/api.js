import { useEffect, useState } from "react";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

// Fetches `path` with the non-empty params; returns { data, error, loading }.
export function useApi(path, params = {}) {
  const query = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "")).toString();
  const url = `${BASE}${path}?${query}`;
  const [state, setState] = useState({ loading: true });
  useEffect(() => {
    let active = true; // ignore replies to outdated requests
    setState({ loading: true });
    fetch(url)
      .then(async (r) => {
        const body = await r.json();
        if (!r.ok) throw new Error(Object.values(body).flat().join(" "));
        return body;
      })
      .then((data) => active && setState({ data, url }))
      .catch((e) => active && setState({ error: e.message }));
    return () => { active = false; };
  }, [url]);
  return state;
}
