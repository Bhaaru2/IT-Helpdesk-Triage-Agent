import { getStoredAccessToken } from "./supabase";

const API_BASE_URL = "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const accessToken = getStoredAccessToken();
  const headers = {
    "Content-Type": "application/json",
    ...(accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
    ...(options.headers || {}),
  };

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const validationError = Array.isArray(data.detail)
      ? data.detail.map((item) => item.msg).join(" ")
      : data.detail;
    throw new Error(data.details || validationError || data.error || "Request failed.");
  }
  return data;
}

export function listTickets() {
  return request("/tickets");
}

export function listUserTickets() {
  return request("/tickets");
}

export function getTicketDetails(ticketId) {
  return request(`/tickets/${ticketId}`);
}

export function createTicket(payload) {
  return request("/tickets", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function processTicket(payload) {
  return request("/process-ticket", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitReply(payload) {
  return request("/submit-reply", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function sendReplyEmail(payload) {
  return request("/send-reply-email", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function inviteEngineer(payload, accessToken) {
  return request("/invite-engineer", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify(payload),
  });
}

export function listEngineers(accessToken) {
  return request("/engineers", {
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });
}
