import Link from "next/link";
import { ArrowRight, CheckCircle2, ExternalLink, GitPullRequest, KeyRound, ShieldCheck } from "lucide-react";

const GEMINI_STEPS = [
  {
    step: "1",
    title: "Open Google AI Studio",
    detail:
      "Visit aistudio.google.com/apikey and sign in with your Google account. The free tier works right away without a credit card.",
  },
  {
    step: "2",
    title: "Create an API Key",
    detail:
      'Click "Create API key", choose "Create API key in new project" (or pick an existing project), and confirm.',
  },
  {
    step: "3",
    title: "Copy your AIza... Key",
    detail:
      'Copy the generated key string (it always starts with "AIza"). Never commit API keys directly into source control.',
  },
  {
    step: "4",
    title: "Verify & Save in SentinelAI",
    detail:
      'Paste the key into Onboarding or Settings, click "Verify API Key" to confirm connectivity, then click "Save API Key".',
  },
];

export default function DocsPage() {
  return (
    <main className="studio-spotlight mx-auto max-w-4xl space-y-12 px-6 py-16">
      <section className="space-y-4 border-b border-border pb-10">
        <span className="inline-flex items-center rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-300">
          Documentation
        </span>
        <h1 className="text-3xl font-semibold tracking-tight text-white sm:text-4xl">
          Setup Guide &amp; Security Overview
        </h1>
        <p className="max-w-2xl text-sm leading-relaxed text-muted-foreground">
          SentinelAI uses your own Google Gemini API key to review GitHub Pull Requests
          automatically inside your private workspace.
        </p>
      </section>

      <section id="gemini-guide" className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 bg-white/[0.05] text-white">
              <KeyRound className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-xl font-semibold text-white">
                How to Get &amp; Add Your Gemini API Key
              </h2>
              <p className="text-xs text-muted-foreground">
                Every user connects their own private Gemini key
              </p>
            </div>
          </div>
          <a
            href="https://aistudio.google.com/apikey"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-xs font-semibold text-[#0A0B0E] transition hover:bg-zinc-200"
          >
            <span>Open Google AI Studio</span>
            <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          {GEMINI_STEPS.map((item) => (
            <div
              key={item.step}
              className="rounded-2xl border border-border bg-card p-5 shadow-card"
            >
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-full border border-white/15 bg-white/[0.06] text-xs font-semibold text-white">
                {item.step}
              </span>
              <h3 className="mt-3 text-sm font-semibold text-white">{item.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{item.detail}</p>
            </div>
          ))}
        </div>

        <div className="rounded-2xl border border-border bg-surface p-5 text-xs leading-relaxed text-slate-300">
          <p className="font-semibold text-white">Key security</p>
          <ul className="mt-2 space-y-1.5 text-muted-foreground">
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
              <span>
                Your key is encrypted at rest before saving and is never sent back to browser code
                or exposed in logs.
              </span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
              <span>
                If verification fails due to quota or revocation, generate a fresh key in Google AI
                Studio and replace or delete it anytime in Settings.
              </span>
            </li>
          </ul>
        </div>
      </section>

      <section
        id="github-setup"
        className="space-y-4 rounded-2xl border border-border bg-card p-6 shadow-card"
      >
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-white/10 bg-white/[0.05] text-white">
            <GitPullRequest className="h-4 w-4" />
          </span>
          <h2 className="text-lg font-semibold text-white">Connecting GitHub Repositories</h2>
        </div>
        <ol className="list-inside list-decimal space-y-2 text-xs leading-relaxed text-muted-foreground">
          <li>
            Sign in and open <span className="font-medium text-slate-200">Repositories</span> in
            your workspace sidebar.
          </li>
          <li>
            Click <span className="font-medium text-slate-200">Connect GitHub</span>, choose{" "}
            <span className="font-medium text-slate-200">Only select repositories</span> on GitHub,
            and authorize the installation.
          </li>
          <li>
            Once status reads <span className="font-medium text-emerald-400">Monitoring Active</span>,
            continue coding in your own editor—any pull request you open or update will be reviewed
            automatically.
          </li>
        </ol>
      </section>

      <div className="grid gap-5 md:grid-cols-2">
        <section
          id="privacy"
          className="rounded-2xl border border-border bg-card p-6 shadow-card"
        >
          <div className="flex items-center gap-2.5 text-white">
            <ShieldCheck className="h-4 w-4 text-muted-foreground" />
            <h2 className="text-base font-semibold">Privacy &amp; Security</h2>
          </div>
          <p className="mt-2.5 text-xs leading-relaxed text-muted-foreground">
            Submitted repository code is never executed, API keys stay encrypted on our servers, and
            SentinelAI only posts non-blocking comment reviews.
          </p>
        </section>

        <section id="terms" className="rounded-2xl border border-border bg-card p-6 shadow-card">
          <h2 className="text-base font-semibold text-white">Terms of Service</h2>
          <p className="mt-2.5 text-xs leading-relaxed text-muted-foreground">
            SentinelAI provides AI-assisted security review insights using your Gemini API key and
            does not replace comprehensive security audits, penetration testing, or human review.
          </p>
        </section>
      </div>

      <div className="flex justify-end">
        <Link
          href="/register"
          className="inline-flex items-center gap-1.5 rounded-full bg-white px-5 py-2.5 text-xs font-semibold text-[#0A0B0E] transition hover:bg-zinc-200"
        >
          <span>Create Workspace</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </main>
  );
}
