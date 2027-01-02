"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  Activity,
  Check,
  CheckCircle2,
  ChevronDown,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import {
  deleteProviderKey,
  getAIStatus,
  verifyAndSaveProviderKey,
} from "@/lib/api/ai-config";
import { ApiClientError } from "@/lib/api/client";
import type { AIProviderName, AIStatusResponse } from "@/types/api";

interface ProviderOption {
  id: AIProviderName;
  name: string;
  keyPrefixHint: string;
  tagline: string;
}

const AI_PROVIDERS: ProviderOption[] = [
  {
    id: "gemini",
    name: "Google Gemini",
    keyPrefixHint: "AIza...",
    tagline: "Free tier & fast reasoning",
  },
  {
    id: "anthropic",
    name: "Anthropic Claude",
    keyPrefixHint: "sk-ant-...",
    tagline: "Deep security & code comprehension",
  },
  {
    id: "groq",
    name: "Groq",
    keyPrefixHint: "gsk_...",
    tagline: "Ultra-low latency inference",
  },
  {
    id: "openai",
    name: "OpenAI",
    keyPrefixHint: "sk-...",
    tagline: "General-purpose flagship review",
  },
  {
    id: "mistral",
    name: "Mistral AI",
    keyPrefixHint: "API key",
    tagline: "Specialized code intelligence",
  },
  {
    id: "openrouter",
    name: "OpenRouter",
    keyPrefixHint: "sk-or-...",
    tagline: "Unified multi-company routing",
  },
];

