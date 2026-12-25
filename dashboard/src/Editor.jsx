import { useState } from "react";
import { createScenario, deleteScenario, getScenario, updateScenario } from "./api.js";

const RESOURCES = ["power", "water", "data"];
const label = (e) => `${e.supplier} → ${e.consumer} (${e.carries})`;

/** Copy a scenario, then add or remove dependencies. Each change is saved. */
export default function Editor({ scenario, editable, city, onSwitch, onSaved, onError }) {
  const [name, setName] = useState("");
  const [supplier, setSupplier] = useState("");
  const [consumer, setConsumer] = useState("");
  const [carries, setCarries] = useState("power");
  const [edge, setEdge] = useState("");
  const [busy, setBusy] = useState(false);

  async function act(work) {
    setBusy(true);
    try {
      await work();
      onError("");
    } catch (e) {
      onError(e.message);
    } finally {
      setBusy(false);
    }
  }

  const copy = () =>
    act(async () => {
      const source = await getScenario(scenario);
      await createScenario({
        name,
        description: `Copy of ${scenario}`,
        nodes: source.nodes,
        edges: source.edges,
      });
      setName("");
      await onSwitch(name);
    });

  const change = (edit) =>
    act(async () => {
      const source = await getScenario(scenario);
      await updateScenario(scenario, {
        description: source.description,
        nodes: source.nodes,
        edges: edit(source.edges),
      });
      await onSaved();
    });

  const remove = () =>
    act(async () => {
      await deleteScenario(scenario);
      await onSwitch("default");
    });

  const ids = city.nodes.map((n) => n.id);
  const assetPicker = (value, set, title) => (
    <select aria-label={title} value={value} onChange={(e) => set(e.target.value)}>
      <option value="">{title}…</option>
      {ids.map((id) => <option key={id}>{id}</option>)}
    </select>
  );

  if (!editable) {
    return (
      <div className="row">
        <span className="why">Built-in scenario. Copy it to make changes.</span>
        <input aria-label="Name of copy" placeholder="name-of-copy" value={name}
          onChange={(e) => setName(e.target.value.toLowerCase())} />
        <button disabled={busy || !name} onClick={copy}>Copy</button>
      </div>
    );
  }

  return (
    <>
      <div className="row">
        {assetPicker(supplier, setSupplier, "Supplier")}
        {assetPicker(consumer, setConsumer, "Consumer")}
        <select aria-label="Resource" value={carries} onChange={(e) => setCarries(e.target.value)}>
          {RESOURCES.map((r) => <option key={r}>{r}</option>)}
        </select>
        <button disabled={busy || !supplier || !consumer}
          onClick={() => change((edges) => [...edges, { supplier, consumer, carries }])}>
          Add
        </button>
      </div>
      <div className="row">
        <select aria-label="Dependency" value={edge} onChange={(e) => setEdge(e.target.value)}>
          <option value="">Dependency…</option>
          {city.edges.map((e) => <option key={label(e)}>{label(e)}</option>)}
        </select>
        <button disabled={busy || !edge}
          onClick={() => { change((edges) => edges.filter((e) => label(e) !== edge)); setEdge(""); }}>
          Remove
        </button>
        <button className="danger" disabled={busy} onClick={remove}>Delete scenario</button>
      </div>
    </>
  );
}
