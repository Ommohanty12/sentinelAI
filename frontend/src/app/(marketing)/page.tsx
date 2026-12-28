import Link from "next/link";
import {
  Activity,
  ChevronRight,
  Database,
  FileWarning,
  GitPullRequest,
  KeyRound,
  Lock,
  ShieldCheck,
  Terminal,
} from "lucide-react";
import { GoogleAuthButton } from "@/components/auth/google-auth-button";

const SUPPORTED_ECOSYSTEMS = [
  "Python",
  "TypeScript",
  "JavaScript",
  "Go",
  "Java",
  "GitHub",
];

const WORKFLOW_CARDS = [
  {
    icon: KeyRound,
    tag: "01 · API Key",
    title: "Connect your Gemini key",
    description:
      "Follow our built-in walkthrough to generate a free key in Google AI Studio. Keys are encrypted at rest and never shared.",
    href: "/docs#gemini-guide",
    cta: "Read setup guide",
  },
  {
    icon: GitPullRequest,
    tag: "02 · Repositories",
    title: "Authorize selected repos",
    description:
      "Install the GitHub App on only the repositories you choose, with read-only code access and review comment permissions.",
    href: "/docs#github-setup",
    cta: "View permissions",
  },
  {
    icon: Activity,
    tag: "03 · Pull Requests",
    title: "Review every PR automatically",
    description:
      "Keep working in your favorite editor. Every pull request opened or updated receives actionable feedback and dashboard insights.",
    href: "/register",
    cta: "Get started",
  },
];

const CAPABILITIES = [
  {
    icon: ShieldCheck,
    title: "Line-Accurate Findings",
    description:
      "Every issue is anchored directly to modified diff lines so developers see the exact spot to fix.",
  },
  {
    icon: Database,
    title: "Injection & Auth Checks",
    description:
      "Catches SQL injection, broken access checks, unsafe deserialization, and common OWASP risks on every push.",
  },
  {
    icon: KeyRound,
    title: "Secret Leak Protection",
    description:
      "Flags committed credentials while automatically masking sensitive tokens inside reports and review comments.",
  },
  {
    icon: Lock,
    title: "Zero Code Execution",
    description:
      "Your source code is inspected statically and never compiled, imported, or executed on external servers.",
  },
  {
    icon: GitPullRequest,
    title: "Non-Blocking Comments",
    description:
      "Publishes structured review comments directly on your pull requests without ever auto-approving or blocking merges.",
  },
  {
    icon: FileWarning,
    title: "Always Up-to-Date Risk",
    description:
      "Pushing fixes to an open PR automatically updates your findings so resolved vulnerabilities leave your dashboard.",
  },
];

