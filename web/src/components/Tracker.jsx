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
      <div className="page-head">
        <div>
          <h2>Tracker</h2>
          <p>Drag a card to move it to the next stage.</p>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      <div className="board">
        {STAGES.map(([id, label]) => {
          const items = apps.filter((a) => a.stage === id);
          return (
            <div
              key={id}
              className="column"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => move(Number(e.dataTransfer.getData("text/plain")), id)}
            >
              <div className="column-head">
                <span className={`dot ${id}`} />
                {label}
                <span className="count">{items.length}</span>
              </div>
              {items.map((a) => (
                <div key={a.id} className="card kanban" draggable
                     onDragStart={(e) => e.dataTransfer.setData("text/plain", String(a.id))}>
                  <a className="job-title" href={a.job.url} target="_blank" rel="noreferrer">{a.job.title}</a>
                  <div className="muted small">{a.job.company}</div>
                  <textarea
                    placeholder="Notes…"
                    defaultValue={a.notes}
                    onBlur={(e) => e.target.value !== a.notes && api.updateApplication(a.id, { notes: e.target.value })}
                  />
                  <button className="ghost small" onClick={() => api.deleteApplication(a.id).then(load)}>Remove</button>
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </section>
  );
}
