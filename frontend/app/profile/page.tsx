"use client";

import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle,
  KeyRound,
  Loader2,
  LogIn,
  Mail,
  MapPin,
  Phone,
  Truck,
  User,
  UserCircle,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { changeEmail, changePassword, updateDisplayName } from "@/lib/account";
import { ApiError } from "@/lib/errors";
import { useToast } from "@/lib/toast";
import { getShippingProfile, saveShippingProfile } from "@/lib/profile";

type Feedback = { kind: "ok" | "error"; text: string } | null;

function errorText(caught: unknown, fallback: string): string {
  return caught instanceof ApiError ? caught.message : fallback;
}

function Notice({ feedback }: { feedback: Feedback }) {
  if (!feedback) return null;
  const Icon = feedback.kind === "ok" ? CheckCircle : AlertCircle;
  return (
    <p
      role={feedback.kind === "error" ? "alert" : "status"}
      className="flex items-start gap-2 border border-tan bg-cream px-3 py-2 text-sm text-ink"
    >
      <Icon size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
      {feedback.text}
    </p>
  );
}

function Section({
  icon,
  title,
  description,
  children,
}: {
  icon: ReactNode;
  title: string;
  description: string;
  children: ReactNode;
}) {
  return (
    <section className="border border-tan bg-sand p-5">
      <h2 className="flex items-center gap-2 text-lg font-bold text-ink">
        {icon}
        {title}
      </h2>
      <p className="mt-1 mb-4 text-sm text-coffee">{description}</p>
      {children}
    </section>
  );
}

function Field({
  icon,
  label,
  children,
}: {
  icon: ReactNode;
  label: string;
  children: ReactNode;
}) {
  return (
    <label className="block">
      <span className="mb-1 flex items-center gap-1 text-sm font-semibold text-ink">
        {icon}
        {label}
      </span>
      {children}
    </label>
  );
}

