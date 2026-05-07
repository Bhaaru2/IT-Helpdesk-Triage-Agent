import { useEffect, useState } from "react";

import AcceptInvitePage from "./components/AcceptInvitePage";
import AdminPanel from "./components/AdminPanel";
import LoginPage from "./components/LoginPage";
import TicketComposer from "./components/TicketComposer";
import TicketDetails from "./components/TicketDetails";
import TicketList from "./components/TicketList";
import UserTicketDetails from "./components/UserTicketDetails";
import {
  createTicket,
  getTicketDetails,
  listTickets,
  listUserTickets,
  submitReply,
} from "./lib/api";
import {
  clearSupabaseAuthStorage,
  fetchProfileWithToken,
  fetchCurrentUserWithToken,
  insertProfileWithToken,
  isSupabaseConfigured,
  loadAuthSession,
  readAuthCallbackFromUrl,
  saveAuthSession,
  signInWithPassword,
  signUpWithPassword,
  updatePasswordWithToken,
} from "./lib/supabase";

export default function App() {
  const [tickets, setTickets] = useState([]);
  const [activeTicketId, setActiveTicketId] = useState("");
  const [ticketDetails, setTicketDetails] = useState(null);
  const [authSession, setAuthSession] = useState(null);
  const [inviteSession, setInviteSession] = useState(null);
  const [inviteError, setInviteError] = useState("");
  const [profile, setProfile] = useState(null);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [isAuthenticating, setIsAuthenticating] = useState(true);
  const [isCreating, setIsCreating] = useState(false);
  const [isLoadingTickets, setIsLoadingTickets] = useState(true);
  const [isSubmittingReply, setIsSubmittingReply] = useState(false);

  async function fetchProfile(userId, accessToken = authSession?.access_token) {
    if (!accessToken) {
      throw new Error("Missing auth token. Please sign in again.");
    }
    const data = await fetchProfileWithToken(userId, accessToken);
    setProfile(data);
    return data;
  }

  async function refreshTickets(selectedId = activeTicketId) {
    setIsLoadingTickets(true);
    try {
      const data =
        profile?.role === "user"
          ? await listUserTickets(profile.id)
          : await listTickets();

      setTickets(data.tickets);
      const nextId = selectedId || data.tickets[0]?.id || "";
      setActiveTicketId(nextId);
      if (nextId) {
        const details = await getTicketDetails(nextId);
        setTicketDetails(details);
      } else {
        setTicketDetails(null);
      }
      setError("");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setIsLoadingTickets(false);
    }
  }

  useEffect(() => {
    if (!isSupabaseConfigured) {
      setIsAuthenticating(false);
      return;
    }

    const authCallback = readAuthCallbackFromUrl();
    if (authCallback?.error) {
      setInviteError(authCallback.error);
      setIsAuthenticating(false);
      return;
    }
    if (authCallback?.session?.type === "invite" || authCallback?.session?.access_token) {
      setInviteSession(authCallback.session);
      setIsAuthenticating(false);
      return;
    }

    async function hydrateAuth() {
      try {
        const session = loadAuthSession();
        setAuthSession(session);
        if (session?.user?.id) {
          await fetchProfile(session.user.id, session.access_token);
        }
      } catch (authError) {
        setError(authError.message);
        clearSupabaseAuthStorage();
      } finally {
        setIsAuthenticating(false);
      }
    }

    hydrateAuth();
  }, []);

  async function handleAcceptInvite(password) {
    setIsAuthenticating(true);
    setError("");
    setMessage("");
    try {
      await updatePasswordWithToken(inviteSession.access_token, password);
      const user = await fetchCurrentUserWithToken(inviteSession.access_token);
      const session = {
        ...inviteSession,
        user,
      };
      saveAuthSession(session);
      setAuthSession(session);
      await fetchProfile(user.id, session.access_token);
      setInviteSession(null);
      setInviteError("");
      window.history.replaceState(null, "", window.location.pathname);
    } catch (acceptError) {
      setInviteError(acceptError.message);
    } finally {
      setIsAuthenticating(false);
    }
  }

  useEffect(() => {
    if (profile) {
      refreshTickets();
    } else {
      setTickets([]);
      setTicketDetails(null);
      setActiveTicketId("");
      setIsLoadingTickets(false);
    }
  }, [profile]);

  async function handleLogin(form) {
    if (!isSupabaseConfigured) {
      setError("Supabase auth is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.");
      return;
    }

    setIsAuthenticating(true);
    clearSupabaseAuthStorage();
    setError("");
    setMessage("");
    console.log("Attempting Supabase sign in", {
      email: form.email,
      authConfigured: isSupabaseConfigured,
    });

    try {
      const session = await signInWithPassword(form.email, form.password);
      console.log("Supabase sign in completed", {
        email: form.email,
        error: null,
      });

      setAuthSession(session);
      if (session.user) {
        const signedInProfile = await fetchProfile(session.user.id, session.access_token);
        console.log("Supabase sign in routed", {
          userId: session.user.id,
          role: signedInProfile.role,
        });
      }
    } catch (authError) {
      setError(authError.message);
      clearSupabaseAuthStorage();
    } finally {
      setIsAuthenticating(false);
    }
  }

  async function handleSignUp(form) {
    if (!isSupabaseConfigured) {
      setError("Supabase auth is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.");
      return;
    }

    setIsAuthenticating(true);
    setError("");
    setMessage("");
    console.log("Attempting Supabase sign up", {
      email: form.email,
      authConfigured: isSupabaseConfigured,
    });

    const data = await signUpWithPassword(form.email, form.password, form.fullName).catch((signUpError) => ({
      error: signUpError,
    }));
    console.log("Supabase sign up completed", {
      email: form.email,
      error: data.error?.message ?? null,
      userId: data?.user?.id ?? null,
    });

    if (data.error) {
      setError(data.error.message);
      setIsAuthenticating(false);
      return;
    }

    if (data.user) {
      if (!data.access_token) {
        setMessage("Account created. Check your email to confirm your account, then sign in.");
        setIsAuthenticating(false);
        return;
      }

      await insertProfileWithToken(
        {
          id: data.user.id,
          full_name: form.fullName,
          email: form.email,
          role: "user",
        },
        data.access_token,
      );
      saveAuthSession(data);
      setAuthSession(data);
      await fetchProfile(data.user.id, data.access_token);
    }

    setMessage("Account created. If email confirmation is enabled, verify it and then sign in.");
    setError("");
    setIsAuthenticating(false);
  }

  async function handleLogout() {
    if (!isSupabaseConfigured) {
      setProfile(null);
      setMessage("");
      setError("Supabase auth is not configured. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.");
      return;
    }

    clearSupabaseAuthStorage();
    setAuthSession(null);
    setProfile(null);
    setTickets([]);
    setTicketDetails(null);
    setActiveTicketId("");
    setMessage("");
    setError("");

    clearSupabaseAuthStorage();
    window.location.reload();
  }

  async function handleSelectTicket(ticketId) {
    setActiveTicketId(ticketId);
    try {
      const details = await getTicketDetails(ticketId);
      setTicketDetails(details);
      setError("");
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function handleCreateTicket(payload) {
    setIsCreating(true);
    try {
      const data = await createTicket({
        ...payload,
        raised_by: profile.id,
      });
      if (data.triage_error) {
        setMessage(
          `Created ${data.ticket.ticket_number}, but automatic triage needs attention: ${data.triage_error}`,
        );
      } else {
        setMessage(`Created ${data.ticket.ticket_number} and triaged it automatically.`);
      }
      setError("");
      await refreshTickets(data.ticket.id);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setIsCreating(false);
    }
  }

  async function handleSubmitReply(payload) {
    setIsSubmittingReply(true);
    try {
      const data = await submitReply(payload);
      if (data.email_delivery) {
        setMessage("Engineer reply saved, marked as sent, and the ticket is now in Replied status.");
      } else if (data.email_error) {
        setMessage(`Reply saved, but automatic email delivery failed: ${data.email_error}`);
      } else {
        setMessage("Engineer reply saved and the ticket is now in Replied status.");
      }
      setError("");
      await refreshTickets(payload.ticket_id);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setIsSubmittingReply(false);
    }
  }

  if (inviteSession || inviteError) {
    return (
      <AcceptInvitePage
        authError={inviteError}
        isBusy={isAuthenticating}
        onAccept={handleAcceptInvite}
      />
    );
  }

  if (isAuthenticating && !authSession && !profile) {
    return (
      <LoginPage
        authConfigured={isSupabaseConfigured}
        error={error}
        isBusy
        onLogin={handleLogin}
        onSignUp={handleSignUp}
      />
    );
  }

  if (!authSession || !profile) {
    return (
      <LoginPage
        authConfigured={isSupabaseConfigured}
        error={error}
        isBusy={isAuthenticating}
        onLogin={handleLogin}
        onSignUp={handleSignUp}
      />
    );
  }

  const isUserView = profile.role === "user";
  const isAdminView = profile.role === "admin";
  const isSupportView = profile.role === "engineer" || profile.role === "admin";

  if (!isUserView && !isSupportView) {
    return (
      <LoginPage
        authConfigured={isSupabaseConfigured}
        error={`Unsupported profile role "${profile.role}". Expected user, engineer, or admin.`}
        isBusy={false}
        onLogin={handleLogin}
        onSignUp={handleSignUp}
      />
    );
  }

  return (
    <main className="app-shell">
      <section className="hero">
        <div>
          <p className="eyebrow">{isUserView ? "User Interface" : "Support Interface"}</p>
          <h1>{isUserView ? "Track and Raise Tickets" : "Support Triage Console"}</h1>
          <p className="hero-copy">
            {isUserView
              ? "Raise new tickets, follow their triage progress, and read the latest support response from one place."
              : "Review auto-triaged tickets, inspect AI classification, and send polished final responses back to users."}
          </p>
        </div>
        <div className="hero-metrics">
          <div className="metric-card">
            <span className="metric-value">{tickets.length}</span>
            <span className="metric-label">{isUserView ? "Your tickets" : "Tickets loaded"}</span>
          </div>
          <div className="metric-card">
            <span className="metric-value">{(profile.full_name || profile.email || "User").split(" ")[0]}</span>
            <span className="metric-label">{isUserView ? "Signed in user" : "Signed in support"}</span>
          </div>
        </div>
      </section>

      <div className="session-bar">
        <span className="muted">
          Signed in as {profile.full_name || profile.email} ({profile.email})
        </span>
        <button className="button" onClick={handleLogout} type="button">
          Log Out
        </button>
      </div>

      {message ? <div className="banner banner-success">{message}</div> : null}
      {error ? <div className="banner banner-error">{error}</div> : null}

      <section className="dashboard-grid">
        <div className="left-column">
          {isAdminView ? <AdminPanel accessToken={authSession?.access_token} /> : null}
          {isUserView ? <TicketComposer isCreating={isCreating} onCreate={handleCreateTicket} /> : null}
          <section className="panel panel-soft">
            <div className="panel-header">
              <p className="eyebrow">Backend Status</p>
              <h2>{isLoadingTickets ? "Syncing..." : "Connected to FastAPI"}</h2>
            </div>
            <p className="muted">
              {isUserView
                ? "Your portal is powered by the FastAPI agent layer and shows the tickets created in this browser session."
                : "The support console talks only to your FastAPI REST layer, not directly to Supabase."}
            </p>
          </section>
        </div>

        <TicketList
          activeTicketId={activeTicketId}
          emptyMessage={
            isUserView
              ? "No tickets yet. Raise one to see it tracked here."
              : "No tickets are available in the support queue yet."
          }
          eyebrow={isUserView ? "My Tickets" : "Support Queue"}
          onSelect={handleSelectTicket}
          tickets={tickets}
          title={isUserView ? "Your Tickets" : "Tickets"}
        />

        {isUserView ? (
          <UserTicketDetails details={ticketDetails} />
        ) : (
          <TicketDetails
            currentProfile={profile}
            details={ticketDetails}
            isSubmittingReply={isSubmittingReply}
            onSubmitReply={handleSubmitReply}
          />
        )}
      </section>
    </main>
  );
}
