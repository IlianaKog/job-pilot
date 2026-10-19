import { useState } from "react";
import Profile from "./components/Profile.jsx";
import Jobs from "./components/Jobs.jsx";
import Tailor from "./components/Tailor.jsx";
import Tracker from "./components/Tracker.jsx";

const TABS = [
  ["profile", "Προφίλ"],
  ["jobs", "Θέσεις"],
  ["tracker", "Tracker"],
];

export default function App() {
  const [tab, setTab] = useState("profile");
  const [tailorJob, setTailorJob] = useState(null);

  return (
    <div className="app">
      <header>
        <h1>JobPilot</h1>
        <nav>
          {TABS.map(([id, label]) => (
            <button
              key={id}
              className={tab === id && !tailorJob ? "active" : ""}
              onClick={() => {
                setTailorJob(null);
                setTab(id);
              }}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>
      <main>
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
    </div>
  );
}
