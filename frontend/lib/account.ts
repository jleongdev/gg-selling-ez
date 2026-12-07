// Account settings (backend/domains/identity/routes.py). Email and password
// changes need the current password; an email change takes effect only after
// the confirmation link (Supabase mails it).

import { api } from "./api";
import { readCsrfToken } from "./csrf";
import { API_URL } from "./env";
import { ApiError } from "./errors";

const userPath = (userId: string, rest: string) => `/user/${encodeURIComponent(userId)}/${rest}`;

// PUT /user/{id}/profile is multipart (it also takes an avatar file).
export async function updateDisplayName(
  userId: string,
  displayName: string,
): Promise<{ display_name: string | null }> {
  const form = new FormData();
  form.set("display_name", displayName);
  const headers: Record<string, string> = {};
  const csrf = readCsrfToken();
  if (csrf) headers["X-CSRF-Token"] = csrf;
  const response = await fetch(`${API_URL}${userPath(userId, "profile")}`, {
    method: "PUT",
    headers,
    credentials: "include",
    body: form,
  });
  if (!response.ok) {
    let detail: unknown = null;
    try {
      detail = (await response.json())?.detail ?? null;
    } catch {
      // Status alone is enough.
    }
    throw new ApiError(response.status, detail);
  }
  return response.json();
}

export function changePassword(
  userId: string,
  currentPassword: string,
  newPassword: string,
): Promise<{ message: string }> {
  return api(userPath(userId, "password"), {
    method: "PUT",
    body: { current_password: currentPassword, new_password: newPassword },
  });
}

export function changeEmail(
  userId: string,
  newEmail: string,
  currentPassword: string,
): Promise<{ email: string; confirmation_required: boolean }> {
  return api(userPath(userId, "email"), {
    method: "PUT",
    body: { new_email: newEmail, current_password: currentPassword },
  });
}
