import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

export default function Jobs({ onTailor }) {
  const [jobs, setJobs] = useState([]);
  const [matches, setMatches] = useState({});
  const [saved, setSaved] = useState(new Set());
  const [form, setForm] = useState({ role: "", location: "", remote: false });
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const [j, m, a] = await Promise.all([
      api.listJobs(),
      api.listMatches().catch(() => []), // 404 until a CV exists
      api.listApplications(),
    ]);
    setJobs(j);
    setMatches(Object.fromEntries(m.map((x) => [x.job_id, x])));
    setSaved(new Set(a.map((x) => x.job.id)));
  }, []);

  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, [load]);

  async function run(label, fn) {
    setBusy(true);
    setError("");
    setStatus(label);
    try {
      await fn();
      await load();
      setStatus("");
    } catch (e) {
      setError(e.message);
      setStatus("");
    } finally {
      setBusy(false);
    }
  }

  const search = (e) => {
    e.preventDefault();
    run("Searching for jobs…", async () => {
      const s = await api.createSearch({
        role: form.role,
        location: form.location || null,
        remote: form.remote,
      });
      const { added } = await api.collect(s.id);
      setStatus(`Added ${added} new jobs`);
    });
  };

  const sorted = [...jobs].sort((a, b) => (matches[b.id]?.score ?? -1) - (matches[a.id]?.score ?? -1));

  return (
    <section>
      <div className="page-head">
        <div>
          <h2>Jobs</h2>
          <p>{jobs.length ? `${jobs.length} positions collected` : "Search to collect open positions."}</p>
        </div>
        <button type="button" disabled={busy || !jobs.length} onClick={() => run("Scoring matches…", () => api.runMatches(10))}>
          Score top 10
        </button>
      </div>

      <form className="card toolbar" onSubmit={search}>
        <input placeholder="Role, e.g. React developer" value={form.role} required
               onChange={(e) => setForm({ ...form, role: e.target.value })} />
        <input placeholder="City or country" value={form.location}
               onChange={(e) => setForm({ ...form, location: e.target.value })} />
        <label className="check">
          <input type="checkbox" checked={form.remote}
                 onChange={(e) => setForm({ ...form, remote: e.target.checked })} />
          Remote
        </label>
        <button className="primary" disabled={busy}>Search</button>
      </form>

      {status && (
        <div className="status">
          {busy && <span className="spinner" />}
          {status}
        </div>
      )}
      {error && <p className="error">{error}</p>}

      {sorted.map((j) => {
        const m = matches[j.id];
        return (
          <article className="card job" key={j.id}>
            <div className="job-head">
              <div>
                <a className="job-title" href={j.url} target="_blank" rel="noreferrer">{j.title}</a>
                <div className="meta">
                  <span>{j.company}</span>
                  <span>{j.location || "—"}</span>
                  <span className="tag">{j.source}</span>
                  {j.remote && <span className="tag remote">Remote</span>}
                </div>
              </div>
              {m && (
                <div className={`score ${m.score >= 70 ? "high" : m.score >= 40 ? "mid" : "low"}`}>
                  <b>{m.score}</b>
                  <span>match</span>
                </div>
              )}
            </div>
            {m && (
              <>
                <p className="job-summary">{m.summary}</p>
                <div className="chips">
                  {m.matched_skills.map((s) => <span key={s} className="chip ok">✓ {s}</span>)}
                  {m.missing_skills.map((s) => <span key={s} className="chip miss">✗ {s}</span>)}
                </div>
              </>
            )}
            <div className="job-actions">
              <button className="primary" onClick={() => onTailor(j)}>Tailor CV</button>
              <button disabled={saved.has(j.id)} onClick={() => run("", () => api.saveApplication(j.id))}>
                {saved.has(j.id) ? "✓ Saved" : "Save to tracker"}
              </button>
            </div>
          </article>
        );
      })}
      {jobs.length === 0 && (
        <div className="empty">
          <strong>No jobs yet</strong>
          Enter a role above and press Search.
        </div>
      )}
    </section>
  );
}
