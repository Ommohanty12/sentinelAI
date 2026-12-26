import type { Config } from "tailwindcss";

const config: Config = {
  darkMode: ["class"],
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        background: "#0A0B0E",
        surface: "#111318",
        card: "#14171D",
        elevated: "#1A1E26",
        editor: "#0D0F13",
        primary: {
          DEFAULT: "#FFFFFF",
          hover: "#E4E6EB",
          foreground: "#0A0B0E",
        },
        secondary: {
          DEFAULT: "#1A1E26",
          foreground: "#F4F5F7",
        },
        accent: {
          DEFAULT: "#60A5FA",
          soft: "rgba(96, 165, 250, 0.12)",
        },
        success: "#22C55E",
        warning: "#F59E0B",
        critical: "#EF4444",
        foreground: "#F4F5F7",
        muted: {
          DEFAULT: "#181B22",
          foreground: "#8A909C",
        },
        border: "#222630",
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-jetbrains-mono)", "monospace"],
      },
      boxShadow: {
        card: "0 1px 0 0 rgba(255, 255, 255, 0.04) inset, 0 8px 24px -12px rgba(0, 0, 0, 0.7)",
        elevated:
          "0 1px 0 0 rgba(255, 255, 255, 0.06) inset, 0 24px 60px -15px rgba(0, 0, 0, 0.85)",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;