function detectCompanyFromPrefix(rawKey: string): AIProviderName | null {
  const cleaned = rawKey.trim().replace(/^["']|["']$/g, "");
  if (cleaned.startsWith("AIza")) return "gemini";
  if (cleaned.startsWith("sk-ant-")) return "anthropic";
  if (cleaned.startsWith("sk-or-")) return "openrouter";
  if (cleaned.startsWith("gsk_")) return "groq";
  if (cleaned.startsWith("sk-")) return "openai";
  return null;
}

interface ProviderKeyFormProps {
  onConfigured?: (status: AIStatusResponse) => void;
}

export function ProviderKeyForm({ onConfigured }: ProviderKeyFormProps) {
  const [status, setStatus] = useState<AIStatusResponse | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [selectedProvider, setSelectedProvider] = useState<AIProviderName>("gemini");
  const [autoDetectedProvider, setAutoDetectedProvider] = useState<AIProviderName | null>(null);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [providerSearch, setProviderSearch] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [verifiedInfo, setVerifiedInfo] = useState<{
    message: string;
    latencyMs: number | null;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const dropdownRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    let active = true;
    getAIStatus()
      .then((data) => {
        if (!active) return;
        setStatus(data);
        if (data.active_provider) {
          setSelectedProvider(data.active_provider);
        } else if (data.provider) {
          setSelectedProvider(data.provider);
        }
      })
      .catch(() => {
        // Initial load errors surface on user interaction
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    function handleOutsideClick(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    return () => document.removeEventListener("mousedown", handleOutsideClick);
  }, []);

  const filteredProviders = useMemo(() => {
    const q = providerSearch.trim().toLowerCase();
    if (!q) return AI_PROVIDERS;
    return AI_PROVIDERS.filter(
      (p) =>
        p.name.toLowerCase().includes(q) ||
        p.id.toLowerCase().includes(q) ||
        p.tagline.toLowerCase().includes(q),
    );
  }, [providerSearch]);

  const activeCompany =
    AI_PROVIDERS.find((p) => p.id === selectedProvider) ?? AI_PROVIDERS[0];

  function handleKeyChange(value: string) {
    setApiKey(value);
    const detected = detectCompanyFromPrefix(value);
    setAutoDetectedProvider(detected);
    if (detected) {
      setSelectedProvider(detected);
    }
  }

  async function handleVerifyAndSave(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const cleaned = apiKey.trim();
    if (!cleaned) {
      setError("Please paste your AI provider API key first.");
      return;
    }
    setError(null);
    setVerifiedInfo(null);
    setSaving(true);
    try {
      const updated = await verifyAndSaveProviderKey(cleaned, selectedProvider);
      setStatus(updated);
      setApiKey("");
      setShowKey(false);
      setAutoDetectedProvider(null);
      setVerifiedInfo({
        message: `Connected to ${activeCompany.name} — encrypted and saved.`,
        latencyMs: updated.latency_ms ?? null,
      });
      onConfigured?.(updated);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to verify and save AI provider API key.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(providerToDelete?: AIProviderName) {
    setError(null);
    setVerifiedInfo(null);
    setDeleting(true);
    try {
      await deleteProviderKey(providerToDelete);
      const refreshed = await getAIStatus();
      setStatus(refreshed);
      onConfigured?.(refreshed);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to delete AI provider API key.",
      );
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div className="space-y-5 rounded-2xl border border-border bg-card p-6 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-white/10 bg-white/[0.05] text-white">
            <KeyRound className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-base font-semibold text-white">Universal AI Provider Key (BYOK)</h3>
            <p className="text-xs text-muted-foreground">
              Paste a key from any supported AI company—SentinelAI auto-detects the provider and
              selects the optimal code-review model automatically.
            </p>
          </div>
        </div>

        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/25 bg-emerald-500/10 px-3 py-1 text-[11px] font-medium text-emerald-300">
          <ShieldCheck className="h-3.5 w-3.5" />
          AES-256 Encrypted at Rest
        </span>
      </div>

      {status && status.configured && (
        <div className="space-y-2 rounded-xl border border-border bg-surface px-4 py-3 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <p className="font-semibold text-white">
                Active Provider:{" "}
                <span className="text-emerald-400">
                  {AI_PROVIDERS.find((p) => p.id === (status.active_provider ?? status.provider))
                    ?.name ?? status.provider.toUpperCase()}
                </span>
                <span className="ml-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase text-emerald-300">
                  {status.key_status}
                </span>
              </p>
              {status.key_hint && (
                <p className="font-mono text-[11px] text-muted-foreground">
                  Key: {status.key_hint}
                  {status.last_verified_at
                    ? ` · Verified ${new Date(status.last_verified_at).toLocaleString()}`
                    : ""}
                </p>
              )}
            </div>
            <button
              type="button"
              onClick={() => void handleDelete(status.active_provider ?? status.provider)}
              disabled={deleting}
              className="inline-flex items-center gap-1.5 rounded-full border border-red-500/25 bg-red-500/10 px-3 py-1.5 text-xs font-medium text-red-300 transition hover:bg-red-500/20 disabled:opacity-50"
            >
              <Trash2 className="h-3.5 w-3.5" />
              <span>{deleting ? "Removing..." : "Remove Key"}</span>
            </button>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-medium text-red-300">
          {error}
        </div>
      )}

      {verifiedInfo && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/25 bg-emerald-500/10 px-4 py-3 text-xs font-medium text-emerald-300">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>{verifiedInfo.message}</span>
          </div>
          {verifiedInfo.latencyMs !== null && (
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[11px] text-emerald-200">
              <Activity className="h-3 w-3" />
              Ping {verifiedInfo.latencyMs} ms
            </span>
          )}
        </div>
      )}

      <form onSubmit={handleVerifyAndSave} className="space-y-4">
        {/* Step 1: Masked API Key Input with Prefix Auto-Detection */}
        <div>
          <div className="mb-1.5 flex items-center justify-between gap-2">
            <label className="text-xs font-medium text-slate-300">
              1. Paste API Key (AIza..., sk-ant-..., gsk_..., sk-or-..., sk-...)
            </label>
            {autoDetectedProvider && (
              <span className="inline-flex items-center gap-1 rounded-full border border-white/15 bg-white/[0.06] px-2.5 py-0.5 text-[11px] font-medium text-slate-200">
                <Sparkles className="h-3 w-3 text-accent" />
                Auto-detected:{" "}
                {AI_PROVIDERS.find((p) => p.id === autoDetectedProvider)?.name ??
                  autoDetectedProvider}
              </span>
            )}
          </div>
          <div className="relative">
            <input
              type={showKey ? "text" : "password"}
              value={apiKey}
              onChange={(e) => handleKeyChange(e.target.value)}
              placeholder={activeCompany.keyPrefixHint}
              autoComplete="off"
              spellCheck={false}
              className="w-full rounded-xl border border-border bg-surface py-2.5 pl-3.5 pr-11 font-mono text-sm text-white placeholder:text-slate-600 outline-none focus:border-white/30"
            />
            <button
              type="button"
              aria-label={showKey ? "Hide API key" : "Show API key"}
              onClick={() => setShowKey((prev) => !prev)}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground transition hover:text-white"
            >
              {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {/* Step 2: Searchable AI Company Selector + Verify & Save */}
        <div className="grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
          <div className="relative" ref={dropdownRef}>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">
              2. AI Provider Company
            </label>
            <button
              type="button"
              aria-haspopup="listbox"
              aria-expanded={dropdownOpen}
              onClick={() => setDropdownOpen((prev) => !prev)}
              className="flex w-full items-center justify-between rounded-xl border border-border bg-surface px-3.5 py-2.5 text-left text-xs text-white transition hover:border-white/25"
            >
              <span className="flex items-center gap-2">
                <span className="font-semibold">{activeCompany.name}</span>
                <span className="text-[11px] text-muted-foreground">· {activeCompany.tagline}</span>
              </span>
              <ChevronDown className="h-4 w-4 text-muted-foreground" />
            </button>

            {dropdownOpen && (
              <div className="absolute z-30 mt-2 w-full rounded-xl border border-border bg-card p-2 shadow-elevated">
                <div className="relative mb-2">
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                  <input
                    type="text"
                    value={providerSearch}
                    onChange={(e) => setProviderSearch(e.target.value)}
                    placeholder="Search provider company..."
                    className="w-full rounded-lg border border-border bg-surface py-1.5 pl-8 pr-3 text-xs text-white placeholder:text-slate-500 outline-none focus:border-white/25"
                  />
                </div>
                <ul role="listbox" className="max-h-56 space-y-1 overflow-y-auto">
                  {filteredProviders.length === 0 ? (
                    <li className="px-3 py-2 text-xs text-muted-foreground">
                      No matching provider found.
                    </li>
                  ) : (
                    filteredProviders.map((provider) => {
                      const isSelected = provider.id === selectedProvider;
                      return (
                        <li key={provider.id}>
                          <button
                            type="button"
                            onClick={() => {
                              setSelectedProvider(provider.id);
                              setDropdownOpen(false);
                              setProviderSearch("");
                            }}
                            className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs transition ${
                              isSelected
                                ? "bg-white/[0.08] text-white"
                                : "text-slate-300 hover:bg-white/[0.04] hover:text-white"
                            }`}
                          >
                            <div>
                              <p className="font-medium">{provider.name}</p>
                              <p className="text-[11px] text-muted-foreground">
                                {provider.tagline}
                              </p>
                            </div>
                            {isSelected && <Check className="h-3.5 w-3.5 text-emerald-400" />}
                          </button>
                        </li>
                      );
                    })
                  )}
                </ul>
              </div>
            )}
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex h-[40px] items-center justify-center gap-2 rounded-full bg-primary px-5 text-xs font-semibold text-primary-foreground transition hover:bg-primary-hover disabled:opacity-50"
          >
            {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            <span>{saving ? "Verifying..." : "Verify & Save"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}
