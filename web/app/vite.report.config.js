import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// the same report as one script and one style file. pramana/report.py puts both into report.html
export default defineConfig({
  plugins: [react(), tailwindcss()],
  define: { "process.env.NODE_ENV": '"production"' },
  build: {
    outDir: "../../pramana/assets", emptyOutDir: false, cssCodeSplit: false,
    lib: { entry: "src/standalone.jsx", name: "PramanaReport", formats: ["iife"], fileName: () => "report.js", cssFileName: "report" },
  },
});
