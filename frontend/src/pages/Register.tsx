import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2, MailCheck } from "lucide-react";
import { useAuth } from "@/store/auth";
import { errorMessage } from "@/lib/api";
import AuthShell, { FormError } from "@/components/AuthShell";

export default function Register() {
  const register = useAuth((s) => s.register);
  const loading = useAuth((s) => s.loading);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [sent, setSent] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr(null);
    try {
      setSent(await register(email, password, name));
    } catch (e: any) {
      setErr(errorMessage(e, "Sign-up failed. Please try again."));
    }
  }

  const signIn = <>Already have an account?{" "}
    <Link to="/login" className="text-accent-cyan hover:underline underline-offset-4">Sign in</Link></>;

  if (sent) {
    return (
      <AuthShell title="Check your email" footer={signIn}>
        <div className="flex gap-3 items-start text-sm text-zinc-300">
          <MailCheck className="text-accent-cyan shrink-0" size={20} aria-hidden />
          <p>{sent} The link confirms your address and expires in 24 hours. Then sign in.</p>
        </div>
      </AuthShell>
    );
  }

  return (
    <AuthShell title="Create your account" subtitle="Free to try. No credit card needed." footer={signIn}>
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <label htmlFor="name" className="text-xs uppercase tracking-wider text-zinc-400">Name</label>
          <input id="name" className="field mt-1" value={name} maxLength={80}
                 onChange={(e) => setName(e.target.value)} placeholder="Your name" required />
        </div>
        <div>
          <label htmlFor="email" className="text-xs uppercase tracking-wider text-zinc-400">Email</label>
          <input id="email" className="field mt-1" type="email" autoComplete="email" value={email}
                 onChange={(e) => setEmail(e.target.value)} placeholder="you@domain.com" required />
        </div>
        <div>
          <label htmlFor="password" className="text-xs uppercase tracking-wider text-zinc-400">Password</label>
          <input id="password" className="field mt-1" type="password" autoComplete="new-password" minLength={8} maxLength={128}
                 value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" required />
        </div>
        <FormError msg={err} />
        <p className="text-xs text-zinc-500">
          By creating an account you agree to the{" "}
          <Link to="/terms" className="underline underline-offset-2 hover:text-zinc-300">Terms</Link> and{" "}
          <Link to="/privacy" className="underline underline-offset-2 hover:text-zinc-300">Privacy Policy</Link>.
        </p>
        <button className="btn-primary w-full" disabled={loading}>
          {loading ? <Loader2 className="animate-spin" size={18} /> : "Create account"}
        </button>
      </form>
    </AuthShell>
  );
}
