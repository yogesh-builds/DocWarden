async function request(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export const api = {
  getMetrics: () => request("/api/metrics"),
  getRuns: (limit = 20) => request(`/api/runs?limit=${limit}`),
  getRunDetails: (runId) => request(`/api/runs/${runId}`),
  getChangelog: (path = ".", limit = 50) =>
    request(`/api/changelog?path=${encodeURIComponent(path)}&limit=${limit}`),
  runScan: (path) =>
    request("/api/scan", {
      method: "POST",
      body: JSON.stringify({ path }),
    }),
  runGenerate: ({ path, model, limit, write }) =>
    request("/api/generate", {
      method: "POST",
      body: JSON.stringify({ path, model, limit: Number(limit), write }),
    }),
};