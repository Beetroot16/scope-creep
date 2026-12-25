import { execFileSync } from "node:child_process";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Which code this page is, so the game server can refuse a page that does not match it.
function commit() {
  if (process.env.VERCEL_GIT_COMMIT_SHA) return process.env.VERCEL_GIT_COMMIT_SHA;
  try {
    const git = (...args) => execFileSync("git", args, { encoding: "utf8" }).trim();
    return git("status", "--porcelain", "--", ".") ? "uncommitted" : git("rev-parse", "HEAD");
  } catch { return "unknown"; }
}

export default defineConfig(({ command }) => ({
  plugins: [react()],
  define: { __CODE__: JSON.stringify(command === "serve" ? "dev" : commit()) },
}));
