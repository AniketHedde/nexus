import { useEffect, useMemo, useRef, useState } from "react";
import { getCity, getRanking, optimize, simulate } from "./api.js";
import Network from "./Network.jsx";

const RANK = { backup: 1, degraded: 2, failed: 3 };

function statusAt(events, hour) {
  const status = {};
  for (const e of events) {
    if (e.hour <= hour && RANK[e.status] > (RANK[status[e.asset]] ?? 0)) {
      status[e.asset] = e.status;
    }
  }
  return status;
}

export default function App() {
  const [city, setCity] = useState(null);
  const [chosen, setChosen] = useState([]);
  const [margin, setMargin] = useState(0.5);
  const [events, setEvents] = useState([]);
  const [hour, setHour] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [ranking, setRanking] = useState([]);
  const [budget, setBudget] = useState(10);
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const fail = (e) => setError(e.message);
  const planRequest = useRef(0); // only the newest plan request may answer

  useEffect(() => {
    getCity().then(setCity).catch(fail);
  }, []);

  useEffect(() => {
    let current = true; // ignore answers to older questions
    getRanking(margin).then((r) => current && setRanking(r)).catch(fail);
    return () => (current = false);
  }, [margin]);

  useEffect(() => {
    planRequest.current += 1; // a plan for other settings is out of date
    setPlan(null);
    setBusy(false);
  }, [margin, budget]);

  useEffect(() => {
    let current = true;
    setHour(0);
    setPlaying(false);
    setEvents([]);
    if (chosen.length) {
      simulate(chosen, margin)
        .then((r) => {
          if (!current) return;
          setEvents(r.events);
          setPlaying(true);
          setError("");
        })
        .catch(fail);
    }
    return () => (current = false);
  }, [chosen, margin]);

  const lastHour = events.length ? events[events.length - 1].hour : 0;

  useEffect(() => {
    if (!playing) return;
    if (hour >= lastHour) return setPlaying(false);
    const timer = setTimeout(() => setHour(hour + 1), 600);
    return () => clearTimeout(timer);
  }, [playing, hour, lastHour]);

  const status = useMemo(() => statusAt(events, hour), [events, hour]);
  const count = (name) => Object.values(status).filter((s) => s === name).length;

  const toggle = (id) =>
    setChosen((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));

  function recommend() {
    setBusy(true);
    setPlan(null);
    const id = ++planRequest.current;
    const latest = () => id === planRequest.current;
    optimize(budget, margin)
      .then((result) => latest() && setPlan(result))
      .catch((e) => latest() && fail(e))
      .finally(() => latest() && setBusy(false));
  }

  return (
    <div className="app">
      <header>
        <h1>NEXUS</h1>
        <span>Click an asset to fail it. Click again to restore it.</span>
        <label>
          Spare capacity {Math.round(margin * 100)}%
          <input type="range" min="0" max="2" step="0.25" value={margin}
            onChange={(e) => setMargin(Number(e.target.value))} />
        </label>
        <button onClick={() => setChosen([])}>Reset</button>
      </header>
      {error && <p className="error">{error}</p>}

      <main>
        <section className="stage">
          {city ? <Network city={city} status={status} onToggle={toggle} /> : <p>Loading city…</p>}
          <div className="timeline">
            <button disabled={!events.length} onClick={() => { setHour(0); setPlaying(true); }}>
              Replay
            </button>
            <input type="range" min="0" max={lastHour} value={hour} disabled={!lastHour}
              onChange={(e) => { setPlaying(false); setHour(Number(e.target.value)); }} />
            <strong>Hour {hour}</strong>
          </div>
          <div className="legend">
            <span className="backup">On backup {count("backup")}</span>
            <span className="degraded">Degraded {count("degraded")}</span>
            <span className="failed">Failed {count("failed")}</span>
          </div>
        </section>

        <aside>
          <h2>What happened</h2>
          <ul className="log">
            {!events.length && <li>Nothing has failed yet.</li>}
            {events.filter((e) => e.hour <= hour).map((e, i) => (
              <li key={i}>
                <b>h{e.hour}</b> {e.asset} <span className={e.status}>{e.status}</span> · {e.reason}
              </li>
            ))}
          </ul>

          <h2>Most critical</h2>
          <ol>
            {ranking.slice(0, 5).map((r) => (
              <li key={r.asset}>
                <button className="link" onClick={() => setChosen([r.asset])}>{r.asset}</button>
                {" "}damage {r.damage}
              </li>
            ))}
          </ol>

          <h2>Recommend upgrades</h2>
          <label>
            Budget
            <input type="number" min="0" max="30" value={budget}
              onChange={(e) => setBudget(Math.min(30, Math.max(0, Math.round(Number(e.target.value)))))} />
          </label>
          <button onClick={recommend} disabled={busy}>{busy ? "Searching…" : "Find plan"}</button>
          {plan && (
            <>
              <p>
                Average outage {plan.outage_before.toFixed(1)} → {plan.outage_after.toFixed(1)} asset-hours
              </p>
              <ol>
                {plan.upgrades.map((u) => (
                  <li key={u.text}>[cost {u.cost}] {u.text}<div className="why">{u.why}</div></li>
                ))}
              </ol>
            </>
          )}
        </aside>
      </main>
    </div>
  );
}
