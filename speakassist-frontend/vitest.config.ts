import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      include: ["src/components/**/*.{ts,tsx}", "src/hooks/**/*.{ts,tsx}", "src/api/**/*.{ts,tsx}"],
      thresholds: {
        statements: 80,
        branches: 80,
        functions: 80,
        lines: 80,
        "src/api/**": { statements: 60, branches: 60, functions: 60, lines: 60 },
        "src/components/**": { statements: 80, branches: 80, functions: 80, lines: 80 },
        "src/hooks/**": { statements: 80, branches: 80, functions: 80, lines: 80 },
      },
    },
  },
});