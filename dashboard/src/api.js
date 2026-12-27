// The dev server talks to uvicorn; a built dashboard is served by the API itself.
const BASE =
  import.meta.env?.VITE_API_URL ?? (import.meta.env?.DEV ? "http://127.0.0.1:8000" : "");

// Kept in memory only, so reloading the page locks editing again.
let password = "";

async function request(path, body, method = body ? "POST" : "GET") {
  let response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers: {
        ...(body && { "Content-Type": "application/json" }),
        ...(password && method !== "GET" && { "X-Edit-Password": password }),
      },
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the API. Is uvicorn running?");
  }
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    throw new Error(typeof detail === "string" ? detail : `API error ${response.status}`);
  }
  return response.status === 204 ? null : response.json();
}

const q = encodeURIComponent;

export const getConfig = () => request("/config");
export async function unlock(given) {
  password = given;
  try {
    await request("/unlock", {});
  } catch (error) {
    password = "";
    throw error;
  }
}
export const lock = () => (password = "");
export const getScenarios = () => request("/scenarios");
export const getScenario = (name) => request(`/scenarios/${q(name)}`);
export const createScenario = (body) => request("/scenarios", body);
export const updateScenario = (name, body) => request(`/scenarios/${q(name)}`, body, "PUT");
export const deleteScenario = (name) => request(`/scenarios/${q(name)}`, undefined, "DELETE");
export const getCity = (scenario) => request(`/city?scenario=${q(scenario)}`);
export const getRanking = (margin, scenario) =>
  request(`/ranking?margin=${margin}&scenario=${q(scenario)}`);
export const simulate = (assets, margin, scenario, upgrades = []) =>
  request("/simulate", { assets, margin, scenario, upgrades });
export const optimize = (budget, margin, scenario) =>
  request("/optimize", { budget, margin, scenario });
