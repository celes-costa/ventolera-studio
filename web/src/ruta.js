// Navegación con el hash de la URL (#/galeria/abc). Así Amplify no necesita
// reglas de reescritura y recargar la página no da error.
import { useCallback, useEffect, useState } from "react";

function leer() {
  const partes = window.location.hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  return { pagina: partes[0] || "inicio", id: partes[1] || null };
}

// El marco de la app registra aquí cómo preguntar "¿salir sin guardar?".
let preguntar = null;
export function alIntentarSalir(funcion) {
  preguntar = funcion;
}

// Última página que no era una pieza abierta: al cerrar la pieza se vuelve ahí y
// no siempre a la Galería o a Textos (I49).
const ES_PIEZA = /^#\/(galeria|textos)\/./;
let origen = null;
export function volverA(defecto) {
  return origen ?? defecto;
}

export function useRuta() {
  const [ruta, setRuta] = useState(leer);
  useEffect(() => {
    let actual = window.location.hash;
    const cambiar = () => {
      const destino = window.location.hash;
      // Con cambios sin guardar, se vuelve a la página de antes sin recargar
      // nada (también con el botón Atrás) y se pregunta.
      if (hayCambiosSinGuardar() && preguntar && destino !== actual) {
        window.history.pushState(null, "", window.location.pathname + window.location.search + actual);
        preguntar(destino);
        return;
      }
      if (!ES_PIEZA.test(actual)) origen = actual || "#/";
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

// Cambios sin guardar (I33): cada campo que se puede perder se apunta aquí con su
// clave (el editor, el encargo, un comentario...) y el marco de la app pide
// confirmación antes de cambiar de página, recargar o cerrar sesión (I49).
const sinGuardar = new Set();
export function hayCambiosSinGuardar() {
  return sinGuardar.size > 0;
}
export function olvidarCambiosSinGuardar() {
  sinGuardar.clear();
}
export function useSinGuardar(clave, hayCambios) {
  useEffect(() => {
    if (!hayCambios) return undefined;
    sinGuardar.add(clave);
    return () => sinGuardar.delete(clave);
  }, [clave, hayCambios]);
}

// Filtros y búsquedas que siguen puestos al abrir una pieza y volver (I49).
// Viven en memoria: se borran al cerrar sesión o recargar.
const recordado = new Map();
export function olvidarRecordado() {
  recordado.clear();
  origen = null;
}
export function useRecordado(clave, inicial) {
  const [valor, setValor] = useState(() => (recordado.has(clave) ? recordado.get(clave) : inicial));
  const poner = useCallback((nuevo) => {
    recordado.set(clave, nuevo);
    setValor(nuevo);
  }, [clave]);
  return [valor, poner];
}
