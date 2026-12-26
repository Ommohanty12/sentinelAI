"use client";

import { useEffect, useState } from "react";
import { DashboardHeader } from "@/components/layout/header";
import { Sidebar } from "@/components/layout/sidebar";
import { getMyProfile } from "@/lib/api/users";
import type { UserProfile } from "@/types/api";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const [profile, setProfile] = useState<UserProfile | null>(null);

  useEffect(() => {
    let active = true;
    getMyProfile()
      .then((data) => {
        if (active) setProfile(data);
      })
      .catch(() => {
        // Handled by page-level API calls / middleware
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex min-h-screen bg-background">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <DashboardHeader
          userEmail={profile?.email ?? null}
          isAdmin={profile?.role === "admin"}
        />
        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
