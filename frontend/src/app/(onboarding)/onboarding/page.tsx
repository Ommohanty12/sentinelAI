"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { CheckCircle2, GitPullRequest, KeyRound, Sparkles } from "lucide-react";
import { ProviderKeyForm } from "@/components/ai-config/provider-key-form";
import { updateMyProfile } from "@/lib/api/users";

export default function OnboardingPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [geminiConfigured, setGeminiConfigured] = useState(false);
  const [completing, setCompleting] = useState(false);

  async function handleFinish(destination: string) {
    setCompleting(true);
    try {
      await updateMyProfile({ onboarding_completed: true });
    } catch {
      // Allow navigation even if profile flag update retries later
    } finally {
      setCompleting(false);
      router.push(destination);
    }
  }

  return (
    <main className="studio-spotlight min-h-screen bg-background px-6 py-12">
      <div className="mx-auto max-w-3xl">
        <div className="mb-8 flex items-center justify-between">
          <div className="flex items-center gap-2.5 text-white">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/15 bg-white/[0.06]">
              <Sparkles className="h-4 w-4" />
            </span>
            <span className="text-base font-semibold tracking-tight">SentinelAI</span>
          </div>
          <span className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-300">
            {step} / 4
          </span>
        </div>

        <div className="mb-8 grid grid-cols-4 gap-2">
          {[1, 2, 3, 4].map((idx) => (
            <div
              key={idx}
              className={`h-1 rounded-full transition ${
                idx <= step ? "bg-white" : "bg-white/10"
              }`}
            />
          ))}
        </div>

        {step === 1 && (
          <section className="bento-sheen space-y-6 rounded-2xl border border-border bg-card p-8 shadow-elevated">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-white">
                Set up your workspace
              </h1>
              <p className="mt-1.5 text-sm text-muted-foreground">
                Complete these two steps to begin automated security reviews on your pull requests:
              </p>
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-2xl border border-border bg-surface p-5">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.05] text-white">
                  <KeyRound className="h-4 w-4" />
                </span>
                <h2 className="mt-3.5 text-sm font-semibold text-white">Connect AI Provider Key</h2>
                <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                  Use your own Gemini, Claude, Groq, OpenAI, Mistral, or OpenRouter key. Encrypted at
                  rest and private to your account.
                </p>
              </div>
              <div className="rounded-2xl border border-border bg-surface p-5">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.05] text-white">
                  <GitPullRequest className="h-4 w-4" />
                </span>
                <h2 className="mt-3.5 text-sm font-semibold text-white">Choose Repositories</h2>
                <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                  Select which GitHub repositories SentinelAI should watch. Every new PR gets
                  reviewed automatically.
                </p>
              </div>
            </div>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setStep(2)}
                className="rounded-full bg-primary px-5 py-2.5 text-xs font-semibold text-primary-foreground transition hover:bg-primary-hover"
              >
                Continue
              </button>
            </div>
          </section>
        )}

        {step === 2 && (
          <section className="space-y-6">
            <ProviderKeyForm onConfigured={(s) => setGeminiConfigured(s.configured)} />
            <div className="flex items-center justify-between">
              <button
                type="button"
                onClick={() => setStep(1)}
                className="rounded-full border border-border bg-card px-4 py-2 text-xs font-medium text-slate-300 transition hover:text-white"
              >
                Back
              </button>
              <button
                type="button"
                onClick={() => setStep(3)}
                className="rounded-full bg-primary px-5 py-2.5 text-xs font-semibold text-primary-foreground transition hover:bg-primary-hover"
              >
                Continue
              </button>
            </div>
          </section>
        )}

        {step === 3 && (
          <section className="space-y-6 rounded-2xl border border-border bg-card p-8 shadow-elevated">
            <div>
              <h2 className="text-xl font-semibold text-white">Connect Your GitHub Repositories</h2>
              <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
                Authorize and install the SentinelAI GitHub App on only the repositories you want
                monitored. You can update repository permissions anytime on GitHub.
              </p>
            </div>
            <div className="rounded-xl border border-border bg-surface p-4 text-xs text-slate-300">
              <p className="font-semibold text-white">Permissions requested:</p>
              <ul className="mt-2 space-y-1 text-muted-foreground">
                <li>• Read-only access to repository diffs &amp; metadata</li>
                <li>• Comment-only access on Pull Requests (never approves or merges)</li>
              </ul>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3">
              <button
                type="button"
                onClick={() => setStep(2)}
                className="rounded-full border border-border bg-surface px-4 py-2 text-xs font-medium text-slate-300 transition hover:text-white"
              >
                Back
              </button>
              <div className="flex gap-3">
                <button
                  type="button"
                  onClick={() => setStep(4)}
                  className="rounded-full border border-border bg-background px-4 py-2 text-xs font-medium text-slate-300 transition hover:text-white"
                >
                  Skip for Now
                </button>
                <Link
                  href="/repositories"
                  className="rounded-full bg-primary px-5 py-2 text-xs font-semibold text-primary-foreground transition hover:bg-primary-hover"
                >
                  Connect GitHub
                </Link>
              </div>
            </div>
          </section>
        )}

        {step === 4 && (
          <section className="space-y-6 rounded-2xl border border-border bg-card p-8 shadow-elevated">
            <h2 className="text-xl font-semibold text-white">You&apos;re Ready</h2>
            <ul className="space-y-3 text-xs">
              <li className="flex items-center gap-2.5 text-slate-200">
                <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                <span>Account and workspace ready</span>
              </li>
              <li className="flex items-center gap-2.5 text-slate-200">
                <CheckCircle2
                  className={`h-4 w-4 ${geminiConfigured ? "text-emerald-400" : "text-muted-foreground"}`}
                />
                <span>
                  Gemini API key:{" "}
                  {geminiConfigured ? "Connected & Encrypted" : "Pending (configure in Settings)"}
                </span>
              </li>
              <li className="flex items-center gap-2.5 text-muted-foreground">
                <CheckCircle2 className="h-4 w-4 text-muted-foreground" />
                <span>GitHub repositories: Connect from Repositories to start reviewing PRs</span>
              </li>
            </ul>
            <div className="flex flex-wrap justify-end gap-3">
              <button
                type="button"
                disabled={completing}
                onClick={() => handleFinish("/repositories")}
                className="rounded-full border border-border bg-surface px-4 py-2 text-xs font-medium text-slate-200 transition hover:bg-elevated"
              >
                Connect Repositories
              </button>
              <button
                type="button"
                disabled={completing}
                onClick={() => handleFinish("/dashboard")}
                className="rounded-full bg-primary px-5 py-2 text-xs font-semibold text-primary-foreground transition hover:bg-primary-hover"
              >
                {completing ? "Finishing..." : "Open Dashboard"}
              </button>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
