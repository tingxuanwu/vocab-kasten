// A client-only single-page app: `npm run build` writes static files to dist/ (index.html,
// hashed assets in dist/assets/, and everything in public/). Any static file server that answers
// unknown paths with index.html can serve it.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { tanstackRouter } from "@tanstack/router-plugin/vite";

export default defineConfig({
  plugins: [
    // Must come before react(): it generates src/routeTree.gen.ts and splits each route's
    // component into its own chunk.
    tanstackRouter({ target: "react", autoCodeSplitting: true }),
    react(),
    tailwindcss(),
  ],
  // Resolves the `@/` alias from tsconfig.json's paths.
  resolve: { tsconfigPaths: true },
  // Lightning CSS instead of PostCSS: it adds the vendor prefixes the design relies on, such as
  // -webkit-text-decoration for the underline in the logo. It comes with Vite.
  css: { transformer: "lightningcss" },
  server: {
    // All interfaces, so the Codespace's port forwarding reaches it. Port 8080 is fixed: the E2E
    // config and the docs use it, so a busy port fails instead of moving to another one.
    host: "::",
    port: 8080,
    strictPort: true,
    // Dev only: the browser calls same-origin /api and Vite forwards it to the backend,
    // keeping the /api prefix (the backend serves under /api). `vite preview` uses it too.
    proxy: {
      "/api": { target: "http://localhost:8000" },
    },
  },
});
