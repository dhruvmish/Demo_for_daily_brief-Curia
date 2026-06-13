import { useState } from "react";

const API_BASE = "http://localhost:8000";

const HOSTS = ["Kenji", "Arjun", "Emeka"];

const SEGMENT_LABELS = {
  opener: "Opener",
  on_your_plate: "On your plate",
  from_your_pile: "From your pile",
  todays_tie_in: "Today's tie-in",
  health_note: "Health note",
};

function Toggle({ label, hint, checked, onChange }) {
  return (
    <label className="toggle">
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span className="toggle-text">
        <span className="toggle-label">{label}</span>
        <span className="toggle-hint">{hint}</span>
      </span>
    </label>
  );
}

function SegmentCard({ seg }) {
  const [open, setOpen] = useState(false);
  const isTieIn = seg.type === "todays_tie_in";
  return (
    <div className={`card ${isTieIn ? "card-tiein" : ""}`}>
      <div className="card-head">
        <span className="card-type">{SEGMENT_LABELS[seg.type] || seg.type}</span>
        {isTieIn && <span className="badge">the differentiator</span>}
      </div>
      <p className="reason">{seg.reason}</p>
      <button className="link-btn" onClick={() => setOpen((o) => !o)}>
        {open ? "Hide script" : "Show script"}
      </button>
      {open && <pre className="script">{seg.script}</pre>}
    </div>
  );
}

export default function App() {
  const [host, setHost] = useState("Arjun");
  const [signals, setSignals] = useState({ calendar: true, weather: true, health: false });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const setSignal = (key) => (val) => setSignals((s) => ({ ...s, [key]: val }));

  async function generate() {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/daily-brief`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ host, signals }),
      });
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      setResult(await res.json());
    } catch (e) {
      setError(e.message || "Failed to generate brief");
    } finally {
      setLoading(false);
    }
  }

  const mock = result?.mock_mode;
  const anyMock = mock && (mock.planner || mock.scripts || mock.tts);

  return (
    <div className="app">
      <header>
        <h1>Curia · Daily Brief</h1>
        <p className="sub">
          One auto-generated morning show. Flip the signals, regenerate, and watch the
          segment plan, and the audio, change.
        </p>
      </header>

      <section className="panel">
        <h2>Signals</h2>
        <div className="toggles">
          <Toggle
            label="Calendar"
            hint="enables On your plate and Today's tie-in"
            checked={signals.calendar}
            onChange={setSignal("calendar")}
          />
          <Toggle
            label="Weather"
            hint="adds a vibe line and a layers nudge"
            checked={signals.weather}
            onChange={setSignal("weather")}
          />
          <Toggle
            label="Health"
            hint="adds a soft, non-medical note"
            checked={signals.health}
            onChange={setSignal("health")}
          />
        </div>

        <div className="host-row">
          <label htmlFor="host">Host</label>
          <select id="host" value={host} onChange={(e) => setHost(e.target.value)}>
            {HOSTS.map((h) => (
              <option key={h} value={h}>
                {h}
              </option>
            ))}
          </select>
        </div>

        <button className="primary" onClick={generate} disabled={loading}>
          {loading ? "Generating…" : "Generate today's brief"}
        </button>
      </section>

      {error && <div className="error">⚠ {error}</div>}

      {result && (
        <section className="result">
          {anyMock && (
            <div className="mock-banner">
              Running in mock mode (
              {[
                mock.planner && "planner",
                mock.scripts && "scripts",
                mock.tts && "audio",
              ]
                .filter(Boolean)
                .join(", ")}
              ). Add API keys to .env for real Gemini + Sarvam output.
            </div>
          )}

          <div className="player">
            <div className="player-meta">
              <strong>{host}</strong> · voice <code>{result.speaker}</code> ·{" "}
              {result.duration_estimate_sec}s · {result.plan.length} segments
            </div>
            <audio controls src={`${API_BASE}${result.audio_url}`} key={result.audio_url} />
          </div>

          <h2>Segment plan</h2>
          <p className="plan-sub">
            One Gemini call decided this. Each card shows <em>why</em> the segment was
            included.
          </p>
          <div className="cards">
            {result.plan.map((seg, i) => (
              <SegmentCard key={`${seg.type}-${i}`} seg={seg} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
