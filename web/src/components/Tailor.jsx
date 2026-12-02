import { useEffect, useState } from "react";
import { api } from "../api.js";

const BADGE = { verified: "Verified", needs_review: "Needs review", blocked: "Blocked" };

function Item({ item, accepted, onToggle }) {
  return (
    <div className={`diff ${item.status}`}>
      <div className="diff-old">
        <div className="label">Original</div>
        {item.source_texts.length ? item.source_texts.map((t, i) => <p key={i}>{t}</p>) : <p className="muted">— no source —</p>}
        <div className="muted small">{item.source_ids.join(", ")}</div>
      </div>
      <div className="diff-new">
        <div className="label">
          New <span className={`badge ${item.status}`}>{BADGE[item.status]}</span>
        </div>
        <p>{item.text}</p>
        {item.issues.map((x) => <div key={x} className="error small">{x}</div>)}
        <label className="check">
          <input type="checkbox" checked={accepted} onChange={onToggle} /> Include in CV
        </label>
      </div>
    </div>
  );
}

export default function Tailor({ job, onBack }) {
  const [cv, setCv] = useState(null);
  const [accepted, setAccepted] = useState({});
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");

  function receive(data) {
    const acc = {};
    const mark = (key, item) => (acc[key] = item.status === "verified");
    mark("summary", data.summary);
    mark("letter", data.cover_letter);
    data.experience.forEach((e) => e.bullets.forEach((b, i) => mark(`${e.exp_id}:${i}`, b)));
    setAccepted(acc);
    setCv(data);
  }

  async function generate() {
    setGenerating(true);
    setError("");
    try {
      receive(await api.tailor(job.id));
    } catch (e) {
      setError(e.message);
    } finally {
      setGenerating(false);
    }
  }

  useEffect(() => {
    api.getTailored(job.id).then(receive).catch(() => {}).finally(() => setLoading(false));
  }, [job.id]);

  const toggle = (key) => setAccepted((a) => ({ ...a, [key]: !a[key] }));

  function exportText() {
    const parts = [];
    if (accepted.summary) parts.push(cv.summary.text, "");
    parts.push("Skills: " + cv.skills.join(", "), "");
    cv.experience.forEach((e) => {
      const lines = e.bullets.filter((_, i) => accepted[`${e.exp_id}:${i}`]).map((b) => "• " + b.text);
      if (lines.length) parts.push(`${e.title} · ${e.company}`, ...lines, "");
    });
    navigator.clipboard.writeText(parts.join("\n")).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  }

  return (
    <section>
      <button className="ghost" onClick={onBack}>← Back to jobs</button>
      <div className="page-head" style={{ marginTop: 8 }}>
        <div>
          <h2>{job.title}</h2>
          <p>{job.company} · Tailored CV and cover letter</p>
        </div>
        {!loading && (
          <button className={cv ? "" : "primary"} onClick={generate} disabled={generating}>
            {generating && <span className="spinner" />}
            {generating ? "Generating…" : cv ? "Regenerate" : "Generate tailored CV"}
          </button>
        )}
      </div>

      {error && <p className="error">{error}</p>}
      {loading && <div className="status"><span className="spinner" /> Loading…</div>}
      {!loading && !cv && !generating && (
        <div className="empty">
          <strong>No tailored version yet</strong>
          Generate one to see every change side by side with your original text.
        </div>
      )}

      {cv && (
        <>
          <p className="notice">
            The AI may only rephrase what is already in your profile. Review every change before you use it.
          </p>

          <h3>Summary</h3>
          <Item item={cv.summary} accepted={!!accepted.summary} onToggle={() => toggle("summary")} />

          <h3>Skills <span className="muted small">most relevant first</span></h3>
          <div className="chips">{cv.skills.map((s) => <span key={s} className="chip">{s}</span>)}</div>

          <h3>Experience</h3>
          {cv.experience.map((e) => (
            <div key={e.exp_id}>
              <div className="exp-title">{e.title} · <span className="muted">{e.company}</span></div>
              {e.bullets.map((b, i) => (
                <Item key={i} item={b} accepted={!!accepted[`${e.exp_id}:${i}`]} onToggle={() => toggle(`${e.exp_id}:${i}`)} />
              ))}
            </div>
          ))}

          <h3>Cover letter</h3>
          <Item item={cv.cover_letter} accepted={!!accepted.letter} onToggle={() => toggle("letter")} />

          {(cv.gaps.length > 0 || (cv.nice_to_have_gaps ?? []).length > 0) && (
            <div className="card" style={{ marginTop: 24 }}>
              <h3>Gaps <span className="muted small">not added to the CV</span></h3>
              <p className="muted small" style={{ marginTop: 0 }}>The posting asks for these, but your profile does not show them.</p>
              {cv.gaps.length > 0 && (
                <div className="chips">
                  <span className="small muted">Required:</span>
                  {cv.gaps.map((g) => <span key={g} className="chip miss">{g}</span>)}
                </div>
              )}
              {(cv.nice_to_have_gaps ?? []).length > 0 && (
                <div className="chips">
                  <span className="small muted">Nice to have:</span>
                  {cv.nice_to_have_gaps.map((g) => <span key={g} className="chip nice">{g}</span>)}
                </div>
              )}
            </div>
          )}

          <div className="footer-actions">
            <button className="primary" onClick={exportText}>{copied ? "✓ Copied" : "Copy accepted CV"}</button>
          </div>
        </>
      )}
    </section>
  );
}
