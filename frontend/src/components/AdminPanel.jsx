import { useEffect, useState } from "react";

import { inviteEngineer, listEngineers } from "../lib/api";

export default function AdminPanel({ accessToken }) {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [engineers, setEngineers] = useState([]);
  const [isLoadingEngineers, setIsLoadingEngineers] = useState(false);
  const [isInviting, setIsInviting] = useState(false);

  async function refreshEngineers() {
    if (!accessToken) {
      return;
    }

    setIsLoadingEngineers(true);
    try {
      const data = await listEngineers(accessToken);
      setEngineers(data.engineers);
    } catch (engineerError) {
      setError(engineerError.message);
    } finally {
      setIsLoadingEngineers(false);
    }
  }

  useEffect(() => {
    refreshEngineers();
    const refreshInterval = window.setInterval(refreshEngineers, 15000);
    return () => window.clearInterval(refreshInterval);
  }, [accessToken]);

  async function handleSubmit(event) {
    event.preventDefault();
    setIsInviting(true);
    setMessage("");
    setError("");

    try {
      if (!accessToken) {
        throw new Error("You must be signed in as an admin to invite engineers.");
      }

      const result = await inviteEngineer({ email }, accessToken);
      setMessage(result.message);
      setEmail("");
      await refreshEngineers();
    } catch (inviteError) {
      setError(inviteError.message);
    } finally {
      setIsInviting(false);
    }
  }

  return (
    <section className="panel panel-soft">
      <div className="panel-header">
        <p className="eyebrow">Admin</p>
        <h2>Invite engineer</h2>
      </div>

      {message ? <div className="banner banner-success">{message}</div> : null}
      {error ? <div className="banner banner-error">{error}</div> : null}

      <form className="composer-form" onSubmit={handleSubmit}>
        <label className="field">
          <span>Email</span>
          <input
            name="engineerEmail"
            onChange={(event) => setEmail(event.target.value)}
            placeholder="engineer@company.com"
            required
            type="email"
            value={email}
          />
        </label>

        <button className="button button-primary" disabled={isInviting} type="submit">
          {isInviting ? "Inviting..." : "Invite engineer"}
        </button>
      </form>

      <div className="engineer-list">
        <div className="panel-header">
          <p className="eyebrow">Engineers</p>
          <button className="button button-compact" disabled={isLoadingEngineers} onClick={refreshEngineers} type="button">
            {isLoadingEngineers ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        {engineers.length ? (
          engineers.map((engineer) => (
            <div className="engineer-row" key={engineer.id}>
              <div>
                <strong>{engineer.full_name || engineer.email}</strong>
                <p className="muted">{engineer.email}</p>
              </div>
              <span className={`status ${engineer.invite_status === "accepted" ? "status-open" : "status-assigned"}`}>
                {engineer.invite_status === "accepted" ? "Accepted" : "Invited"}
              </span>
            </div>
          ))
        ) : (
          <p className="muted">{isLoadingEngineers ? "Loading engineers..." : "No engineer invites yet."}</p>
        )}
      </div>
    </section>
  );
}
