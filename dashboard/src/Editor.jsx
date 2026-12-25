import { useState } from "react";
import { createScenario, deleteScenario, getScenario, updateScenario } from "./api.js";

const RESOURCES = ["power", "water", "data"];
// asset type -> sector, as in nexus/model.py
const KINDS = {
  power_plant: "power", substation: "power",
  treatment_plant: "water", pump: "water",
  exchange: "telecom", cell_tower: "telecom",
  hospital: "service", fire_station: "service",
};
const label = (e) => `${e.supplier} → ${e.consumer} (${e.carries})`;

/** Copy a scenario, then add or remove assets and dependencies. Each change is saved. */
export default function Editor({ scenario, editable, city, onSwitch, onSaved, onError }) {
  const [name, setName] = useState("");
  const [supplier, setSupplier] = useState("");
  const [consumer, setConsumer] = useState("");
  const [carries, setCarries] = useState("power");
  const [edge, setEdge] = useState("");
  const [busy, setBusy] = useState(false);
  const [assetId, setAssetId] = useState("");
  const [kind, setKind] = useState("substation");
  const [backup, setBackup] = useState(0);
  const [asset, setAsset] = useState("");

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

  // `edit` takes the saved network and returns the new nodes and/or edges.
  const change = (edit, removed) =>
    act(async () => {
      const { description, nodes, edges } = await getScenario(scenario);
      await updateScenario(scenario, { description, nodes, edges, ...edit({ nodes, edges }) });
      await onSaved(removed);
    });

  const addAsset = () =>
    change(({ nodes }) => ({
      nodes: [...nodes, { id: assetId, kind, sector: KINDS[kind], backup_hours: backup }],
    })).then(() => setAssetId(""));

  // Removing an asset also removes every dependency that touches it.
  const removeAsset = () => {
    change(({ nodes, edges }) => ({
      nodes: nodes.filter((n) => n.id !== asset),
      edges: edges.filter((e) => e.supplier !== asset && e.consumer !== asset),
    }), asset);
    setAsset("");
    setEdge("");
    setSupplier("");
    setConsumer("");
  };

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
        <input aria-label="New asset name" placeholder="NEW-ASSET" maxLength={12} value={assetId}
          onChange={(e) => setAssetId(e.target.value.toUpperCase().replace(/[^A-Z0-9_-]/g, ""))} />
        <select aria-label="Type" value={kind} onChange={(e) => setKind(e.target.value)}>
          {Object.keys(KINDS).map((k) => <option key={k} value={k}>{k.replace("_", " ")}</option>)}
        </select>
        <label className="why">
          backup h
          <input aria-label="Backup hours" type="number" min="0" max="72" value={backup}
            onChange={(e) => setBackup(Math.max(0, Math.round(Number(e.target.value))))} />
        </label>
        <button disabled={busy || !assetId} onClick={addAsset}>Add asset</button>
      </div>
      <div className="row">
        {assetPicker(asset, setAsset, "Asset")}
        <button disabled={busy || !asset} onClick={removeAsset}>Remove asset</button>
      </div>
      <div className="row">
        {assetPicker(supplier, setSupplier, "Supplier")}
        {assetPicker(consumer, setConsumer, "Consumer")}
        <select aria-label="Resource" value={carries} onChange={(e) => setCarries(e.target.value)}>
          {RESOURCES.map((r) => <option key={r}>{r}</option>)}
        </select>
        <button disabled={busy || !supplier || !consumer}
          onClick={() => change(({ edges }) => ({ edges: [...edges, { supplier, consumer, carries }] }))}>
          Add link
        </button>
      </div>
      <div className="row">
        <select aria-label="Dependency" value={edge} onChange={(e) => setEdge(e.target.value)}>
          <option value="">Dependency…</option>
          {city.edges.map((e) => <option key={label(e)}>{label(e)}</option>)}
        </select>
        <button disabled={busy || !edge}
          onClick={() => {
            change(({ edges }) => ({ edges: edges.filter((e) => label(e) !== edge) }));
            setEdge("");
          }}>
          Remove link
        </button>
        <button className="danger" disabled={busy} onClick={remove}>Delete scenario</button>
      </div>
    </>
  );
}