function SaveButton({ busy, disabled, children }: { busy: boolean; disabled?: boolean; children: ReactNode }) {
  return (
    <button
      type="submit"
      disabled={busy || disabled}
      className="btn-primary inline-flex items-center gap-2 px-5 py-2 font-semibold"
    >
      {busy && <Loader2 size={16} className="animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
}

// --- Name ---------------------------------------------------------------------

function NameSection({ userId, initial }: { userId: string; initial: string }) {
  const { refresh } = useAuth();
  const [name, setName] = useState(initial);
  const [saved, setSaved] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      await updateDisplayName(userId, name.trim());
      setSaved(name.trim());
      await refresh();
      setFeedback({ kind: "ok", text: "Name saved." });
    } catch (caught) {
      setFeedback({ kind: "error", text: errorText(caught, "Could not save your name.") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section
      icon={<User size={20} aria-hidden="true" />}
      title="Name"
      description="Shown in your account menu and in chats with the sales agent."
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <Notice feedback={feedback} />
        <Field icon={<User size={15} aria-hidden="true" />} label="Display name">
          <input
            className="input-base"
            name="display_name"
            autoComplete="name"
            maxLength={50}
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
        </Field>
        <div>
          <SaveButton busy={busy} disabled={name.trim() === saved.trim()}>
            Save name
          </SaveButton>
        </div>
      </form>
    </Section>
  );
}

// --- Delivery details ---------------------------------------------------------

function DeliverySection({ userId }: { userId: string }) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [loaded, setLoaded] = useState(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);

  useEffect(() => {
    getShippingProfile(userId)
      .then((profile) => {
        setName(profile.recipient_name ?? "");
        setPhone(profile.phone ?? "");
        setAddress(profile.shipping_address ?? "");
      })
      .catch(() => undefined)
      .finally(() => setLoaded(true));
  }, [userId]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      await saveShippingProfile(userId, {
        recipient_name: name,
        phone,
        shipping_address: address,
      });
      setFeedback({ kind: "ok", text: "Delivery details saved." });
    } catch (caught) {
      setFeedback({ kind: "error", text: errorText(caught, "Could not save your delivery details.") });
    } finally {
      setBusy(false);
    }
  }

  return (
    <Section
      icon={<Truck size={20} aria-hidden="true" />}
      title="Delivery details"
      description="After you pay, the sales agent asks you to confirm these instead of asking for each one."
    >
      {!loaded ? (
        <p className="flex items-center gap-2 text-sm text-coffee">
          <Loader2 size={16} className="animate-spin" aria-hidden="true" />
          Loading…
        </p>
      ) : (
        <form onSubmit={onSubmit} className="flex flex-col gap-3">
          <Notice feedback={feedback} />
          <Field icon={<User size={15} aria-hidden="true" />} label="Recipient name">
            <input
              className="input-base"
              autoComplete="name"
              maxLength={100}
              value={name}
              placeholder="Full name"
              onChange={(event) => setName(event.target.value)}
            />
          </Field>
          <Field icon={<Phone size={15} aria-hidden="true" />} label="Phone number">
            <input
              className="input-base"
              type="tel"
              autoComplete="tel"
              maxLength={20}
              value={phone}
              placeholder="012-345 6789"
              onChange={(event) => setPhone(event.target.value)}
            />
          </Field>
          <Field icon={<MapPin size={15} aria-hidden="true" />} label="Delivery address">
            <textarea
              className="input-base min-h-24"
              autoComplete="street-address"
              maxLength={500}
              rows={3}
              value={address}
              placeholder="Street, postcode, city, state"
              onChange={(event) => setAddress(event.target.value)}
            />
          </Field>
          <div>
            <SaveButton busy={busy}>Save delivery details</SaveButton>
          </div>
        </form>
      )}
    </Section>
  );
}

// --- Email --------------------------------------------------------------------

function EmailSection({ userId, email }: { userId: string; email: string }) {
  const [open, setOpen] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setFeedback(null);
    try {
      const result = await changeEmail(userId, newEmail.trim(), password);
      setFeedback({
        kind: "ok",
        text: `We sent a confirmation link to ${result.email}. Your email stays ${email} until you open it. If your current inbox also gets a link, confirm that one too.`,
      });
      setOpen(false);
      setNewEmail("");
    } catch (caught) {
      setFeedback({ kind: "error", text: errorText(caught, "Could not start the email change.") });
    } finally {
      setPassword("");
      setBusy(false);
    }
  }

  return (
    <Section
      icon={<Mail size={20} aria-hidden="true" />}
      title="Email address"
      description="You sign in with this address, and receipts and password resets go to it."
    >
      <div className="flex flex-col gap-3">
        <Notice feedback={feedback} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="font-semibold text-ink">{email}</span>
          {!open && (
            <button
              type="button"
              onClick={() => {
                setOpen(true);
                setFeedback(null);
              }}
              className="btn-secondary px-4 py-1.5 text-sm font-semibold"
            >
              Change email
            </button>
          )}
        </div>
        {open && (
          <form onSubmit={onSubmit} className="flex flex-col gap-3">
            <Field icon={<Mail size={15} aria-hidden="true" />} label="New email address">
              <input
                className="input-base"
                type="email"
                autoComplete="email"
                required
                value={newEmail}
                placeholder="you@example.com"
                onChange={(event) => setNewEmail(event.target.value)}
              />
            </Field>
            <Field icon={<KeyRound size={15} aria-hidden="true" />} label="Current password">
              <input
                className="input-base"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </Field>
            <div className="flex flex-wrap gap-3">
              <SaveButton busy={busy} disabled={!newEmail.trim() || !password}>
                Send confirmation link
              </SaveButton>
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  setPassword("");
                }}
                className="btn-secondary px-5 py-2 font-semibold"
              >
                Cancel
              </button>
            </div>
          </form>
        )}
      </div>
    </Section>
  );
}

// --- Password -----------------------------------------------------------------

