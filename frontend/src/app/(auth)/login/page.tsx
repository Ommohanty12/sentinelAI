"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { CheckCircle2, ChevronRight, Sparkles } from "lucide-react";
import { createClient } from "@/lib/supabase/client";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const supabase = createClient();
      const { error: signInError } = await supabase.auth.signInWithPassword({
        email,
        password,
      });
      if (signInError) {
        setError(signInError.message);
        return;
      }
      router.push("/dashboard");
      router.refresh();
    } catch {
      setError("Unable to sign in right now. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  async function handleOAuth(provider: "google" | "github") {
    setError(null);
    const supabase = createClient();
    const { error: oauthError } = await supabase.auth.signInWithOAuth({
      provider,
      options: {
        redirectTo: `${window.location.origin}/auth/callback?next=/dashboard`,
      },
    });
    if (oauthError) {
      setError(oauthError.message);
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
            <h1 className="text-3xl font-semibold tracking-tight text-white">
              Sign in to your workspace
            </h1>
            <p className="mt-1.5 text-sm text-muted-foreground">
              Access your connected repositories, pull request reviews, and security analytics.
            </p>
          </div>

          {error && (
            <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-medium text-red-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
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
              <div className="mb-1.5 flex items-center justify-between">
                <label className="text-xs font-medium text-slate-300">Password</label>
                <Link
                  href="/forgot-password"
                  className="text-xs font-medium text-muted-foreground transition hover:text-white"
                >
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl border border-border bg-surface px-4 py-2.5 text-sm text-white placeholder:text-slate-600 outline-none transition focus:border-white/30"
                placeholder="••••••••"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-full bg-primary py-2.5 text-sm font-semibold text-primary-foreground transition hover:bg-primary-hover disabled:opacity-50"
            >
              <span>{loading ? "Signing in..." : "Sign In"}</span>
              {!loading && <ChevronRight className="h-4 w-4" />}
            </button>
          </form>

          <div className="flex items-center gap-3 text-[11px] font-medium text-muted-foreground">
            <div className="h-px flex-1 bg-border" />
            <span>OR CONTINUE WITH</span>
            <div className="h-px flex-1 bg-border" />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => handleOAuth("google")}
              className="rounded-xl border border-border bg-card py-2.5 text-xs font-medium text-slate-200 transition hover:border-white/20 hover:bg-elevated"
            >
              Google
            </button>
            <button
              type="button"
              onClick={() => handleOAuth("github")}
              className="rounded-xl border border-border bg-card py-2.5 text-xs font-medium text-slate-200 transition hover:border-white/20 hover:bg-elevated"
            >
              GitHub
            </button>
          </div>

          <p className="text-center text-xs text-muted-foreground">
            Don&apos;t have an account?{" "}
            <Link href="/register" className="font-semibold text-white hover:underline">
              Get Started
            </Link>
          </p>
        </div>
      </div>

      <aside className="hidden flex-col justify-between border-l border-border bg-surface p-12 lg:col-span-5 lg:flex">
        <span className="inline-flex w-fit items-center rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] font-medium text-slate-300">
          Pull Request Security
        </span>

        <div className="space-y-6">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight text-white">
            Review every pull request before it ships.
          </h2>
          <div className="bento-sheen rounded-2xl border border-border bg-card p-6 shadow-elevated">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Workspace Protections
            </p>
            <ul className="mt-4 space-y-3 text-xs text-slate-300">
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>Line-accurate findings anchored to PR diffs</span>
              </li>
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>Your Gemini API key stays private and encrypted</span>
              </li>
              <li className="flex items-center gap-2.5">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                <span>Comment-only reviews that never block merges</span>
              </li>
            </ul>
          </div>
        </div>

        <p className="text-xs text-muted-foreground">
          SentinelAI · Automated Security Reviews
        </p>
      </aside>
    </main>
  );
}
