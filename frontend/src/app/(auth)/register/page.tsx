"use client";

import Link from "next/link";
import { useState } from "react";
import { CheckCircle2, ChevronRight, Sparkles } from "lucide-react";
import { OAuthButtons } from "@/components/auth/oauth-buttons";
import { createClient } from "@/lib/supabase/client";

export default function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setSuccessMessage(null);
    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    setLoading(true);
    try {
      const supabase = createClient();
      const { error: signUpError } = await supabase.auth.signUp({
        email,
        password,
        options: {
          data: { full_name: fullName },
          emailRedirectTo: `${window.location.origin}/auth/callback?next=/onboarding`,
        },
      });
      if (signUpError) {
        setError(signUpError.message);
        return;
      }
      setSuccessMessage(
        "Account created. Check your email if verification is enabled, or sign in to continue.",
      );
    } catch {
      setError("Unable to create account right now.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="studio-spotlight grid min-h-screen bg-background lg:grid-cols-12">
      <div className="flex items-center justify-center px-6 py-12 lg:col-span-7">
        <div className="w-full max-w-md space-y-6">
          <Link href="/" className="inline-flex items-center gap-2.5 text-white">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/15 bg-white/[0.06] text-white">
              <Sparkles className="h-4 w-4" />
            </span>
            <span className="text-base font-semibold tracking-tight">SentinelAI</span>
          </Link>

          <div>
            <h1 className="text-3xl font-semibold tracking-tight text-white">Create your account</h1>
            <p className="mt-1.5 text-sm text-muted-foreground">
              Set up automated pull request reviews with your own Gemini API key.
            </p>
          </div>

          {error && (
            <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-medium text-red-300">
              {error}
            </div>
          )}
          {successMessage && (
            <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-xs font-medium text-emerald-300">
              {successMessage}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-xl border border-border bg-surface px-4 py-2.5 text-sm text-white placeholder:text-slate-600 outline-none transition focus:border-white/30"
                placeholder="Jane Developer"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl border border-border bg-surface px-4 py-2.5 text-sm text-white placeholder:text-slate-600 outline-none transition focus:border-white/30"
                placeholder="developer@company.com"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">Password</label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-border bg-surface px-4 py-2.5 text-sm text-white placeholder:text-slate-600 outline-none transition focus:border-white/30"
                placeholder="Minimum 8 characters"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-full bg-primary py-2.5 text-sm font-semibold text-primary-foreground transition hover:bg-primary-hover disabled:opacity-50"
            >
              <span>{loading ? "Creating account..." : "Create Account"}</span>
              {!loading && <ChevronRight className="h-4 w-4" />}
            </button>
          </form>

          <div className="flex items-center gap-3 text-[11px] font-medium text-muted-foreground">
            <div className="h-px flex-1 bg-border" />
            <span>OR CONTINUE WITH</span>
            <div className="h-px flex-1 bg-border" />
          </div>

          <OAuthButtons onError={setError} />

          <p className="text-center text-xs text-muted-foreground">
            Already have an account?{" "}
            <Link href="/login" className="font-semibold text-white hover:underline">
              Sign In
            </Link>
          </p>
        </div>
      </div>

      <aside className="hidden flex-col justify-between border-l border-border bg-surface p-12 lg:col-span-5 lg:flex">
        <span className="inline-flex w-fit items-center rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] font-medium text-slate-300">
          Developer Security
        </span>

        <div className="space-y-6">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight text-white">
            Ship safer code on every pull request.
          </h2>
          <div className="bento-sheen rounded-2xl border border-border bg-card p-6 shadow-elevated">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              What&apos;s Included
            </p>
            <ul className="mt-4 space-y-3 text-xs text-slate-300">
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>Step-by-step Gemini API key onboarding</span>
              </li>
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>Automated PR security reviews on every push</span>
              </li>
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>Severity analytics and full scan history</span>
              </li>
            </ul>
          </div>
        </div>

        <p className="text-xs text-muted-foreground">
          SentinelAI · Automated Pull Request Security Review
        </p>
      </aside>
    </main>
  );
}
