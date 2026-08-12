import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "rgba(15, 18, 28, 0.82)",
        surface: "rgba(30, 34, 48, 0.6)",
        "surface-hover": "rgba(35, 41, 57, 0.6)",
        border: "rgba(255, 255, 255, 0.08)",
        "text-primary": "#E6E9F0",
        "text-secondary": "#9AA3B2",
        accent: "#6366F1",
        success: "#34D399",
        danger: "#F87171",
        warning: "#FBBF24",
      },
      fontFamily: {
        sans: ['-apple-system', '"Segoe UI"', "Roboto", "Ubuntu", "sans-serif"],
      },
      fontSize: {
        question: ["15px", "1.5"],
        body: ["13px", "1.5"],
        transcript: ["12px", "1.5"],
      },
      borderRadius: {
        border: "1px",
        panel: "12px",
        card: "8px",
      },
      spacing: {
        16: "16px",
        12: "12px",
        8: "8px",
      },
      boxShadow: {
        chip: "0 4px 12px rgba(0, 0, 0, 0.4)",
        "chip-hover": "0 6px 20px rgba(0, 0, 0, 0.5)",
        glow: "0 0 0 1px rgba(99, 102, 241, 0.35), 0 4px 16px rgba(99, 102, 241, 0.25)",
        "accent-soft": "0 2px 8px rgba(99, 102, 241, 0.35)",
        "control-active": "0 1px 2px rgba(0, 0, 0, 0.3)",
      },
      keyframes: {
        "bubble-in": {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "dot-wave": {
          "0%, 100%": { transform: "translateY(0)", opacity: "0.4" },
          "50%": { transform: "translateY(-3px)", opacity: "1" },
        },
        "pulse-dot": {
          "0%, 100%": { opacity: "1" },
          "50%": { opacity: "0.35" },
        },
      },
      animation: {
        "bubble-in": "bubble-in 0.25s ease-out both",
        "dot-wave": "dot-wave 1.1s ease-in-out infinite",
        "pulse-dot": "pulse-dot 1.6s ease-in-out infinite",
      },
    },
  },
  plugins: [],
} satisfies Config;