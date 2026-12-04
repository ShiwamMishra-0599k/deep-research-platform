import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import AuthShell, { FormError, FormNotice } from "@/components/AuthShell";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      const { data } = await api.post("/auth/password/forgot", { email });
      setNotice(`${data.message} The link expires in 15 minutes.`);
    } catch (e: any) {
      setErr(errorMessage(e, "Something went wrong. Please try again."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title="Reset your password" subtitle="We will email you a link to choose a new one."
      footer={<Link to="/login" className="text-accent-cyan hover:underline underline-offset-4">Back to sign in</Link>}>
      {notice ? <FormNotice msg={notice} /> : (
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <label htmlFor="email" className="text-xs uppercase tracking-wider text-zinc-400">Email</label>
            <input id="email" className="field mt-1" type="email" autoComplete="email" value={email}
                   onChange={(e) => setEmail(e.target.value)} placeholder="you@domain.com" required />
          </div>
          <FormError msg={err} />
          <button className="btn-primary w-full" disabled={busy}>
            {busy ? <Loader2 className="animate-spin" size={18} /> : "Send reset link"}
          </button>
        </form>
      )}
    </AuthShell>
  );
}
