"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import { createClient } from "@/lib/supabase/client";

export type OAuthProvider = "google" | "github";

export async function signInWithOAuthProvider(
  provider: OAuthProvider,
  nextPath?: string,
): Promise<string | null> {
  const supabase = createClient();
  const callbackUrl = new URL("/auth/callback", window.location.origin);
  if (nextPath) {
    callbackUrl.searchParams.set("next", nextPath);
  }

  const { error } = await supabase.auth.signInWithOAuth({
    provider,
    options: {
      redirectTo: callbackUrl.toString(),
    },
  });
  return error ? error.message : null;
}

export function GoogleIcon({ className = "h-4 w-4" }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M12 10.2v3.9h5.5c-.24 1.25-.96 2.31-2.04 3.02l3.3 2.56c1.92-1.77 3.04-4.38 3.04-7.48 0-.72-.06-1.41-.19-2.08H12z"
      />
      <path
        fill="#34A853"
        d="M12 22c2.75 0 5.06-.91 6.75-2.47l-3.3-2.56c-.91.61-2.08.97-3.45.97-2.65 0-4.9-1.79-5.7-4.2H2.89v2.64A10.19 10.19 0 0 0 12 22z"
      />
      <path
        fill="#4A90E2"
        d="M6.3 13.74A6.13 6.13 0 0 1 5.98 12c0-.61.11-1.2.32-1.74V7.62H2.89A10.19 10.19 0 0 0 1.8 12c0 1.64.39 3.2 1.09 4.38l3.41-2.64z"
      />
      <path
        fill="#FBBC05"
        d="M12 6.06c1.5 0 2.84.52 3.9 1.53l2.92-2.92C17.05 3.03 14.74 2 12 2 8.02 2 4.58 4.28 2.89 7.62l3.41 2.64c.8-2.41 3.05-4.2 5.7-4.2z"
      />
    </svg>
  );
}

type GoogleAuthButtonProps = {
  label?: string;
  nextPath?: string;
  className?: string;
  onError?: (message: string) => void;
};

export function GoogleAuthButton({
  label = "Continue with Google",
  nextPath,
  className,
  onError,
}: GoogleAuthButtonProps) {
  const [loading, setLoading] = useState(false);
  const [inlineError, setInlineError] = useState<string | null>(null);

  async function handleGoogleSignIn() {
    setInlineError(null);
    setLoading(true);
    try {
      const errorMessage = await signInWithOAuthProvider("google", nextPath);
      if (errorMessage) {
        if (onError) {
          onError(errorMessage);
        } else {
          setInlineError(errorMessage);
        }
        setLoading(false);
      }
    } catch {
      const msg = "Unable to connect to Google right now. Please try again.";
      if (onError) {
        onError(msg);
      } else {
        setInlineError(msg);
      }
      setLoading(false);
    }
  }

  return (
    <div className="inline-flex flex-col items-center">
      <button
        type="button"
        disabled={loading}
        onClick={handleGoogleSignIn}
        className={
          className ??
          "inline-flex items-center justify-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-2.5 text-xs font-semibold text-white transition hover:bg-white/[0.12] disabled:opacity-50"
        }
      >
        {loading ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <GoogleIcon className="h-3.5 w-3.5" />
        )}
        <span>{loading ? "Redirecting..." : label}</span>
      </button>
      {inlineError && !onError && (
        <p className="mt-2 text-xs font-medium text-red-400">{inlineError}</p>
      )}
    </div>
  );
}
