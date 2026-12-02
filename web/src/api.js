const BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(BASE + path, options);
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* keep statusText */
    }
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

const json = (method, body) => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  getProfile: () => request("/profile"),
  uploadCv: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/profile/upload", { method: "POST", body: form });
  },
  askCv: (question, history) => request("/profile/ask", json("POST", { question, history })),
  createSearch: (s) => request("/searches", json("POST", s)),
  listSearches: () => request("/searches"),
  collect: (id) => request(`/searches/${id}/collect`, { method: "POST" }),
  listJobs: (searchId) => request(`/jobs?limit=200${searchId ? `&search_id=${searchId}` : ""}`),
  runMatches: (topN) => request(`/matches/run?top_n=${topN}`, { method: "POST" }),
  listMatches: () => request("/matches"),
  tailor: (jobId) => request(`/jobs/${jobId}/tailor`, { method: "POST" }),
  getTailored: (jobId) => request(`/jobs/${jobId}/tailor`),
  listApplications: () => request("/applications"),
  saveApplication: (jobId) => request("/applications", json("POST", { job_id: jobId })),
  updateApplication: (id, patch) => request(`/applications/${id}`, json("PATCH", patch)),
  deleteApplication: (id) => request(`/applications/${id}`, { method: "DELETE" }),
};
