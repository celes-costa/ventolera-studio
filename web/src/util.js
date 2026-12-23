// Formatos y textos que se repiten en toda la app.

const MADRID = "Europe/Madrid";

export function fechaLocal(iso, { soloDia = false } = {}) {
  if (!iso) return "";
  const fecha = new Date(iso.split("#")[0]);
  return new Intl.DateTimeFormat("es-ES", {
    timeZone: MADRID,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    ...(soloDia ? {} : { hour: "2-digit", minute: "2-digit" }),
  }).format(fecha);
}

export function hoyLargo() {
  return new Intl.DateTimeFormat("es-ES", { timeZone: MADRID, day: "2-digit", month: "2-digit", year: "numeric" }).format(new Date());
}

// Igual que costes.formato_usd: 0.04 -> "0,04 USD", 0.0021 -> "0,0021 USD".
export function formatoUsd(cantidad) {
  let texto = Number(cantidad || 0).toFixed(4).replace(/0+$/, "");
  if (texto.endsWith(".")) texto += "00";
  else if (texto.split(".")[1].length < 2) texto += "0";
  return `${texto.replace(".", ",")} USD`;
}

export function formatoSegundos(s) {
  return `${Number(s || 0).toFixed(1).replace(".", ",")} s`;
}

export function nombrePila(nombre) {
  return (nombre || "").split(" (")[0];
}

export function nombreCliente(pieza) {
  return pieza.cliente || "Sin cliente";
}

export function iniciales(nombre) {
  return (nombre || "")
    .replace("(", " ")
    .split(/\s+/)
    .filter((p) => /^\p{L}/u.test(p))
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("") || "?";
}

export function tituloCorto(texto, maximo = 70) {
  const limpio = (texto || "Sin título").replace(/\s+/g, " ").trim();
  return limpio.length > maximo ? `${limpio.slice(0, maximo - 1).trimEnd()}…` : limpio;
}

// Sin tildes, eñes ni mayúsculas: "Diseñador" es "disenador", el nombre de usuario.
// En las búsquedas se comparan palabras sueltas: "horchateria" encuentra
// "Horchatería" y "zapatillas brisa", las zapatillas de Brisa (I49).
export function normal(texto) {
  return (texto || "").normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

// Valores distintos de una lista, en orden alfabético. "brisa calzado" y "Brisa
// Calzado" son el mismo cliente: se enseña la forma con mayúsculas (I58).
export function distintos(valores) {
  const vistos = new Map();
  valores.forEach((v) => {
    const visto = vistos.get(normal(v));
    if (visto === undefined || visto === visto.toLowerCase()) vistos.set(normal(v), v);
  });
  return [...vistos.values()].sort((a, b) => a.localeCompare(b, "es"));
}

export function esUnoDe(valor, elegidos) {
  return elegidos.some((e) => normal(e) === normal(valor));
}

export function coincide(busqueda, ...campos) {
  const donde = normal(campos.filter(Boolean).join(" "));
  return normal(busqueda).split(/\s+/).filter(Boolean).every((palabra) => donde.includes(palabra));
}

// "1 palabra quitada y 3 añadidas".
export function fraseCambios({ quitadas, anadidas }) {
  return `${quitadas} ${quitadas === 1 ? "palabra quitada" : "palabras quitadas"} y ${anadidas} ${anadidas === 1 ? "añadida" : "añadidas"}`;
}

// En el orden en que se enseñan en toda la app.
export const ESTADOS = {
  borrador: "Borrador",
  rechazado: "Cambios pedidos",
  en_revision: "En revisión",
  aprobado: "Aprobado",
};

export const ROLES = {
  administrador: "Administrador",
  disenador: "Diseñador",
  redactor: "Redactor",
  aprobador: "Aprobador",
};

// Primero lo devuelto con cambios, luego lo que espera decisión (lo más antiguo
// antes) y al final los borradores, con el último en el que se trabajó arriba (I49).
export function ordenPendientes(piezas) {
  const prioridad = { rechazado: 0, en_revision: 1, borrador: 2 };
  const llegada = (p) => p.enviado || p.actualizado || p.fecha;
  const tocado = (p) => p.actualizado || p.fecha;
  return [...piezas].sort(
    (a, b) =>
      (prioridad[a.estado] ?? 3) - (prioridad[b.estado] ?? 3) ||
      (a.estado === "borrador" ? tocado(b).localeCompare(tocado(a)) : llegada(a).localeCompare(llegada(b))),
  );
}

// El mismo orden, dicho en pantalla: solo nombra los estados que hay en la lista (I55).
export function fraseOrden(piezas) {
  const hay = (estado) => piezas.some((p) => p.estado === estado);
  if (piezas.length < 2) return "";
  const grupos = [
    hay("rechazado") && "los cambios pedidos",
    hay("en_revision") && "lo que lleva más tiempo en revisión",
    hay("borrador") && "los borradores, con el último que has tocado arriba",
  ].filter(Boolean);
  if (grupos.length === 1) return hay("borrador") ? "Arriba, el último que has tocado." : "Arriba, lo que lleva más tiempo esperando.";
  return `Primero, ${grupos[0]}; después, ${grupos.slice(1).join(", y al final, ")}.`;
}

// Órdenes que se pueden elegir en las listas (I63). El recomendado es el de cada
// lista: ordenPendientes o, en la Galería, de la más reciente a la más antigua.
export const ORDENES = [
  { value: "recomendado", label: "Orden recomendado" },
  { value: "envio_nuevo", label: "Enviado: más reciente primero" },
  { value: "envio_viejo", label: "Enviado: más antiguo primero" },
  { value: "titulo_az", label: "Título: A-Z" },
  { value: "titulo_za", label: "Título: Z-A" },
];

// Lo que nunca se ha enviado a revisión va al final en los dos órdenes por fecha.
export function ordenar(piezas, orden, recomendado = (lista) => lista) {
  if (orden === "recomendado") return recomendado(piezas);
  const titulo = (a, b) => (a.titulo || "").localeCompare(b.titulo || "", "es", { numeric: true });
  const envio = (a, b) => (a.enviado || "").localeCompare(b.enviado || "");
  const comparar = {
    envio_nuevo: (a, b) => !a.enviado - !b.enviado || envio(b, a) || titulo(a, b),
    envio_viejo: (a, b) => !a.enviado - !b.enviado || envio(a, b) || titulo(a, b),
    titulo_az: titulo,
    titulo_za: (a, b) => titulo(b, a),
  }[orden];
  return [...piezas].sort(comparar);
}

export function rutaDePieza(pieza) {
  return pieza.tipo === "texto" ? `#/textos/${pieza.activo_id}` : `#/galeria/${pieza.activo_id}`;
}

export function descargarTexto(nombre, contenido) {
  const url = URL.createObjectURL(new Blob([contenido], { type: "text/plain;charset=utf-8" }));
  const enlace = document.createElement("a");
  enlace.href = url;
  enlace.download = nombre;
  enlace.click();
  URL.revokeObjectURL(url);
}
