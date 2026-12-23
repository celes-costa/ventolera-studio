import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { MantineProvider } from "@mantine/core";
import { Notifications } from "@mantine/notifications";
import "@mantine/core/styles.css";
import "@mantine/notifications/styles.css";
import "@mantine/dropzone/styles.css";
import "./estilos.css";
import { tema } from "./tema.js";
import App from "./App.jsx";

createRoot(document.getElementById("raiz")).render(
  <StrictMode>
    <MantineProvider theme={tema} defaultColorScheme="light">
      {/* Arriba: abajo tapaba los botones que tocan después (I59). */}
      <Notifications position="top-center" />
      <App />
    </MantineProvider>
  </StrictMode>,
);
