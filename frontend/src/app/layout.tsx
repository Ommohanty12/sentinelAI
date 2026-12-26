import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SentinelAI — Automated GitHub Pull Request Security",
  description:
    "Automated security and code reviews for GitHub Pull Requests, built for modern engineering teams.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-background font-sans text-foreground antialiased selection:bg-white/20 selection:text-white">
        {children}
      </body>
    </html>
  );
}
