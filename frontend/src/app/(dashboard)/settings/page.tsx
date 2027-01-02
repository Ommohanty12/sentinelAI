"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { ProviderKeyForm } from "@/components/ai-config/provider-key-form";
import { deleteMyAccount, exportMyData, getMyProfile, updateMyProfile } from "@/lib/api/users";
import { createClient } from "@/lib/supabase/client";
import type { UserProfile } from "@/types/api";

export default function SettingsPage() {
  const router = useRouter();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [fullName, setFullName] = useState("");
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [deleteConfirm, setDeleteConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getMyProfile()
      .then((p) => {
        setProfile(p);
        setFullName(p.full_name ?? "");
      })
      .catch(() => {
        // Handled cleanly
      });
  }, []);

  async function handleSaveProfile(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setSaveMessage(null);
    try {
      const updated = await updateMyProfile({ full_name: fullName });
      setProfile(updated);
      setSaveMessage("Profile saved.");
    } catch {
      setError("Unable to update profile.");
    }
  }

  async function handleExport() {
    try {
      const exported = await exportMyData();
      const blob = new Blob([JSON.stringify(exported, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "sentinelai-export.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setError("Unable to export account data.");
    }
  }

  async function handleDeleteAccount() {
    if (deleteConfirm !== "DELETE") {
      setError('Type "DELETE" to confirm account deletion.');
      return;
    }
    try {
      await deleteMyAccount();
      const supabase = createClient();
      await supabase.auth.signOut();
      router.push("/");
    } catch {
      setError("Unable to delete account.");
    }
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-white">
          Account &amp; Integration Settings
        </h1>
        <p className="mt-1 text-xs text-muted-foreground">
          Manage your profile, Gemini API key, GitHub integration, and account data.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/25 bg-red-500/10 px-4 py-3 text-xs font-medium text-red-300">
          {error}
        </div>
      )}

      <section className="rounded-2xl border border-border bg-card p-6 shadow-card">
        <h2 className="text-sm font-semibold text-white">Profile</h2>
        <form onSubmit={handleSaveProfile} className="mt-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                Full Name
              </label>
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-xl border border-border bg-surface px-3.5 py-2 text-sm text-white outline-none focus:border-white/30"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-muted-foreground">
                Email
              </label>
              <input
                type="text"
                disabled
                value={profile?.email ?? ""}
                className="w-full rounded-xl border border-border bg-muted px-3.5 py-2 text-sm text-muted-foreground"
              />
            </div>
          </div>
          {saveMessage && <p className="text-xs font-medium text-emerald-400">{saveMessage}</p>}
          <button
            type="submit"
            className="rounded-full bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground transition hover:bg-primary-hover"
          >
            Save Profile
          </button>
        </form>
      </section>

      <section>
        <ProviderKeyForm />
      </section>

      <section className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-border bg-card p-6 shadow-card">
        <div>
          <h2 className="text-sm font-semibold text-white">GitHub Integration</h2>
          <p className="mt-0.5 text-xs text-muted-foreground">
            Manage installed GitHub repositories and pull request monitoring status.
          </p>
        </div>
        <Link
          href="/repositories"
          className="rounded-full border border-white/15 bg-white/[0.04] px-4 py-2 text-xs font-medium text-white transition hover:bg-white/[0.1]"
        >
          Manage Repositories
        </Link>
      </section>

      <section className="space-y-4 rounded-2xl border border-red-500/20 bg-card p-6 shadow-card">
        <h2 className="text-sm font-semibold text-white">Data Export &amp; Account Deletion</h2>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={handleExport}
            className="rounded-full border border-white/15 bg-white/[0.04] px-4 py-2 text-xs font-medium text-white transition hover:bg-white/[0.1]"
          >
            Export My Data (JSON)
          </button>
        </div>
        <div className="border-t border-border pt-4">
          <p className="text-xs text-muted-foreground">
            Permanently delete your account, encrypted Gemini key, and scan history. Type{" "}
            <span className="font-mono text-white">DELETE</span> to confirm:
          </p>
          <div className="mt-3 flex flex-wrap gap-3">
            <input
              type="text"
              value={deleteConfirm}
              onChange={(e) => setDeleteConfirm(e.target.value)}
              placeholder="DELETE"
              className="rounded-xl border border-border bg-surface px-3.5 py-2 text-xs text-white placeholder:text-slate-600 outline-none focus:border-red-500/40"
            />
            <button
              type="button"
              onClick={handleDeleteAccount}
              className="rounded-full border border-red-500/25 bg-red-500/10 px-4 py-2 text-xs font-medium text-red-300 transition hover:bg-red-500/20"
            >
              Delete Account
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
