import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import { Sparkles } from "lucide-react";

/** Card layout shared by every signed-out page (login, sign-up, verify, reset). */
export default function AuthShell({ title, subtitle, children, footer }: {
  title: string; subtitle?: string; children: ReactNode; footer?: ReactNode;
}) {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-4 py-10">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4, ease: "easeOut" }}
        className="w-full max-w-md glass-strong rounded-4xl p-8 shadow-glow"
      >
        <div className="flex items-center gap-2 mb-6">
          <div className="w-10 h-10 rounded-2xl bg-grad-vivid grid place-items-center">
            <Sparkles size={20} />
          </div>
          <div>
            <div className="font-display font-bold text-xl gradient-text leading-none">Lumen</div>
            <div className="text-xs text-zinc-400 mt-0.5">research, illuminated.</div>
          </div>
        </div>
        <h1 className="text-2xl font-display font-bold mb-1">{title}</h1>
        {subtitle && <p className="text-zinc-400 text-sm mb-6">{subtitle}</p>}
        {children}
        {footer && <div className="mt-6 text-sm text-zinc-400 text-center">{footer}</div>}
      </motion.div>
      <LegalLinks className="mt-6" />
    </div>
  );
}

export function LegalLinks({ className = "" }: { className?: string }) {
  return (
    <nav className={`flex gap-4 text-xs text-zinc-500 ${className}`}>
      <Link to="/terms" className="hover:text-zinc-300">Terms</Link>
      <Link to="/privacy" className="hover:text-zinc-300">Privacy</Link>
    </nav>
  );
}

export function FormError({ msg }: { msg: string | null }) {
  if (!msg) return null;
  return (
    <div role="alert" className="text-sm text-rose-400 bg-rose-500/10 border border-rose-500/20 rounded-xl px-3 py-2">
      {msg}
    </div>
  );
}

export function FormNotice({ msg }: { msg: string | null }) {
  if (!msg) return null;
  return (
    <div role="status" className="text-sm text-emerald-300 bg-emerald-500/10 border border-emerald-500/20 rounded-xl px-3 py-2">
      {msg}
    </div>
  );
}

/** One-time token from the URL fragment (never sent to servers or in Referer). Pure: safe in render. */
export function readHashToken(): string | null {
  return new URLSearchParams(location.hash.slice(1)).get("token");
}

/** Drop the token from the address bar and history once it has been read. */
export function clearHash(): void {
  if (location.hash) history.replaceState(null, "", location.pathname);
}
