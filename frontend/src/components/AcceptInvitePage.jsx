import { useState } from "react";

export default function AcceptInvitePage({ authError, isBusy, onAccept }) {
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    await onAccept(password);
  }

  return (
    <main className="login-shell">
      <section className="login-hero">
        <div className="login-copy">
          <p className="eyebrow">Engineer Invite</p>
          <h1>Finish setting up your account</h1>
          <p>Create a password to accept the support portal invitation.</p>
        </div>

        <form className="login-card" onSubmit={handleSubmit}>
          {authError ? <div className="banner banner-error">{authError}</div> : null}
          {error ? <div className="banner banner-error">{error}</div> : null}

          {!authError ? (
            <>
              <label className="field">
                <span>Password</span>
                <input
                  name="password"
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Create a password"
                  required
                  type="password"
                  value={password}
                />
              </label>

              <label className="field">
                <span>Confirm Password</span>
                <input
                  name="confirmPassword"
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  placeholder="Confirm your password"
                  required
                  type="password"
                  value={confirmPassword}
                />
              </label>

              <button className="button button-primary login-button" disabled={isBusy} type="submit">
                {isBusy ? "Please wait..." : "Accept invite"}
              </button>
            </>
          ) : null}
        </form>
      </section>
    </main>
  );
}
