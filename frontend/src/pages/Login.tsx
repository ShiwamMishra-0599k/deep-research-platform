import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { useAuth } from "@/store/auth";
import { api, errorMessage } from "@/lib/api";
import AuthShell, { FormError, FormNotice } from "@/components/AuthShell";

export default function Login() {
  const nav = useNavigate();
  const login = useAuth((s) => s.login);
  const loading = useAuth((s) => s.loading);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [unverified, setUnverified] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    setNotice(null);
    try {
      await login(email, password);
      nav("/");
    } catch (e: any) {
      setUnverified(e?.response?.status === 403);
      setErr(errorMessage(e, "Sign-in failed. Please try again."));
    }
  }

  async function resend() {
    try {
      const { data } = await api.post("/auth/verify-email/resend", { email });
      setErr(null);
      setNotice(data.message);
    } catch (e: any) {
      setErr(errorMessage(e, "Could not send the email. Please try again."));
    }
  }

  return (
    <AuthShell
      title="Welcome back"
      subtitle="Pick up where you left off."
      footer={<>New here?{" "}
        <Link to="/register" className="text-accent-cyan hover:underline underline-offset-4">Create an account</Link></>}
    >
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <label htmlFor="email" className="text-xs uppercase tracking-wider text-zinc-400">Email</label>
          <input id="email" className="field mt-1" type="email" autoComplete="email" value={email}
                 onChange={(e) => setEmail(e.target.value)} placeholder="you@domain.com" required />
        </div>
        <div>
          <div className="flex justify-between items-baseline">
            <label htmlFor="password" className="text-xs uppercase tracking-wider text-zinc-400">Password</label>
            <Link to="/forgot-password" className="text-xs text-accent-cyan hover:underline underline-offset-4">
              Forgot password?
            </Link>
          </div>
          <input id="password" className="field mt-1" type="password" autoComplete="current-password" value={password}
                 onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" required />
        </div>
        <FormError msg={err} />
        {unverified && !notice && (
          <button type="button" onClick={resend} className="text-sm text-accent-cyan hover:underline underline-offset-4">
            Send the confirmation email again
          </button>
        )}
        <FormNotice msg={notice} />
        <button className="btn-primary w-full" disabled={loading}>
          {loading ? <Loader2 className="animate-spin" size={18} /> : "Sign in"}
        </button>
      </form>
    </AuthShell>
  );
}