const PREVIEW_REPOS = [
  { repo: "api-gateway", pr: "#108", status: "Critical", badge: "text-red-400 bg-red-500/10 border-red-500/20" },
  { repo: "auth-service", pr: "#42", status: "Clean", badge: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" },
  { repo: "billing-core", pr: "#19", status: "Medium", badge: "text-amber-300 bg-amber-500/10 border-amber-500/20" },
  { repo: "web-client", pr: "#74", status: "Clean", badge: "text-emerald-400 bg-emerald-500/10 border-emerald-500/20" },
];

export default function LandingPage() {
  return (
    <main className="studio-spotlight bg-background">
      {/* Centered Hero */}
      <section className="mx-auto max-w-6xl px-6 pb-16 pt-20 text-center sm:pt-24">
        <Link
          href="/docs#gemini-guide"
          className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.04] px-3.5 py-1 text-xs font-medium text-slate-300 transition hover:border-white/20 hover:text-white"
        >
          <span>Automated GitHub PR Security</span>
          <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
        </Link>

        <h1 className="mx-auto mt-6 max-w-3xl text-4xl font-semibold leading-[1.06] tracking-tight text-white sm:text-6xl">
          Protect your codebase with automated PR reviews.
        </h1>

        <p className="mx-auto mt-5 max-w-xl text-sm leading-relaxed text-muted-foreground sm:text-base">
          Continuous security analysis for GitHub Pull Requests. Catch vulnerabilities on changed
          lines before code ever reaches production.
        </p>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <GoogleAuthButton label="Continue with Google" />
          <Link
            href="/register"
            className="inline-flex items-center gap-1.5 rounded-full bg-white px-6 py-2.5 text-xs font-semibold text-[#0A0B0E] shadow-sm transition hover:bg-zinc-200"
          >
            <span>Get Started for Free</span>
            <ChevronRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            href="/docs#gemini-guide"
            className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.03] px-5 py-2.5 text-xs font-medium text-slate-200 transition hover:bg-white/[0.08]"
          >
            <span>Setup Guide</span>
          </Link>
        </div>

        {/* 2-Card Asymmetric Showcase */}
        <div className="mt-14 grid gap-5 text-left lg:grid-cols-12">
          <div className="bento-sheen relative flex flex-col justify-between overflow-hidden rounded-2xl border border-border bg-card p-6 shadow-elevated lg:col-span-5">
            <div>
              <p className="text-sm font-medium text-white">Catch real flaws, not noise</p>
              <p className="mt-1 text-xs text-muted-foreground">
                Focused inspection on incoming pull request diffs.
              </p>

              <div className="mt-5 rounded-xl border border-border bg-editor p-4 font-mono text-[11px] leading-relaxed text-slate-300">
                <div className="mb-2.5 flex items-center justify-between border-b border-white/[0.06] pb-2 text-[10px] text-muted-foreground">
                  <span>app/auth/session.py</span>
                  <span className="rounded bg-red-500/15 px-1.5 py-0.5 text-red-400">Line 17</span>
                </div>
                <p className="text-slate-500">16 &nbsp; def fetch_user(cursor, email):</p>
                <p className="rounded bg-red-500/10 px-1 text-red-300">
                  17 + &nbsp; q = f&quot;SELECT * FROM users WHERE email=&apos;&#123;email&#125;&apos;&quot;
                </p>
                <p className="text-slate-400">18 &nbsp;&nbsp;&nbsp; return cursor.execute(q)</p>
              </div>
            </div>

            <div className="mt-6 rounded-xl border border-white/10 bg-surface/95 p-4 backdrop-blur-sm">
              <p className="text-xs leading-relaxed text-slate-300">
                &ldquo;Unsanitized string interpolation in SQL query allows authentication bypass.
                Use parameterized placeholders before merging.&rdquo;
              </p>
              <div className="mt-3 flex items-center gap-2.5">
                <span className="flex h-7 w-7 items-center justify-center rounded-full border border-white/15 bg-white/[0.08] text-[10px] font-semibold text-white">
                  S
                </span>
                <div>
                  <p className="text-xs font-semibold text-white">SentinelAI</p>
                  <p className="text-[11px] text-muted-foreground">
                    Pull Request #42 · Comment review
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="bento-sheen flex flex-col justify-between rounded-2xl border border-border bg-card p-6 shadow-elevated lg:col-span-7">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-white">Continuous PR monitoring</p>
              <span className="rounded-full border border-white/10 bg-white/[0.04] px-2.5 py-0.5 text-[11px] text-muted-foreground">
                Live GitHub sync
              </span>
            </div>

            <div className="mt-5 grid gap-4 md:grid-cols-12">
              <div className="space-y-3 md:col-span-5">
                <div className="rounded-xl border border-border bg-surface p-4">
                  <div className="flex items-baseline justify-between">
                    <div>
                      <p className="text-[11px] text-muted-foreground">PR Scans (30d)</p>
                      <p className="mt-0.5 text-xl font-semibold text-white">142</p>
                    </div>
                    <span className="text-[11px] font-medium text-emerald-400">98% resolved</span>
                  </div>

                  <svg
                    viewBox="0 0 220 74"
                    className="mt-3 h-16 w-full overflow-visible"
                    aria-hidden="true"
                  >
                    <defs>
                      <linearGradient id="heroCurve" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#60A5FA" stopOpacity="0.28" />
                        <stop offset="100%" stopColor="#60A5FA" stopOpacity="0" />
                      </linearGradient>
                    </defs>
                    <path
                      d="M 0 58 C 28 54, 42 40, 72 44 C 102 48, 120 20, 152 24 C 180 28, 198 10, 220 14 L 220 74 L 0 74 Z"
                      fill="url(#heroCurve)"
                    />
                    <path
                      d="M 0 58 C 28 54, 42 40, 72 44 C 102 48, 120 20, 152 24 C 180 28, 198 10, 220 14"
                      fill="none"
                      stroke="#60A5FA"
                      strokeWidth="2"
                    />
                    <circle cx="152" cy="24" r="3.5" fill="#FFFFFF" stroke="#60A5FA" strokeWidth="2" />
                  </svg>
                </div>

                <div className="rounded-xl border border-border bg-surface p-4">
                  <p className="text-lg font-semibold text-white">2.4s</p>
                  <p className="text-[11px] text-muted-foreground">Median PR review latency</p>
                  <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-white/[0.06]">
                    <div className="h-full w-4/5 rounded-full bg-white/80" />
                  </div>
                </div>
              </div>

              <div className="space-y-3 md:col-span-7">
                <div className="flex items-center justify-between rounded-xl border border-border bg-surface px-3.5 py-2.5">
                  <span className="text-xs font-medium text-muted-foreground">Checks</span>
                  <div className="flex items-center gap-1.5 text-slate-300">
                    {[GitPullRequest, ShieldCheck, KeyRound, Terminal].map((Icon, idx) => (
                      <span
                        key={idx}
                        className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/10 bg-white/[0.03]"
                      >
                        <Icon className="h-3.5 w-3.5" />
                      </span>
                    ))}
                  </div>
                </div>

                <div className="rounded-xl border border-border bg-surface p-3">
                  <div className="grid grid-cols-12 border-b border-border pb-2 text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                    <span className="col-span-6">Repository</span>
                    <span className="col-span-2">PR</span>
                    <span className="col-span-4 text-right">Status</span>
                  </div>
                  <div className="divide-y divide-border/70">
                    {PREVIEW_REPOS.map((row) => (
                      <div
                        key={row.repo}
                        className="grid grid-cols-12 items-center py-2.5 text-xs"
                      >
                        <span className="col-span-6 truncate font-medium text-slate-200">
                          {row.repo}
                        </span>
                        <span className="col-span-2 font-mono text-[11px] text-muted-foreground">
                          {row.pr}
                        </span>
                        <span className="col-span-4 text-right">
                          <span
                            className={`inline-block rounded-full border px-2 py-0.5 text-[10px] font-medium ${row.badge}`}
                          >
                            {row.status}
                          </span>
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>

            <p className="mt-5 text-xs text-muted-foreground">
              Work in your editor as usual — SentinelAI automatically reviews every pull request and
              updates your dashboard.
            </p>
          </div>
        </div>
      </section>

      {/* Supported Languages / Ecosystems Strip */}
      <section className="border-y border-border/70 bg-surface/40 py-12">
        <div className="mx-auto max-w-6xl px-6 text-center">
          <p className="text-xs font-medium text-muted-foreground">
            Designed for teams shipping production code across modern stacks
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-x-12 gap-y-4">
            {SUPPORTED_ECOSYSTEMS.map((item) => (
              <span
                key={item}
                className="text-sm font-semibold tracking-tight text-slate-400/80 transition hover:text-white"
              >
                {item}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* Workflow Section */}
      <section id="how-it-works" className="mx-auto max-w-6xl px-6 py-20 text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] font-medium text-slate-300">
          <span>Workflow</span>
        </span>
        <h2 className="mx-auto mt-4 max-w-2xl text-3xl font-semibold tracking-tight text-white sm:text-4xl">
          Verify pull requests before they leave the branch
        </h2>
        <p className="mx-auto mt-3 max-w-lg text-sm text-muted-foreground">
          Connect your Gemini API key and GitHub repositories once, then let automated reviews run
          quietly on every pull request.
        </p>

        <div className="mt-12 grid gap-5 text-left md:grid-cols-3">
          {WORKFLOW_CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.title}
                className="bento-sheen flex flex-col justify-between rounded-2xl border border-border bg-card p-6 shadow-card transition hover:border-white/20"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-medium text-muted-foreground">
                      {card.tag}
                    </span>
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-white/10 bg-white/[0.04] text-slate-200">
                      <Icon className="h-4 w-4" />
                    </span>
                  </div>
                  <h3 className="mt-5 text-base font-semibold text-white">{card.title}</h3>
                  <p className="mt-2 text-xs leading-relaxed text-muted-foreground">
                    {card.description}
                  </p>
                </div>

                <Link
                  href={card.href}
                  className="mt-6 inline-flex items-center gap-1 text-xs font-medium text-slate-200 transition hover:text-white"
                >
                  <span>{card.cta}</span>
                  <ChevronRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            );
          })}
        </div>
      </section>

      {/* Capabilities Grid */}
      <section id="features" className="border-t border-border bg-surface/30 py-20">
        <div className="mx-auto max-w-6xl px-6">
          <div className="max-w-xl">
            <p className="text-xs font-medium uppercase tracking-wider text-muted-foreground">
              Security &amp; Privacy
            </p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
              Built for private, trustworthy code review
            </h2>
            <p className="mt-2 text-sm text-muted-foreground">
              Every workspace keeps credentials encrypted, repositories separated, and pull request
              decisions in your team&apos;s hands.
            </p>
          </div>

          <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {CAPABILITIES.map((cap) => {
              const Icon = cap.icon;
              return (
                <div
                  key={cap.title}
                  className="rounded-2xl border border-border bg-card p-6 shadow-card transition hover:border-white/15"
                >
                  <span className="flex h-9 w-9 items-center justify-center rounded-lg border border-white/10 bg-white/[0.04] text-white">
                    <Icon className="h-4 w-4" />
                  </span>
                  <h3 className="mt-4 text-sm font-semibold text-white">{cap.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">
                    {cap.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>
    </main>
  );
}
