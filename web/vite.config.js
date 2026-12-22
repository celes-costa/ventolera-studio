import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Mantine y los iconos ocupan unos 220 kB comprimidos: aceptable para esta app.
  build: { chunkSizeWarningLimit: 800 },
});
