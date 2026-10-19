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
    run("Αναζήτηση θέσεων…", async () => {
      const s = await api.createSearch({
        role: form.role,
        location: form.location || null,
        remote: form.remote,
      });
      const { added } = await api.collect(s.id);
      setStatus(`Προστέθηκαν ${added} νέες θέσεις`);
    });
  };

  const sorted = [...jobs].sort((a, b) => (matches[b.id]?.score ?? -1) - (matches[a.id]?.score ?? -1));

  return (
    <section>
      <h2>Θέσεις</h2>
      <form className="row" onSubmit={search}>
        <input placeholder="Ρόλος (π.χ. react developer)" value={form.role} required
               onChange={(e) => setForm({ ...form, role: e.target.value })} />
        <input placeholder="Πόλη / χώρα" value={form.location}
               onChange={(e) => setForm({ ...form, location: e.target.value })} />
        <label><input type="checkbox" checked={form.remote}
               onChange={(e) => setForm({ ...form, remote: e.target.checked })} /> Remote</label>
        <button disabled={busy}>Αναζήτηση</button>
        <button type="button" disabled={busy} onClick={() => run("Υπολογισμός ταιριάσματος…", () => api.runMatches(10))}>
          Βαθμολόγηση (top 10)
        </button>
      </form>
      {status && <p className="muted">{status}</p>}
      {error && <p className="error">{error}</p>}

      {sorted.map((j) => {
        const m = matches[j.id];
        return (
          <div className="card job" key={j.id}>
            <div className="job-head">
              <div>
                <a href={j.url} target="_blank" rel="noreferrer"><strong>{j.title}</strong></a>
                <div className="muted">{j.company} · {j.location || "—"} · {j.source}{j.remote ? " · remote" : ""}</div>
              </div>
              {m && <div className={`score ${m.score >= 70 ? "high" : m.score >= 40 ? "mid" : "low"}`}>{m.score}</div>}
            </div>
            {m && (
              <div>
                <p>{m.summary}</p>
                <div className="chips">
                  {m.matched_skills.map((s) => <span key={s} className="chip ok">✓ {s}</span>)}
                  {m.missing_skills.map((s) => <span key={s} className="chip miss">✗ {s}</span>)}
                </div>
              </div>
            )}
            <div className="row">
              <button disabled={saved.has(j.id)} onClick={() => run("", () => api.saveApplication(j.id))}>
                {saved.has(j.id) ? "Αποθηκευμένη" : "Αποθήκευση"}
              </button>
              <button onClick={() => onTailor(j)}>Προσαρμογή CV</button>
            </div>
          </div>
        );
      })}
      {jobs.length === 0 && <p className="muted">Δεν υπάρχουν θέσεις ακόμα. Κάνε μια αναζήτηση.</p>}
    </section>
  );
}
