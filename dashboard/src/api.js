const BASE = "http://127.0.0.1:8000";

async function request(path, body) {
  const options = body && {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  let response;
  try {
    response = await fetch(BASE + path, options);
  } catch {
    throw new Error("Can't reach the API. Is uvicorn running?");
  }
  if (!response.ok) throw new Error(`API error ${response.status}`);
  return response.json();
}

export const getCity = () => request("/city");
export const getRanking = (margin) => request(`/ranking?margin=${margin}`);
export const simulate = (assets, margin) => request("/simulate", { assets, margin });
export const optimize = (budget, margin) => request("/optimize", { budget, margin });
