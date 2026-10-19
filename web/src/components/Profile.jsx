import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function Profile() {
  const [profile, setProfile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.getProfile().then(setProfile).catch((e) => e.status !== 404 && setError(e.message));
  }, []);

  async function onFile(e) {
    const file = e.target.files[0];
    if (!file) return;
    setBusy(true);
    setError("");
    try {
      setProfile(await api.uploadCv(file));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  return (
    <section>
      <h2>Το CV σου</h2>
      <p className="muted">Ανέβασε PDF ή DOCX. Το κείμενο στέλνεται στον πάροχο LLM που έχεις ορίσει στο .env.</p>
      <input type="file" accept=".pdf,.docx" onChange={onFile} disabled={busy} />
      {busy && <p>Ανάλυση CV… (μπορεί να πάρει λίγα δευτερόλεπτα)</p>}
      {error && <p className="error">{error}</p>}
      {profile && (
        <div className="card">
          <h3>{profile.name || "(χωρίς όνομα)"}</h3>
          <p className="muted">{[profile.email, profile.phone, profile.location].filter(Boolean).join(" · ")}</p>
          {profile.summary && <p>{profile.summary}</p>}
          <h4>Δεξιότητες</h4>
          <div className="chips">{profile.skills.map((s) => <span key={s.id} className="chip">{s.name}</span>)}</div>
          <h4>Εμπειρία</h4>
          {profile.experience.map((e) => (
            <div key={e.id}>
              <strong>{e.title}</strong> · {e.company} <span className="muted">{e.start} – {e.end}</span>
              <ul>{e.bullets.map((b) => <li key={b.id}>{b.text}</li>)}</ul>
            </div>
          ))}
          {profile.projects.length > 0 && <h4>Έργα</h4>}
          {profile.projects.map((p) => (
            <p key={p.id}><strong>{p.name}</strong>: {p.description} <span className="muted">{p.technologies.join(", ")}</span></p>
          ))}
          {profile.education.length > 0 && <h4>Σπουδές</h4>}
          {profile.education.map((e) => (
            <p key={e.id}>{e.degree} · {e.institution} <span className="muted">{e.start} – {e.end}</span></p>
          ))}
        </div>
      )}
    </section>
  );
}
