// Saved delivery details (SPEC-085, backend/domains/identity/routes.py).

import { api } from "./api";

export interface ShippingProfile {
  recipient_name: string | null;
  phone: string | null;
  shipping_address: string | null;
  onboarded: boolean;
}

export interface ShippingProfileInput {
  recipient_name?: string;
  phone?: string;
  shipping_address?: string;
  skip?: boolean;
}

// GET /user/{user_id}/shipping-profile
export function getShippingProfile(userId: string): Promise<ShippingProfile> {
  return api<ShippingProfile>(`/user/${encodeURIComponent(userId)}/shipping-profile`);
}

// PUT /user/{user_id}/shipping-profile — blank fields are not written.
export function saveShippingProfile(
  userId: string,
  input: ShippingProfileInput,
): Promise<ShippingProfile> {
  return api<ShippingProfile>(`/user/${encodeURIComponent(userId)}/shipping-profile`, {
    method: "PUT",
    body: input,
  });
}
