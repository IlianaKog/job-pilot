import { useEffect, useState } from "react";
import { api } from "../api.js";

const BADGE = { verified: "✅ verified", needs_review: "⚠️ needs review", blocked: "❌ blocked" };

function Item({ item, accepted, onToggle }) {
  return (
    <div className={`diff ${item.status}`}>
      <div className="diff-old">
        <div className="label">Original</div>
        {item.source_texts.length ? item.source_texts.map((t, i) => <p key={i}>{t}</p>) : <p className="muted">— no source —</p>}
        <div className="muted small">{item.source_ids.join(", ")}</div>
      </div>
      <div className="diff-new">
        <div className="label">New · {BADGE[item.status]}</div>
        <p>{item.text}</p>
        {item.issues.map((x) => <div key={x} className="error small">{x}</div>)}
        <label className="small">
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
    setLoading(true);
    setError("");
    try {
      receive(await api.tailor(job.id));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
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
    navigator.clipboard.writeText(parts.join("\n"));
  }

  return (
    <section>
      <button onClick={onBack}>← Back</button>
      <h2>Tailoring for: {job.title} @ {job.company}</h2>
      {error && <p className="error">{error}</p>}
      {loading && <p>Loading…</p>}
      {!loading && (
        <button onClick={generate}>{cv ? "Regenerate" : "Generate tailored CV"}</button>
      )}

      {cv && (
        <>
          <p className="muted">
            The AI may only rephrase what is already in your profile. Review every change before you use it.
          </p>
          <h3>Summary</h3>
          <Item item={cv.summary} accepted={!!accepted.summary} onToggle={() => toggle("summary")} />

          <h3>Skills (most relevant first)</h3>
          <div className="chips">{cv.skills.map((s) => <span key={s} className="chip">{s}</span>)}</div>

          <h3>Experience</h3>
          {cv.experience.map((e) => (
            <div key={e.exp_id}>
              <strong>{e.title} · {e.company}</strong>
              {e.bullets.map((b, i) => (
                <Item key={i} item={b} accepted={!!accepted[`${e.exp_id}:${i}`]} onToggle={() => toggle(`${e.exp_id}:${i}`)} />
              ))}
            </div>
          ))}

          <h3>Cover letter</h3>
          <Item item={cv.cover_letter} accepted={!!accepted.letter} onToggle={() => toggle("letter")} />

          {(cv.gaps.length > 0 || (cv.nice_to_have_gaps ?? []).length > 0) && (
            <>
              <h3>Gaps (not added to the CV)</h3>
              <p className="muted">The posting asks for these, but your profile does not show them:</p>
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
            </>
          )}
          <p><button onClick={exportText}>Copy accepted CV</button></p>
        </>
      )}
    </section>
  );
}
