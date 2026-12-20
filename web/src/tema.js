// Sistema de diseño: Mantine con la identidad de Ventolera (azul noche, azul
// cielo, Hanken Grotesk para títulos e Inter para el texto), la misma que
// tenía la versión de Streamlit.
import { createTheme } from "@mantine/core";

export const tema = createTheme({
  primaryColor: "noche",
  primaryShade: 8,
  colors: {
    // De claro a oscuro; el 8 es el azul noche de la marca (#0A2540).
    noche: ["#eef3f8", "#dce6f0", "#b8c7d9", "#8ea6c1", "#5f81a5", "#3d6590", "#26507d", "#174b7a", "#0a2540", "#071a2e"],
    cielo: ["#eaf7ff", "#d5efff", "#b0e1ff", "#8fd3ff", "#62c1fb", "#3aaef2", "#1e97dc", "#0b7bbd", "#0b6bcb", "#08548f"],
  },
  fontFamily: "Inter, system-ui, sans-serif",
  headings: {
    fontFamily: '"Hanken Grotesk", Inter, system-ui, sans-serif',
    fontWeight: "650",
    sizes: {
      h1: { fontSize: "2rem", lineHeight: "1.2" },
      h2: { fontSize: "1.375rem" },
      h3: { fontSize: "1.125rem" },
      h4: { fontSize: "1rem" },
    },
  },
  defaultRadius: "md",
  cursorType: "pointer",
  components: {
    Card: { defaultProps: { withBorder: true, radius: "lg", shadow: "xs", padding: "lg" } },
    Paper: { defaultProps: { radius: "md" } },
    Button: { defaultProps: { radius: "md" } },
    TextInput: { defaultProps: { radius: "md" } },
    Textarea: { defaultProps: { radius: "md" } },
    Badge: { defaultProps: { radius: "xl", variant: "light" } },
    Tooltip: { defaultProps: { withArrow: true, multiline: true, maw: 280 } },
  },
});

// Cada estado con el mismo color en toda la app (I30).
export const COLOR_ESTADO = {
  borrador: "gray",
  en_revision: "orange",
  rechazado: "red",
  aprobado: "green",
};
