import { createClient } from "@supabase/supabase-js";

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL;
const supabaseAnonKey = import.meta.env.VITE_SUPABASE_ANON_KEY;
const supabaseStorageKey = supabaseUrl
  ? `sb-${new URL(supabaseUrl).hostname.split(".")[0]}-auth-token`
  : "supabase-auth-token";
const appSessionKey = `${supabaseStorageKey}-app-session`;
const AUTH_REQUEST_TIMEOUT_MS = 10000;

function clearStorage(storage) {
  if (!storage) {
    return;
  }

  Object.keys(storage)
    .filter((key) => key === supabaseStorageKey || (key.startsWith("sb-") && key.includes("auth-token")))
    .forEach((key) => storage.removeItem(key));
}

export const isSupabaseConfigured = Boolean(supabaseUrl && supabaseAnonKey);
export const supabase = isSupabaseConfigured
  ? createClient(supabaseUrl, supabaseAnonKey, {
      auth: {
        storageKey: supabaseStorageKey,
        lock: async (_name, _acquireTimeout, fn) => fn(),
      },
    })
  : null;

export function clearSupabaseAuthStorage() {
  clearStorage(window.localStorage);
  clearStorage(window.sessionStorage);
  window.localStorage.removeItem(appSessionKey);
}

async function authRequest(path, body) {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), AUTH_REQUEST_TIMEOUT_MS);

  const response = await fetch(`${supabaseUrl}/auth/v1/${path}`, {
    method: "POST",
    signal: controller.signal,
    headers: {
      apikey: supabaseAnonKey,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(body),
  }).catch((error) => {
    if (error.name === "AbortError") {
      throw new Error("Supabase auth took too long to respond. Please try again.");
    }
    throw error;
  });
  window.clearTimeout(timeoutId);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error_description || data.msg || data.message || data.error || "Supabase auth failed.");
  }
  return data;
}

export async function signInWithPassword(email, password) {
  const session = await authRequest("token?grant_type=password", { email, password });
  saveAuthSession(session);
  return session;
}

export async function signUpWithPassword(email, password, fullName) {
  return authRequest("signup", {
    email,
    password,
    data: {
      full_name: fullName,
    },
  });
}

export function saveAuthSession(session) {
  window.localStorage.setItem(appSessionKey, JSON.stringify(session));
}

export function loadAuthSession() {
  const rawSession = window.localStorage.getItem(appSessionKey);
  if (!rawSession) {
    return null;
  }

  try {
    const session = JSON.parse(rawSession);
    if (!session?.access_token || !session?.user?.id) {
      clearSupabaseAuthStorage();
      return null;
    }
    if (session.expires_at && session.expires_at * 1000 <= Date.now()) {
      clearSupabaseAuthStorage();
      return null;
    }
    return session;
  } catch {
    clearSupabaseAuthStorage();
    return null;
  }
}

export function getStoredAccessToken() {
  return loadAuthSession()?.access_token || null;
}

export function readAuthCallbackFromUrl() {
  const params = new URLSearchParams(window.location.hash.replace(/^#/, ""));
  if (params.get("error")) {
    return {
      error: params.get("error_description") || params.get("error") || "The auth link is invalid.",
    };
  }
  if (!params.get("access_token")) {
    return null;
  }

  return {
    session: {
      access_token: params.get("access_token"),
      refresh_token: params.get("refresh_token"),
      expires_at: Number(params.get("expires_at")) || Math.floor(Date.now() / 1000) + Number(params.get("expires_in") || 3600),
      token_type: params.get("token_type") || "bearer",
      type: params.get("type"),
    },
  };
}

export async function fetchCurrentUserWithToken(accessToken) {
  const response = await fetch(`${supabaseUrl}/auth/v1/user`, {
    headers: {
      apikey: supabaseAnonKey,
      Authorization: `Bearer ${accessToken}`,
    },
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.message || data.msg || data.error || "Failed to read invited user.");
  }
  return data;
}

export async function updatePasswordWithToken(accessToken, password) {
  const response = await fetch(`${supabaseUrl}/auth/v1/user`, {
    method: "PUT",
    headers: {
      apikey: supabaseAnonKey,
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ password }),
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.message || data.msg || data.error || "Failed to set password.");
  }
  return data;
}

export async function fetchProfileWithToken(userId, accessToken) {
  const response = await fetch(
    `${supabaseUrl}/rest/v1/profiles?select=id,full_name,email,role,team&id=eq.${encodeURIComponent(userId)}`,
    {
      headers: {
        apikey: supabaseAnonKey,
        Authorization: `Bearer ${accessToken}`,
      },
    },
  );
  const data = await response.json().catch(() => []);
  if (!response.ok) {
    throw new Error(data.message || data.details || "Failed to fetch profile.");
  }
  if (!data[0]) {
    throw new Error("No profile row found for this signed-in user. Ask an admin to create your profile.");
  }
  return data[0];
}

export async function insertProfileWithToken(profile, accessToken) {
  const response = await fetch(`${supabaseUrl}/rest/v1/profiles`, {
    method: "POST",
    headers: {
      apikey: supabaseAnonKey,
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
      Prefer: "return=representation",
    },
    body: JSON.stringify(profile),
  });
  const data = await response.json().catch(() => []);
  if (!response.ok) {
    throw new Error(data.message || data.details || "Failed to create profile.");
  }
  return data[0];
}
