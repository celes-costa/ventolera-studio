// Navegación con el hash de la URL (#/galeria/abc). Así Amplify no necesita
// reglas de reescritura y recargar la página no da error.
import { useEffect, useState } from "react";

function leer() {
  const partes = window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  return { pagina: partes[0] || "inicio", id: partes[1] || null };
}

export function useRuta() {
  const [ruta, setRuta] = useState(leer);
  useEffect(() => {
    const cambiar = () => {
      setRuta(leer());
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", cambiar);
    return () => window.removeEventListener("hashchange", cambiar);
  }, []);
  return ruta;
}

export function ir(destino) {
  window.location.hash = destino.replace(/^#/, "");
}
