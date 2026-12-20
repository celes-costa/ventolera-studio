// Navegación con el hash de la URL (#/galeria/abc). Así Amplify no necesita
// reglas de reescritura y recargar la página no da error.
import { useEffect, useState } from "react";

function leer() {
  const partes = window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  return { pagina: partes[0] || "inicio", id: partes[1] || null };
}

// El marco de la app registra aquí cómo preguntar "¿salir sin guardar?".
let preguntar = null;
export function alIntentarSalir(funcion) {
  preguntar = funcion;
}

export function useRuta() {
  const [ruta, setRuta] = useState(leer);
  useEffect(() => {
    let actual = window.location.hash;
    const cambiar = () => {
      const destino = window.location.hash;
      // Con cambios sin guardar, se vuelve a la página de antes sin recargar
      // nada (también con el botón Atrás) y se pregunta.
      if (cambiosSinGuardar && preguntar && destino !== actual) {
        window.history.pushState(null, "", window.location.pathname + window.location.search + actual);
        preguntar(destino);
        return;
      }
      actual = destino;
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

// Cambios sin guardar (I33): el editor avisa aquí y el marco de la app pide
// confirmación antes de cambiar de página, recargar o cerrar sesión.
let cambiosSinGuardar = false;
export function marcarCambiosSinGuardar(valor) {
  cambiosSinGuardar = Boolean(valor);
}
export function hayCambiosSinGuardar() {
  return cambiosSinGuardar;
}
