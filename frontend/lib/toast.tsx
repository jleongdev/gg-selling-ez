"use client";

// A small toast system with the same shape as Nuxt UI's useToast():
//   const toast = useToast();
//   toast.add({ title, description, icon, color, duration });
//   toast.remove(id);
// Toasts stack in the bottom-right corner, close on the X, and time out
// after `duration` ms. Hovering pauses the timer and its progress bar.

import { CircleAlert, CircleCheck, Info, X, type LucideIcon } from "lucide-react";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useI18n } from "./i18n";

export type ToastColor = "success" | "error" | "info";

export interface ToastOptions {
  id?: string;
  title: string;
  description?: string;
  icon?: LucideIcon;
  color?: ToastColor;
  /** Milliseconds before the toast closes itself. 0 keeps it open. */
  duration?: number;
}

interface Toast extends Required<Pick<ToastOptions, "id" | "title" | "color" | "duration">> {
  description?: string;
  icon?: LucideIcon;
}

interface ToastApi {
  toasts: Toast[];
  add: (options: ToastOptions) => Toast;
  remove: (id: string) => void;
  clear: () => void;
}

const ToastContext = createContext<ToastApi | null>(null);

const DEFAULT_DURATION = 5000;
const MAX_TOASTS = 5;

const COLOR_STYLES: Record<ToastColor, { icon: LucideIcon; accent: string }> = {
  success: { icon: CircleCheck, accent: "text-[#4f7a43] bg-[#4f7a43]" },
  error: { icon: CircleAlert, accent: "text-[#a23b2a] bg-[#a23b2a]" },
  info: { icon: Info, accent: "text-coffee bg-coffee" },
};

let counter = 0;

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const remove = useCallback((id: string) => {
    setToasts((list) => list.filter((t) => t.id !== id));
  }, []);

  const add = useCallback((options: ToastOptions) => {
    const toast: Toast = {
      id: options.id ?? `toast-${++counter}`,
      title: options.title,
      description: options.description,
      icon: options.icon,
      color: options.color ?? "info",
      duration: options.duration ?? DEFAULT_DURATION,
    };
    setToasts((list) => [...list.filter((t) => t.id !== toast.id), toast].slice(-MAX_TOASTS));
    return toast;
  }, []);

  const clear = useCallback(() => setToasts([]), []);

  const api = useMemo(() => ({ toasts, add, remove, clear }), [toasts, add, remove, clear]);
  const { t } = useI18n();

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        aria-live="polite"
        aria-label={t("toast.region")}
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex w-[calc(100%-2rem)] max-w-sm flex-col gap-2"
      >
        {toasts.map((toast) => (
          <ToastCard key={toast.id} toast={toast} onClose={() => remove(toast.id)} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastApi {
  const context = useContext(ToastContext);
  if (!context) throw new Error("useToast must be used inside ToastProvider") // i18n-ignore: developer error;
  return context;
}

function ToastCard({ toast, onClose }: { toast: Toast; onClose: () => void }) {
  const { t } = useI18n();
  const style = COLOR_STYLES[toast.color];
  const Icon = toast.icon ?? style.icon;
  const [accentText, accentBg] = style.accent.split(" ");

  const [paused, setPaused] = useState(false);
  const [entered, setEntered] = useState(false);
  const remaining = useRef(toast.duration);
  const startedAt = useRef(0);

  useEffect(() => {
    const frame = requestAnimationFrame(() => setEntered(true));
    return () => cancelAnimationFrame(frame);
  }, []);

  useEffect(() => {
    if (!toast.duration || paused) return;
    startedAt.current = Date.now();
    const timer = setTimeout(onClose, remaining.current);
    return () => {
      clearTimeout(timer);
      remaining.current -= Date.now() - startedAt.current;
    };
  }, [paused, toast.duration, onClose]);

  return (
    <div
      role="status"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      className={`pointer-events-auto relative overflow-hidden rounded-lg border border-tan bg-[#fdfbf7] shadow-lg shadow-ink/10 transition-all duration-200 ease-out ${
        entered ? "translate-y-0 opacity-100" : "translate-y-2 opacity-0"
      }`}
    >
      <div className="flex items-start gap-3 p-4">
        <Icon size={20} aria-hidden="true" className={`mt-0.5 shrink-0 ${accentText}`} />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-semibold text-ink">{toast.title}</p>
          {toast.description && <p className="mt-1 text-sm text-coffee">{toast.description}</p>}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label={t("toast.dismiss")}
          className="-m-1 shrink-0 rounded-md p-1 text-coffee transition-colors hover:bg-sand hover:text-ink"
        >
          <X size={16} aria-hidden="true" />
        </button>
      </div>
      {toast.duration > 0 && (
        <div
          aria-hidden="true"
          className={`absolute bottom-0 left-0 h-1 w-full origin-left ${accentBg}`}
          style={{
            animation: `toast-progress ${toast.duration}ms linear forwards`,
            animationPlayState: paused ? "paused" : "running",
          }}
        />
      )}
    </div>
  );
}
