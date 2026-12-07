"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2, LogIn, MapPin, Phone, Truck, User } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { ApiError } from "@/lib/errors";
import { getShippingProfile, saveShippingProfile } from "@/lib/profile";

const DONE_PATH = "/browse";

// Optional onboarding (SPEC-085). Saved details are what the sales agent offers
// to ship to after payment, so the buyer only has to say "yes".
export default function OnboardingPage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [saving, setSaving] = useState<"save" | "skip" | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    getShippingProfile(user.id)
      .then((profile) => {
        setName(profile.recipient_name ?? "");
        setPhone(profile.phone ?? "");
        setAddress(profile.shipping_address ?? "");
      })
      .catch(() => undefined)
      .finally(() => setLoaded(true));
  }, [user]);

  async function submit(skip: boolean, event?: FormEvent) {
    event?.preventDefault();
    if (!user || saving) return;
    setSaving(skip ? "skip" : "save");
    setError("");
    try {
      await saveShippingProfile(
        user.id,
        skip
          ? { skip: true }
          : { recipient_name: name, phone, shipping_address: address },
      );
      router.replace(DONE_PATH);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : "Could not save your details.");
      setSaving(null);
    }
  }

  if (loading || (user && !loaded)) {
    return (
      <p className="flex items-center gap-2 text-ink">
        <Loader2 size={18} className="animate-spin" aria-hidden="true" />
        Loading…
      </p>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-md py-12">
        <h1 className="text-2xl font-bold text-ink">Sign in to continue</h1>
        <Link
          href="/login?next=%2Fonboarding"
          className="btn-primary mt-6 inline-flex items-center gap-2 px-5 py-2 font-semibold"
        >
          <LogIn size={16} aria-hidden="true" />
          Sign in
        </Link>
      </div>
    );
  }

  const hasAny = Boolean(name.trim() || phone.trim() || address.trim());

  return (
    <div className="mx-auto max-w-md py-12">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
        <Truck size={24} aria-hidden="true" />
        Where should we deliver?
      </h1>
      <p className="mt-1 mb-6 text-sm text-coffee">
        Save your delivery details once. After you pay, the sales agent asks you to
        confirm them instead of asking for each one. You can skip this step.
      </p>

      <form onSubmit={(event) => submit(false, event)} className="flex flex-col gap-4">
        {error && (
          <p
            role="alert"
            className="flex items-center gap-2 border border-bark bg-sand px-3 py-2 text-sm font-medium text-ink"
          >
            <AlertCircle size={16} aria-hidden="true" className="shrink-0" />
            {error}
          </p>
        )}

        <label>
          <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
            <User size={15} aria-hidden="true" />
            Recipient name
          </span>
          <input
            className="input-base"
            name="name"
            autoComplete="name"
            maxLength={100}
            value={name}
            placeholder="Full name"
            onChange={(event) => setName(event.target.value)}
          />
        </label>

        <label>
          <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
            <Phone size={15} aria-hidden="true" />
            Phone number
          </span>
          <input
            className="input-base"
            name="phone"
            type="tel"
            autoComplete="tel"
            maxLength={20}
            value={phone}
            placeholder="012-345 6789"
            onChange={(event) => setPhone(event.target.value)}
          />
        </label>

        <label>
          <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
            <MapPin size={15} aria-hidden="true" />
            Delivery address
          </span>
          <textarea
            className="input-base min-h-24"
            name="address"
            autoComplete="street-address"
            maxLength={500}
            rows={3}
            value={address}
            placeholder="Street, postcode, city, state"
            onChange={(event) => setAddress(event.target.value)}
          />
        </label>

        <div className="mt-2 flex flex-wrap gap-3">
          <button
            type="submit"
            disabled={!hasAny || saving !== null}
            className="btn-primary inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            {saving === "save" && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}
            Save details
          </button>
          <button
            type="button"
            onClick={() => submit(true)}
            disabled={saving !== null}
            className="btn-secondary inline-flex items-center gap-2 px-5 py-2 font-semibold"
          >
            {saving === "skip" && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}
            Skip for now
          </button>
        </div>
      </form>
    </div>
  );
}
