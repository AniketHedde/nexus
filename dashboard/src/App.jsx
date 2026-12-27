import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { getCity, getConfig, getRanking, getScenarios, optimize, simulate } from "./api.js";
import Unlock from "./Unlock.jsx";
import Editor from "./Editor.jsx";
import Network from "./Network.jsx";

const RANK = { backup: 1, degraded: 2, failed: 3 };
const NONE = [];

function statusAt(events, hour) {
  const status = {};
  for (const e of events) {
    if (e.hour <= hour && RANK[e.status] > (RANK[status[e.asset]] ?? 0)) {
      status[e.asset] = e.status;
    }
  }
  return status;
}

const countOf = (status, name) => Object.values(status).filter((s) => s === name).length;

export default function App() {
  const [scenarios, setScenarios] = useState([]);
  const [scenario, setScenario] = useState("default");
  const [version, setVersion] = useState(0); // bumps when a scenario is edited
  const [city, setCity] = useState(null);
  const [chosen, setChosen] = useState(NONE);
  const [margin, setMargin] = useState(0.5);
  const [before, setBefore] = useState(NONE); // events without upgrades
  const [after, setAfter] = useState(NONE); // events with the plan applied
  const [view, setView] = useState("before");
  const [hour, setHour] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [ranking, setRanking] = useState(NONE);
  const [budget, setBudget] = useState(10);
  const [plan, setPlan] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [readOnly, setReadOnly] = useState(false); // public demo
  const [canUnlock, setCanUnlock] = useState(false); // it has an owner password
  const [unlocked, setUnlocked] = useState(false);
  const planRequest = useRef(0); // only the newest plan request may answer

  const fail = useCallback((e) => setError(e.message), []);

  const refreshScenarios = useCallback(
    () => getScenarios().then(setScenarios).catch(fail), [fail]);

  useEffect(() => {
    getConfig()
      .then((c) => { setReadOnly(c.read_only); setCanUnlock(c.can_unlock); })
      .catch(fail);
  }, [fail]);

  useEffect(() => {
    refreshScenarios();
  }, [refreshScenarios]);

  useEffect(() => {
    let current = true; // ignore answers to older questions
    getCity(scenario).then((c) => current && setCity(c)).catch(fail);
    return () => (current = false);
  }, [scenario, version, fail]);

  useEffect(() => {
    let current = true;
    setRanking(NONE);
    getRanking(margin, scenario).then((r) => current && setRanking(r)).catch(fail);
    return () => (current = false);
  }, [margin, scenario, version, fail]);

  useEffect(() => {
    planRequest.current += 1; // a plan for other settings is out of date
    setPlan(null);
    setBusy(false);
    setView("before");
  }, [margin, budget, scenario, version]);

  useEffect(() => {
    let current = true;
    setHour(0);
    setPlaying(false);
    setBefore(NONE);
    if (chosen.length) {
      simulate(chosen, margin, scenario)
        .then((r) => {
          if (!current) return;
          setBefore(r.events);
          setPlaying(true);
          setError("");
        })
        .catch(fail);
    }
    return () => (current = false);
  }, [chosen, margin, scenario, version, fail]);

  useEffect(() => {
    let current = true;
    setAfter(NONE);
    if (chosen.length && plan?.upgrades.length) {
      simulate(chosen, margin, scenario, plan.upgrades)
        .then((r) => current && setAfter(r.events))
        .catch(fail);
    }
    return () => (current = false);
    // margin, scenario and version changes already clear the plan
  }, [chosen, plan]);

  const showAfter = view === "after" && !!plan;
  const events = showAfter ? after : before;
  const lastHour = events.length ? events[events.length - 1].hour : 0;

  useEffect(() => {
    if (!playing) return;
    if (hour >= lastHour) return setPlaying(false);
    const timer = setTimeout(() => setHour(hour + 1), 600);
    return () => clearTimeout(timer);
  }, [playing, hour, lastHour]);

  const status = useMemo(() => statusAt(events, hour), [events, hour]);
  const final = useMemo(
    () => ({ before: statusAt(before, 24), after: statusAt(after, 24) }), [before, after]);
  const added = useMemo(
    () => (showAfter ? plan.upgrades.filter((u) => u.kind === "link")
      .map((u) => ({ supplier: u.supplier, consumer: u.asset, carries: u.carries })) : NONE),
    [showAfter, plan]);

  const toggle = (id) =>
    setChosen((list) => (list.includes(id) ? list.filter((x) => x !== id) : [...list, id]));

  async function switchTo(name) {
    await refreshScenarios();
    setChosen(NONE); // its assets may not exist in the other scenario
    setCity(null);
    setScenario(name);
  }

  async function saved(removed) {
    if (removed) setChosen((list) => list.filter((id) => id !== removed));
    setVersion((v) => v + 1);
    await refreshScenarios();
  }

  function recommend() {
    setBusy(true);
    setPlan(null);
    setView("before");
    const id = ++planRequest.current;
    const latest = () => id === planRequest.current;
    optimize(budget, margin, scenario)
      .then((result) => latest() && setPlan(result))
      .catch((e) => latest() && fail(e))
      .finally(() => latest() && setBusy(false));
  }

  function show(which) {
    setView(which);
    setHour(0);
    setPlaying(true);
  }

  const current = scenarios.find((s) => s.name === scenario);

  return (
    <div className="app">
      <header>
        <h1>NEXUS</h1>
        <label>
          Scenario
          <select aria-label="Scenario" value={scenario} onChange={(e) => switchTo(e.target.value)}>
            {scenarios.map((s) => (
              <option key={s.name} value={s.name}>{s.name} ({s.assets} assets)</option>
            ))}
          </select>
        </label>
        <span>Click an asset to fail it. Click again to restore it.</span>
        <label>
          Spare capacity {Math.round(margin * 100)}%
          <input aria-label="Spare capacity" type="range" min="0" max="2" step="0.25"
            value={margin} onChange={(e) => setMargin(Number(e.target.value))} />
        </label>
        <button onClick={() => setChosen(NONE)}>Reset</button>
      </header>
      {error && <p className="error">{error}</p>}

      <main>
        <section className="stage">
          {city ? <Network city={city} status={status} added={added} onToggle={toggle} />
            : <p className="network">Loading city…</p>}
          <div className="timeline">
            <button disabled={!events.length} onClick={() => { setHour(0); setPlaying(true); }}>
              Replay
            </button>
            <input aria-label="Hour" type="range" min="0" max={lastHour} value={hour}
              disabled={!lastHour}
              onChange={(e) => { setPlaying(false); setHour(Number(e.target.value)); }} />
            <strong>Hour {hour}</strong>
          </div>
          <div className="legend">
            <span className="backup">On backup {countOf(status, "backup")}</span>
            <span className="degraded">Degraded {countOf(status, "degraded")}</span>
            <span className="failed">Failed {countOf(status, "failed")}</span>
          </div>
        </section>

        <aside>
          <h2>Recommend upgrades</h2>
          <label>
            Budget
            <input aria-label="Budget" type="number" min="0" max="30" value={budget}
              onChange={(e) => setBudget(Math.min(30, Math.max(0, Math.round(Number(e.target.value)))))} />
          </label>
          <button onClick={recommend} disabled={busy}>{busy ? "Searching…" : "Find plan"}</button>
          {busy && readOnly && (
            <p className="why">The demo runs on a small free server, so this can take a minute or two.</p>
          )}
          {plan && (
            <>
              {!plan.complete && <p className="degraded">Time limit reached: partial plan.</p>}
              <p>
                Average outage {plan.outage_before.toFixed(1)} → {plan.outage_after.toFixed(1)} asset-hours
              </p>
              <ol>
                {plan.upgrades.map((u) => (
                  <li key={u.text}>[cost {u.cost}] {u.text}<div className="why">{u.why}</div></li>
                ))}
              </ol>
              {chosen.length > 0 ? (
                <>
                  <table aria-label="Before and after">
                    <thead><tr><th></th><th>Before</th><th>After</th></tr></thead>
                    <tbody>
                      {["failed", "degraded"].map((name) => (
                        <tr key={name}>
                          <td className={name}>{name}</td>
                          <td>{before.length ? countOf(final.before, name) : "…"}</td>
                          <td>{after.length ? countOf(final.after, name) : "…"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <div className="row">
                    <button className={view === "before" ? "" : "quiet"} onClick={() => show("before")}>
                      Show before
                    </button>
                    <button className={view === "after" ? "" : "quiet"} onClick={() => show("after")}>
                      Show after
                    </button>
                  </div>
                </>
              ) : (
                <p className="why">Fail an asset to compare before and after.</p>
              )}
            </>
          )}

          <h2>What happened{showAfter ? " (with upgrades)" : ""}</h2>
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

          <h2>Edit scenario</h2>
          {readOnly && (
            <Unlock canUnlock={canUnlock} unlocked={unlocked} onChange={setUnlocked}
              onError={setError} />
          )}
          {city && (!readOnly || unlocked) && (
            <Editor key={scenario} scenario={scenario} editable={!!current?.editable} city={city}
              onSwitch={switchTo} onSaved={saved} onError={setError} />
          )}
        </aside>
      </main>
    </div>
  );
}
