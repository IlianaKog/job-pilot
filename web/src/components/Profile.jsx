import { useEffect, useState } from "react";
import { api } from "../api.js";
import AskCv from "./AskCv.jsx";

const initials = (name) =>
  (name || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");

export default function Profile() {
  const [profile, setProfile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [uploads, setUploads] = useState(0);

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
      setUploads((n) => n + 1);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  }

  return (
    <section>
      <div className="page-head">
        <div>
          <h2>Your profile</h2>
          <p>Upload your CV once. Everything else is built from it.</p>
        </div>
      </div>

      <label className={`dropzone ${busy ? "busy" : ""}`}>
        <input type="file" accept=".pdf,.docx" onChange={onFile} disabled={busy} />
        {busy ? (
          <>
            <span className="spinner" />
            <strong>Analysing CV…</strong>
            <span className="muted small">This can take a few seconds.</span>
          </>
        ) : (
          <>
            <span className="dropzone-icon">↑</span>
            <strong>{profile ? "Upload a new CV" : "Upload your CV"}</strong>
            <span className="muted small">PDF or DOCX, up to 5 MB. The text is sent to the LLM provider set in .env.</span>
          </>
        )}
      </label>

      {error && <p className="error">{error}</p>}

      {profile && (
        <div className="card">
          <div className="profile-head">
            <div className="avatar">{initials(profile.name)}</div>
            <div>
              <h3>{profile.name || "(no name)"}</h3>
              <p className="muted small">{[profile.email, profile.phone, profile.location].filter(Boolean).join(" · ")}</p>
            </div>
          </div>
          {profile.summary && <p className="summary">{profile.summary}</p>}

          <h4>Skills</h4>
          <div className="chips">{profile.skills.map((s) => <span key={s.id} className="chip">{s.name}</span>)}</div>

          <h4>Experience</h4>
          {profile.experience.map((e) => (
            <div key={e.id} className="entry">
              <div className="entry-head">
                <span><strong>{e.title}</strong> · {e.company}</span>
                <span className="muted">{e.start} – {e.end}</span>
              </div>
              <ul>{e.bullets.map((b) => <li key={b.id}>{b.text}</li>)}</ul>
            </div>
          ))}

          {profile.projects.length > 0 && <h4>Projects</h4>}
          {profile.projects.map((p) => (
            <div key={p.id} className="entry">
              <strong>{p.name}</strong>
              <div className="muted small">{p.technologies.join(", ")}</div>
              <p style={{ margin: "4px 0 0" }}>{p.description}</p>
            </div>
          ))}

          {profile.education.length > 0 && <h4>Education</h4>}
          {profile.education.map((e) => (
            <div key={e.id} className="entry entry-head">
              <span><strong>{e.degree}</strong> · {e.institution}</span>
              <span className="muted">{e.start} – {e.end}</span>
            </div>
          ))}
        </div>
      )}

      {/* a new upload remounts it, so the conversation starts fresh */}
      {profile && <AskCv key={uploads} />}
    </section>
  );
}
