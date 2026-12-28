"use client";

import { useState } from "react";
import { Loader2 } from "lucide-react";
import {
  GoogleIcon,
  type OAuthProvider,
  signInWithOAuthProvider,
} from "@/components/auth/google-auth-button";

type OAuthButtonsProps = {
  nextPath?: string;
  onError: (message: string | null) => void;
};

export function OAuthButtons({ nextPath, onError }: OAuthButtonsProps) {
  const [activeProvider, setActiveProvider] = useState<OAuthProvider | null>(null);

  async function handleOAuth(provider: OAuthProvider) {
    onError(null);
    setActiveProvider(provider);
    try {
      const errorMessage = await signInWithOAuthProvider(provider, nextPath);
      if (errorMessage) {
        onError(errorMessage);
        setActiveProvider(null);
      }
    } catch {
      onError("Unable to start OAuth sign in right now. Please try again.");
      setActiveProvider(null);
    }
  }

  return (
    <div className="grid grid-cols-2 gap-3">
      <button
        type="button"
        disabled={activeProvider !== null}
        onClick={() => handleOAuth("google")}
        className="inline-flex items-center justify-center gap-2 rounded-xl border border-border bg-card py-2.5 text-xs font-medium text-slate-200 transition hover:border-white/20 hover:bg-elevated disabled:opacity-50"
      >
        {activeProvider === "google" ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <GoogleIcon className="h-3.5 w-3.5" />
        )}
        <span>Google</span>
      </button>
      <button
        type="button"
        disabled={activeProvider !== null}
        onClick={() => handleOAuth("github")}
        className="inline-flex items-center justify-center gap-2 rounded-xl border border-border bg-card py-2.5 text-xs font-medium text-slate-200 transition hover:border-white/20 hover:bg-elevated disabled:opacity-50"
      >
        {activeProvider === "github" && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
        <span>GitHub</span>
      </button>
    </div>
  );
}
