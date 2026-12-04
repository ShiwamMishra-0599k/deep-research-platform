import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import AuthShell, { FormError, FormNotice, readHashToken, clearHash } from "@/components/AuthShell";

export default function VerifyEmail() {
  const [state, setState] = useState<"working" | "done" | "error">("working");
  const [err, setErr] = useState<string | null>(null);
  const ran = useRef(false); // links are single-use: StrictMode's double effect must not spend it twice

  useEffect(() => {
    if (ran.current) return;
    ran.current = true;
    const token = readHashToken();
    clearHash();
    if (!token) { setState("error"); setErr("This link is incomplete. Open it straight from the email."); return; }
    api.post("/auth/verify-email", { token })
      .then(() => setState("done"))
      .catch((e) => { setState("error"); setErr(errorMessage(e, "Could not confirm your email.")); });
  }, []);

  return (
    <AuthShell title="Confirm your email"
      footer={<Link to="/login" className="text-accent-cyan hover:underline underline-offset-4">Go to sign in</Link>}>
      {state === "working" && <Loader2 className="animate-spin text-zinc-400" aria-label="Confirming" />}
      <FormNotice msg={state === "done" ? "Your email is confirmed. You can sign in now." : null} />
      <FormError msg={err} />
      {state === "error" && (
        <p className="text-sm text-zinc-400 mt-3">Need a new link? Try signing in and choose "Send the confirmation email again".</p>
      )}
    </AuthShell>
  );
}
