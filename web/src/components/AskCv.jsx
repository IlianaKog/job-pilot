import { useEffect, useRef, useState } from "react";
import { api } from "../api.js";

const SUGGESTIONS = [
  "How many years of experience does this person have?",
  "What are the strongest technical skills?",
  "Which projects used Docker?",
  "What languages does this person speak?",
];

export default function AskCv() {
  const [turns, setTurns] = useState([]); // {role: "user"|"assistant", text, found?, sources?}
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [turns, busy]);

  async function ask(text) {
    const q = text.trim();
    if (!q || busy) return;
    const history = turns.map(({ role, text }) => ({ role, text }));
    setTurns((t) => [...t, { role: "user", text: q }]);
    setQuestion("");
    setBusy(true);
    setError("");
    try {
      const a = await api.askCv(q, history);
      setTurns((t) => [...t, { role: "assistant", text: a.answer, found: a.found, sources: a.sources }]);
    } catch (e) {
      setError(e.message);
      setTurns((t) => t.slice(0, -1)); // drop the unanswered question so it can be asked again
      setQuestion(q);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card ask">
      <div className="ask-head">
        <div>
          <h3>Ask about this CV</h3>
          <p className="muted small">Answers come only from the uploaded CV, with the parts they rely on.</p>
        </div>
        {turns.length > 0 && (
          <button className="ghost small" onClick={() => { setTurns([]); setError(""); }} disabled={busy}>
            Clear
          </button>
        )}
      </div>

      {turns.length === 0 && (
        <div className="chips">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="suggestion" onClick={() => ask(s)} disabled={busy}>{s}</button>
          ))}
        </div>
      )}

      {turns.length > 0 && (
        <div className="messages">
          {turns.map((t, i) => (
            <div key={i} className={`msg ${t.role}`}>
              <div className="bubble">
                {t.text}
                {t.role === "assistant" && t.found === false && (
                  <div className="not-found">Not in the CV</div>
                )}
              </div>
              {t.sources?.length > 0 && (
                <details className="sources">
                  <summary>Based on {t.sources.length} part{t.sources.length > 1 ? "s" : ""} of the CV</summary>
                  {t.sources.map((s) => (
                    <blockquote key={s.id}>
                      {s.text}
                      <span className="muted small"> · {s.id}</span>
                    </blockquote>
                  ))}
                </details>
              )}
            </div>
          ))}
          {busy && (
            <div className="msg assistant">
              <div className="bubble typing"><span className="spinner" /> Reading the CV…</div>
            </div>
          )}
          <div ref={endRef} />
        </div>
      )}

      {error && <p className="error">{error}</p>}

      <form className="ask-input" onSubmit={(e) => { e.preventDefault(); ask(question); }}>
        <input
          placeholder="Ask a question, e.g. Has this person led a team?"
          value={question}
          maxLength={1000}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy}
        />
        <button className="primary" disabled={busy || !question.trim()}>Ask</button>
      </form>
    </div>
  );
}
