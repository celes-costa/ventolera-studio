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
  fontSizes: { xs: "0.8125rem", sm: "0.875rem", md: "0.9375rem", lg: "1.0625rem", xl: "1.25rem" },
  headings: {
    fontFamily: '"Hanken Grotesk", Inter, system-ui, sans-serif',
    fontWeight: "600",
    sizes: {
      h1: { fontSize: "1.625rem", lineHeight: "1.25" },
      h2: { fontSize: "1.125rem" },
      h3: { fontSize: "1.0625rem" },
      h4: { fontSize: "1rem" },
    },
  },
  defaultRadius: "md",
  cursorType: "pointer",
  components: {
    Card: { defaultProps: { withBorder: true, radius: "md", shadow: "none", padding: "lg" } },
    Paper: { defaultProps: { radius: "md" } },
    Button: { defaultProps: { radius: "md" } },
    // El nombre del campo, más discreto que el título de su bloque (I62).
    InputWrapper: { styles: { label: { fontWeight: 500, color: "#46505e" } } },
    TextInput: { defaultProps: { radius: "md" } },
    Textarea: { defaultProps: { radius: "md" } },
    Badge: { defaultProps: { radius: "sm", variant: "light" }, styles: { root: { textTransform: "none", fontWeight: 600, letterSpacing: 0 } } },
    Chip: { defaultProps: { radius: "sm" } },
    // Nombres para lectores de pantalla (I49).
    Modal: { defaultProps: { closeButtonProps: { "aria-label": "Cerrar" } } },
    Alert: { defaultProps: { closeButtonLabel: "Cerrar el aviso" } },
    Notification: { defaultProps: { closeButtonProps: { "aria-label": "Cerrar el aviso" } } },
    PasswordInput: { defaultProps: { visibilityToggleButtonProps: { "aria-label": "Mostrar u ocultar la contraseña" } } },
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
