import { useState } from "react";
import Profile from "./components/Profile.jsx";
import Jobs from "./components/Jobs.jsx";
import Tailor from "./components/Tailor.jsx";
import Tracker from "./components/Tracker.jsx";

const TABS = [
  ["profile", "Profile"],
  ["jobs", "Jobs"],
  ["tracker", "Tracker"],
];

export default function App() {
  const [tab, setTab] = useState("profile");
  const [tailorJob, setTailorJob] = useState(null);

  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-mark">JP</span>
            <span className="brand-name">JobPilot</span>
          </div>
          <nav className="tabs">
            {TABS.map(([id, label]) => (
              <button
                key={id}
                className={`tab ${tab === id && !tailorJob ? "active" : ""}`}
                onClick={() => {
                  setTailorJob(null);
                  setTab(id);
                }}
              >
                {label}
              </button>
            ))}
          </nav>
        </div>
      </header>
      <main className="app">
        {tailorJob ? (
          <Tailor job={tailorJob} onBack={() => setTailorJob(null)} />
        ) : tab === "profile" ? (
          <Profile />
        ) : tab === "jobs" ? (
          <Jobs onTailor={setTailorJob} />
        ) : (
          <Tracker />
        )}
      </main>
    </>
  );
}
