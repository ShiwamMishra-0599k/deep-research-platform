import { FormEvent, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import AuthShell, { FormError, FormNotice, readHashToken, clearHash } from "@/components/AuthShell";

export default function ResetPassword() {
  const [token] = useState(readHashToken);
  useEffect(clearHash, []);
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState<string | null>(
    token ? null : "This link is incomplete. Open it straight from the email, or request a new one.",
  );

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (password !== confirm) { setErr("The passwords do not match."); return; }
    setErr(null);
    setBusy(true);
    try {
      await api.post("/auth/password/reset", { token, password });
      setDone(true);
    } catch (e: any) {
      setErr(errorMessage(e, "Could not reset your password."));
    } finally {
      setBusy(false);
    }
  }

  const footer = <>
    <Link to="/login" className="text-accent-cyan hover:underline underline-offset-4">Sign in</Link>{" · "}
    <Link to="/forgot-password" className="text-accent-cyan hover:underline underline-offset-4">Request a new link</Link>
  </>;

  return (
    <AuthShell title="Choose a new password" subtitle="This signs you out on every device." footer={footer}>
      {done ? <FormNotice msg="Your password is changed. You can sign in now." /> : (
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label htmlFor="password" className="text-xs uppercase tracking-wider text-zinc-400">New password</label>
            <input id="password" className="field mt-1" type="password" autoComplete="new-password" minLength={8} maxLength={128}
                   value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" required />
          </div>
          <div>
            <label htmlFor="confirm" className="text-xs uppercase tracking-wider text-zinc-400">Repeat password</label>
            <input id="confirm" className="field mt-1" type="password" autoComplete="new-password" minLength={8} maxLength={128}
                   value={confirm} onChange={(e) => setConfirm(e.target.value)} required />
          </div>
          <FormError msg={err} />
          <button className="btn-primary w-full" disabled={busy || !token}>
            {busy ? <Loader2 className="animate-spin" size={18} /> : "Save new password"}
          </button>
        </form>
      )}
    </AuthShell>
  );
}
