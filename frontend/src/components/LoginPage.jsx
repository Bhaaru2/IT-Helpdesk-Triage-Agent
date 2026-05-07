import { useState } from "react";

const initialForm = {
  email: "",
  password: "",
  fullName: "",
  mode: "login",
};

export default function LoginPage({ authConfigured, error, onLogin, onSignUp, isBusy }) {
  const [form, setForm] = useState(initialForm);

  function updateField(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function selectMode(mode) {
    setForm((current) => ({ ...current, mode }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (!authConfigured) {
      await onLogin(form);
      return;
    }
    if (form.mode === "signup") {
      await onSignUp(form);
      return;
    }
    await onLogin(form);
  }

  return (
    <main className="login-shell">
      <section className="login-hero">
        <div className="login-copy">
          <p className="eyebrow">Unified Workspace</p>
          <h1>IT Helpdesk Triage Agent</h1>
          <p>One workspace for users to raise issues and for support teams to resolve them.</p>
        </div>

        <form className="login-card" onSubmit={handleSubmit}>
          {!authConfigured ? (
            <div className="banner banner-error">
              Supabase auth is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.
            </div>
          ) : (
            <div className="role-switch">
              <button
                className={form.mode === "login" ? "role-pill role-pill-active" : "role-pill"}
                onClick={() => selectMode("login")}
                type="button"
              >
                Sign In
              </button>
              <button
                className={form.mode === "signup" ? "role-pill role-pill-active" : "role-pill"}
                onClick={() => selectMode("signup")}
                type="button"
              >
                Sign Up
              </button>
            </div>
          )}

          {error ? <div className="banner banner-error">{error}</div> : null}

          {authConfigured ? (
            <>
              {form.mode === "signup" ? (
                <label className="field">
                  <span>Full Name</span>
                  <input
                    name="fullName"
                    onChange={updateField}
                    placeholder="Bhargavi Rao"
                    required
                    value={form.fullName}
                  />
                </label>
              ) : null}

              <label className="field">
                <span>Email</span>
                <input
                  name="email"
                  onChange={updateField}
                  placeholder="you@company.com"
                  required
                  type="email"
                  value={form.email}
                />
              </label>

              <label className="field">
                <span>Password</span>
                <input
                  name="password"
                  onChange={updateField}
                  placeholder="Enter your password"
                  required
                  type="password"
                  value={form.password}
                />
              </label>

              <button className="button button-primary login-button" type="submit">
                {isBusy ? "Please wait..." : form.mode === "signup" ? "Create User Account" : "Open Workspace"}
              </button>
            </>
          ) : null}

        </form>
      </section>
    </main>
  );
}
