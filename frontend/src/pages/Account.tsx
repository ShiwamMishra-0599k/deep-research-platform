import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/store/auth";
import { errorMessage } from "@/lib/api";
import AuthShell, { FormError } from "@/components/AuthShell";

export default function Account() {
  const nav = useNavigate();
  const user = useAuth((s) => s.user);
  const deleteAccount = useAuth((s) => s.deleteAccount);
  const [password, setPassword] = useState("");
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function onDelete(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      await deleteAccount(password);
      nav("/login", { replace: true });
    } catch (e: any) {
      setErr(errorMessage(e, "Could not delete your account. Please try again."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Your account" subtitle={`${user?.name} · ${user?.email}`}
      footer={<Link to="/" className="text-accent-cyan hover:underline underline-offset-4">Back to research</Link>}>
      <form onSubmit={onDelete} className="space-y-4 border border-rose-500/20 rounded-2xl p-4">
        <h2 className="font-display font-semibold text-rose-300">Delete account</h2>
        <p className="text-sm text-zinc-400">
          This permanently deletes your account and every conversation in it. It cannot be undone.
        </p>
        <div>
          <label htmlFor="password" className="text-xs uppercase tracking-wider text-zinc-400">Confirm with your password</label>
          <input id="password" className="field mt-1" type="password" autoComplete="current-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} required />
        </div>
        <label className="flex gap-2 items-center text-sm text-zinc-300">
          <input type="checkbox" checked={sure} onChange={(e) => setSure(e.target.checked)} />
          I understand this cannot be undone.
        </label>
        <FormError msg={err} />
        <button className="w-full rounded-2xl px-4 py-2.5 font-medium bg-rose-600 hover:bg-rose-500 disabled:opacity-50 transition"
                disabled={busy || !sure}>
          {busy ? <Loader2 className="animate-spin mx-auto" size={18} /> : "Delete my account"}
        </button>
      </form>
    </AuthShell>
  );
}
