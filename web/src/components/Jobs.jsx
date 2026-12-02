import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

const KEEP_STATUS = Symbol("keep-status");

export default function Jobs({ onTailor }) {
  const [jobs, setJobs] = useState([]);
  const [matches, setMatches] = useState({});
  const [saved, setSaved] = useState(new Set());
  const [form, setForm] = useState({ role: "", location: "", remote: false });
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [searches, setSearches] = useState([]);
  const [view, setView] = useState(""); // "" = all jobs, otherwise a search id

  const load = useCallback(async () => {
    const [j, m, a, s] = await Promise.all([
      api.listJobs(view),
      api.listMatches().catch(() => []), // 404 until a CV exists
      api.listApplications(),
      api.listSearches(),
    ]);
    setJobs(j);
    setMatches(Object.fromEntries(m.map((x) => [x.job_id, x])));
    setSaved(new Set(a.map((x) => x.job.id)));
    setSearches(s);
  }, [view]);

  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, [load]);

  async function run(label, fn) {
    setBusy(true);
    setError("");
    setStatus(label);
    try {
      // a search sets its own status and view (changing the view reloads the list)
      if ((await fn()) !== KEEP_STATUS) {
        await load();
        setStatus("");
      }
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
      const { added, found } = await api.collect(s.id);
      setView(String(s.id)); // show the results of this search
      setStatus(`Found ${found} jobs (${added} new)`);
      return KEEP_STATUS;
    });
  };

  const searchLabel = (s) =>
    [s.role, s.location, s.remote ? "remote" : null].filter(Boolean).join(" · ");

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

      {searches.length > 0 && (
        <div className="view-bar">
          <label htmlFor="view" className="muted small">Showing</label>
          <select id="view" value={view} onChange={(e) => setView(e.target.value)} disabled={busy}>
            <option value="">All collected jobs</option>
            {searches.map((s) => (
              <option key={s.id} value={String(s.id)}>Search: {searchLabel(s)}</option>
            ))}
          </select>
          <span className="muted small">{jobs.length} jobs</span>
        </div>
      )}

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
          {view ? (
            <>
              <strong>No jobs for this search</strong>
              No source returned a matching job in that location. Try a broader place, tick Remote, or set up Adzuna.
            </>
          ) : (
            <>
              <strong>No jobs yet</strong>
              Enter a role above and press Search.
            </>
          )}
        </div>
      )}
    </section>
  );
}
