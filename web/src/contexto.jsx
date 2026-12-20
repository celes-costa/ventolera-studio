// Datos compartidos por todas las páginas: usuario, configuración de la API,
// avisos breves y la carga de datos.
import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { Alert, Center, Loader } from "@mantine/core";
import { notifications } from "@mantine/notifications";
import { llamar } from "./api.js";

const Contexto = createContext(null);

export function ProveedorApp({ usuario, children }) {
  const [config, setConfig] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    llamar("api/config").then(setConfig).catch((e) => setError(e.message));
  }, []);

  const puede = useCallback((accion) => Boolean(config?.permisos.includes(accion)), [config]);

  // Cuántas piezas esperan algo de este usuario, para el número del menú.
  // Se recalcula al cambiar de página, tras cada acción y cada minuto.
  const [pendientes, setPendientes] = useState(0);
  const refrescarPendientes = useCallback(() => {
    llamar("api/piezas")
      .then((d) => setPendientes(d.piezas.filter((p) => p.me_toca).length))
      .catch(() => {});
  }, []);
  useEffect(() => {
    refrescarPendientes();
    const reloj = setInterval(refrescarPendientes, 60000);
    window.addEventListener("hashchange", refrescarPendientes);
    return () => {
      clearInterval(reloj);
      window.removeEventListener("hashchange", refrescarPendientes);
    };
  }, [refrescarPendientes]);

  if (error) return <Alert color="red" m="xl">{error}</Alert>;
  if (!config) return <Cargando />;
  return (
    <Contexto.Provider value={{ usuario, config, puede, pendientes, refrescarPendientes }}>{children}</Contexto.Provider>
  );
}

export function useApp() {
  return useContext(Contexto);
}

export function avisar(texto, tipo = "ok") {
  notifications.show({
    message: texto,
    color: tipo === "error" ? "red" : "green",
    autoClose: 4000,
  });
}

export function Cargando({ texto = "Cargando..." }) {
  return (
    <Center py="xl" c="dimmed" style={{ gap: 10 }}>
      <Loader size="sm" /> {texto}
    </Center>
  );
}

// Carga datos de la API y permite recargarlos tras una acción.
export function useDatos(ruta) {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState("");
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!ruta) return undefined;
    let vivo = true;
    setError("");
    llamar(ruta)
      .then((d) => vivo && setDatos(d))
      .catch((e) => vivo && setError(e.message));
    return () => {
      vivo = false;
    };
  }, [ruta, version]);

  return { datos, error, recargar: useCallback(() => setVersion((v) => v + 1), []), setDatos };
}

// Los enlaces de las imágenes caducan a los 15 minutos (R3). Si una imagen no
// carga, se piden enlaces nuevos a la API, como mucho una vez cada 30 s.
export function useRenovarImagenes(recargar) {
  const ultima = useRef(0);
  return useCallback(() => {
    if (Date.now() - ultima.current < 30000) return;
    ultima.current = Date.now();
    recargar();
  }, [recargar]);
}
