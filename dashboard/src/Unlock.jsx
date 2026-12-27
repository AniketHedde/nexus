import { useState } from "react";
import { lock, unlock } from "./api.js";

/** In the public demo, only someone with the owner's password can edit. */
export default function Unlock({ canUnlock, unlocked, onChange, onError }) {
  const [password, setPassword] = useState("");

  async function submit(event) {
    event.preventDefault();
    try {
      await unlock(password);
      setPassword("");
      onError("");
      onChange(true);
    } catch (error) {
      onError(error.message);
    }
  }

  if (unlocked) {
    return (
      <>
        <p className="why">
          Editing is unlocked. This free server loses changes when it sleeps or restarts.
        </p>
        <button className="quiet" onClick={() => { lock(); onChange(false); }}>Lock editing</button>
      </>
    );
  }
  return (
    <>
      <p className="why">Editing is locked in this public demo. Run NEXUS locally to change networks.</p>
      {canUnlock && (
        <form className="row" onSubmit={submit}>
          <input aria-label="Owner password" type="password" placeholder="Owner password"
            value={password} onChange={(e) => setPassword(e.target.value)} />
          <button disabled={!password}>Unlock</button>
        </form>
      )}
    </>
  );
}
