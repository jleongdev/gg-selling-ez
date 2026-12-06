"use client";

import { useEffect } from "react";
import { API_URL } from "@/lib/env";

// Supabase falls back to the Site URL (this homepage) when an email link's
// redirect target is not on its allowlist, so a confirmation can land here as
// `/?code=…`. Only the API can redeem that code (the PKCE verifier sits in its
// httpOnly sign-up cookie), so hand it over. The code is single-use and the
// callback strips it from the URL it redirects to.
export function AuthCodeForwarder() {
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    const tokenHash = params.get("token_hash");
    const type = params.get("type");
    const forward = new URLSearchParams();
    if (code) forward.set("code", code);
    else if (tokenHash && type) {
      forward.set("token_hash", tokenHash);
      forward.set("type", type);
    } else return;
    window.location.replace(`${API_URL}/auth/callback?${forward}`);
  }, []);
  return null;
}