function PasswordSection({ userId }: { userId: string }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<Feedback>(null);
  const router = useRouter();
  const toast = useToast();
  const { signOut } = useAuth();

  const problem =
    next && next.length < 8
      ? "Use at least 8 characters."
      : confirm && next !== confirm
        ? "The new passwords do not match."
        : next && current && next === current
          ? "Choose a password different from the current one."
          : "";

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (problem) return;
    setBusy(true);
    setFeedback(null);
    try {
      await changePassword(userId, current, next);
    } catch (caught) {
      setFeedback({ kind: "error", text: errorText(caught, "Could not change your password.") });
      setBusy(false);
      return;
    }
    // Supabase revokes every session when the password changes, this one
    // included, so sign out on purpose and say so.
    toast.add({
      id: "password-changed",
      title: "Your password has been changed",
      description: "Logging out now… Sign in again with your new password.",
      color: "success",
      duration: 0,
    });
    await new Promise((resolve) => setTimeout(resolve, 1500));
    try {
      await signOut();
    } catch {
      // The local sign-out in signOut() already ran.
    }
    router.push("/login");
  }

  return (
    <Section
      icon={<KeyRound size={20} aria-hidden="true" />}
      title="Password"
      description="Enter your current password to set a new one. You are then signed out on every device, including this one."
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-3">
        <Notice feedback={feedback} />
        {/* Lets password managers attach the new password to this account. */}
        <input type="hidden" name="username" autoComplete="username" />
        <Field icon={<KeyRound size={15} aria-hidden="true" />} label="Current password">
          <input
            className="input-base"
            type="password"
            autoComplete="current-password"
            required
            value={current}
            onChange={(event) => setCurrent(event.target.value)}
          />
        </Field>
        <Field icon={<KeyRound size={15} aria-hidden="true" />} label="New password">
          <input
            className="input-base"
            type="password"
            autoComplete="new-password"
            required
            minLength={8}
            value={next}
            placeholder="At least 8 characters"
            onChange={(event) => setNext(event.target.value)}
          />
        </Field>
        <Field icon={<KeyRound size={15} aria-hidden="true" />} label="Confirm new password">
          <input
            className="input-base"
            type="password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(event) => setConfirm(event.target.value)}
          />
        </Field>
        {problem && <p className="text-sm text-coffee">{problem}</p>}
        <div>
          <SaveButton busy={busy} disabled={!current || !next || !confirm || Boolean(problem)}>
            Update password
          </SaveButton>
        </div>
      </form>
    </Section>
  );
}

// --- Page ---------------------------------------------------------------------

export default function ProfilePage() {
  const { user, loading } = useAuth();
  const [emailUpdated, setEmailUpdated] = useState(false);

  useEffect(() => {
    // GET /auth/callback lands an email-change link on ?status=email_updated.
    setEmailUpdated(new URLSearchParams(window.location.search).get("status") === "email_updated");
  }, []);

  if (loading) {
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
        <h1 className="text-2xl font-bold text-ink">Sign in to see your profile</h1>
        <Link
          href="/login?next=%2Fprofile"
          className="btn-primary mt-6 inline-flex items-center gap-2 px-5 py-2 font-semibold"
        >
          <LogIn size={16} aria-hidden="true" />
          Sign in
        </Link>
      </div>
    );
  }

  const displayName =
    typeof user.user_metadata?.display_name === "string" ? user.user_metadata.display_name : "";

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 py-8">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-ink">
          <UserCircle size={26} aria-hidden="true" />
          Your profile
        </h1>
        <p className="mt-1 text-sm text-coffee">{user.email}</p>
      </div>

      {emailUpdated && (
        <Notice feedback={{ kind: "ok", text: "Your email address has been updated." }} />
      )}

      <NameSection userId={user.id} initial={displayName} />
      <DeliverySection userId={user.id} />
      <EmailSection userId={user.id} email={user.email ?? ""} />
      <PasswordSection userId={user.id} />
    </div>
  );
}
