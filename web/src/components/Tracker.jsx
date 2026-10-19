import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";

const STAGES = [
  ["saved", "Saved"],
  ["applied", "Applied"],
  ["interview", "Interview"],
  ["offer", "Offer"],
];

export default function Tracker() {
  const [apps, setApps] = useState([]);
  const [error, setError] = useState("");

  const load = useCallback(() => api.listApplications().then(setApps).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);

  async function move(id, stage) {
    setApps((list) => list.map((a) => (a.id === id ? { ...a, stage } : a))); // optimistic
    try {
      await api.updateApplication(id, { stage });
    } catch (e) {
      setError(e.message);
      load();
    }
  }

  return (
    <section>
      <h2>Tracker</h2>
      {error && <p className="error">{error}</p>}
      <div className="board">
        {STAGES.map(([id, label]) => (
          <div
            key={id}
            className="column"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => move(Number(e.dataTransfer.getData("text/plain")), id)}
          >
            <h3>{label} <span className="muted">{apps.filter((a) => a.stage === id).length}</span></h3>
            {apps.filter((a) => a.stage === id).map((a) => (
              <div key={a.id} className="card kanban" draggable
                   onDragStart={(e) => e.dataTransfer.setData("text/plain", String(a.id))}>
                <a href={a.job.url} target="_blank" rel="noreferrer"><strong>{a.job.title}</strong></a>
                <div className="muted">{a.job.company}</div>
                <textarea
                  placeholder="Σημειώσεις…"
                  defaultValue={a.notes}
                  onBlur={(e) => e.target.value !== a.notes && api.updateApplication(a.id, { notes: e.target.value })}
                />
                <button className="small" onClick={() => api.deleteApplication(a.id).then(load)}>Αφαίρεση</button>
              </div>
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}
