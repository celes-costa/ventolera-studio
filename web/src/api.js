// Llamadas a la API de Ventolera Studio (api/main.py en AWS Lambda).
//
// El token de sesión se guarda en sessionStorage: al cerrar la pestaña se
// cierra la sesión, como pasaba con Streamlit. Se manda en cada petición en la
// cabecera Authorization. Los permisos los vuelve a comprobar la API: aquí
// solo se esconden botones.

const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/?$/, "/");
const CLAVE = "ventolera_sesion";

export class ErrorApi extends Error {
  constructor(estado, mensaje) {
    super(mensaje);
    this.estado = estado;
  }
}

export function sesionGuardada() {
  const guardada = sessionStorage.getItem(CLAVE);
  return guardada ? JSON.parse(guardada) : null;
}

function guardarSesion(sesion) {
  if (sesion) sessionStorage.setItem(CLAVE, JSON.stringify(sesion));
  else sessionStorage.removeItem(CLAVE);
}

// Se avisa a la app cuando la API dice que la sesión ha caducado (401).
let alCaducar = () => {};
export function cuandoCaduque(funcion) {
  alCaducar = funcion;
}

export async function llamar(ruta, { metodo = "GET", cuerpo } = {}) {
  const sesion = sesionGuardada();
  const cabeceras = {};
  if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";
  if (sesion) cabeceras.Authorization = `Bearer ${sesion.token}`;

  let respuesta;
  try {
    respuesta = await fetch(BASE + ruta.replace(/^\//, ""), {
      method: metodo,
      headers: cabeceras,
      body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
    });
  } catch {
    throw new ErrorApi(0, "No se ha podido conectar con el servidor. Revisa la conexión y prueba otra vez.");
  }
  const datos = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) {
    if (respuesta.status === 401 && sesion) {
      guardarSesion(null);
      alCaducar();
    }
    const detalle = typeof datos.detail === "string" ? datos.detail : "Algo ha fallado. Prueba otra vez.";
    throw new ErrorApi(respuesta.status, detalle);
  }
  return datos;
}

export async function entrar(usuario, contrasena) {
  const datos = await llamar("api/login", { metodo: "POST", cuerpo: { usuario, contrasena } });
  guardarSesion(datos);
  return datos;
}

export async function salir() {
  try {
    await llamar("api/logout", { metodo: "POST", cuerpo: {} });
  } finally {
    guardarSesion(null);
  }
}
