import Link from "next/link";
import { ChevronRight, Sparkles } from "lucide-react";

export function Navbar() {
  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2.5 text-foreground">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-white/15 bg-white/[0.06] text-white">
            <Sparkles className="h-3.5 w-3.5" />
          </span>
          <span className="text-[15px] font-semibold tracking-tight text-white">SentinelAI</span>
        </Link>

        <nav className="hidden items-center gap-7 text-xs font-medium text-muted-foreground md:flex">
          <Link href="/" className="transition hover:text-white">
            Home
          </Link>
          <Link href="/#features" className="transition hover:text-white">
            Features
          </Link>
          <Link href="/#how-it-works" className="transition hover:text-white">
            Workflow
          </Link>
          <Link href="/docs#gemini-guide" className="transition hover:text-white">
            Gemini Key Guide
          </Link>
          <Link href="/docs" className="transition hover:text-white">
            Docs
          </Link>
        </nav>

        <div className="flex items-center gap-4">
          <Link
            href="/login"
            className="text-xs font-medium text-muted-foreground transition hover:text-white"
          >
            Sign In
          </Link>
          <Link
            href="/register"
            className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-white/[0.05] px-4 py-1.5 text-xs font-medium text-white transition hover:bg-white/[0.1]"
          >
            <span>Get Started</span>
            <ChevronRight className="h-3.5 w-3.5 text-muted-foreground" />
          </Link>
        </div>
      </div>
    </header>
  );
}
