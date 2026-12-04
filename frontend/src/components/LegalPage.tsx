import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { LegalLinks } from "@/components/AuthShell";
import { LEGAL } from "@/lib/legal";

export default function LegalPage({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-h-screen px-4 py-12">
      <article className="mx-auto max-w-2xl glass-strong rounded-4xl p-8 space-y-4 text-sm leading-relaxed text-zinc-300
                          [&_h2]:font-display [&_h2]:font-semibold [&_h2]:text-lg [&_h2]:text-zinc-100 [&_h2]:pt-4
                          [&_ul]:list-disc [&_ul]:pl-5 [&_ul]:space-y-1 [&_a]:text-accent-cyan [&_a]:underline">
        <Link to="/" className="text-xs !no-underline">← Lumen</Link>
        <h1 className="text-2xl font-display font-bold text-zinc-100">{title}</h1>
        <p className="text-xs text-zinc-500">Last updated {LEGAL.updated}</p>
        {children}
      </article>
      <LegalLinks className="justify-center mt-6" />
    </div>
  );
}
