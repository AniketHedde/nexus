import cytoscape from "cytoscape";
import { useEffect, useRef } from "react";

const SECTORS = { power: "#f4b942", water: "#4ea8de", telecom: "#b185db", service: "#6fcf97" };
const EDGES = { power: "#d98c00", water: "#2b7bbd", data: "#8a5cc2" };
const STATES = { backup: "#ffe066", degraded: "#ff8c42", failed: "#e5383b" };

function positions(nodes) {
  const rows = {};
  nodes.forEach((n) => (rows[n.layer] ??= []).push(n.id));
  const result = {};
  Object.entries(rows).forEach(([layer, ids]) =>
    ids.forEach((id, i) => {
      result[id] = { x: ((i + 0.5) / ids.length) * 900, y: Number(layer) * 110 };
    })
  );
  return result;
}

export default function Network({ city, status, onToggle }) {
  const box = useRef(null);
  const graph = useRef(null);
  const toggle = useRef(onToggle);
  toggle.current = onToggle;

  useEffect(() => {
    const at = positions(city.nodes);
    const cy = cytoscape({
      container: box.current,
      elements: [
        ...city.nodes.map((n) => ({
          data: { id: n.id, colour: SECTORS[n.sector] },
          position: at[n.id],
        })),
        ...city.edges.map((e) => ({
          data: {
            id: `${e.supplier}-${e.consumer}-${e.carries}`,
            source: e.supplier,
            target: e.consumer,
            colour: EDGES[e.carries],
          },
        })),
      ],
      layout: { name: "preset", padding: 24 },
      style: [
        {
          selector: "node",
          style: {
            "background-color": "data(colour)",
            label: "data(id)",
            width: 46,
            height: 46,
            "font-size": 11,
            color: "#e8ecf4",
            "text-valign": "bottom",
            "text-margin-y": 4,
          },
        },
        {
          selector: "edge",
          style: {
            width: 1.2,
            opacity: 0.5,
            "line-color": "data(colour)",
            "target-arrow-color": "data(colour)",
            "target-arrow-shape": "triangle",
            "curve-style": "straight",
          },
        },
        ...Object.entries(STATES).map(([name, colour]) => ({
          selector: `node.${name}`,
          style: { "background-color": colour, "border-width": 3, "border-color": "#fff" },
        })),
      ],
    });
    cy.on("tap", "node", (event) => toggle.current(event.target.id()));
    graph.current = cy;
    return () => cy.destroy();
  }, [city]);

  useEffect(() => {
    graph.current.nodes().forEach((node) => {
      node.removeClass("backup degraded failed");
      if (status[node.id()]) node.addClass(status[node.id()]);
    });
  }, [city, status]);

  return <div className="network" ref={box} />;
}
