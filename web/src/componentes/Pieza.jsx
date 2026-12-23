// Piezas de interfaz que se repiten: cabecera de página, etiqueta de estado,
// pasos del flujo y la fila de una pieza en las listas.
import { Button, Chip, Group, Modal, MultiSelect, NativeSelect, Pill, Popover, Stack, Text, Title } from "@mantine/core";
import { Check, ChevronRight, FileText, Filter, Image as IconoImagen, MessageSquare, ZoomIn } from "lucide-react";
import { ESTADOS, fechaLocal, nombrePila, ORDENES, rutaDePieza, tituloCorto } from "../util.js";

export function CabeceraPagina({ titulo, subtitulo, children }) {
  return (
    <Group justify="space-between" align="flex-end" mb="lg" wrap="wrap" gap="md">
      <div>
        <Title order={1}>{titulo}</Title>
        {subtitulo && <Text c="dimmed" size="sm" mt={2}>{subtitulo}</Text>}
      </div>
      {children}
    </Group>
  );
}

// Estado con un punto de color y el nombre, igual en toda la app.
export function EstadoBadge({ estado, size = "md" }) {
  return (
    <span className={`estado estado-${estado}${size === "sm" ? " estado-sm" : ""}`}>
      <i className={`punto punto-${estado}`} />
      {ESTADOS[estado]}
    </span>
  );
}

// Filtro por estado de Textos y Galería: mismo punto de color que en el resto de
// la app y el número aparte, en gris (I55). El número cuenta "filtradas", las que
// cumplen la búsqueda y los demás filtros, para que cuadre con la lista (I59).
export function FiltroEstados({ piezas, filtradas, valor, alCambiar }) {
  const cuenta = (estado) => filtradas.filter((p) => p.estado === estado).length;
  const hay = (estado) => piezas.some((p) => p.estado === estado);
  return (
    <Chip.Group multiple value={valor} onChange={alCambiar}>
      <Group gap={6}>
        {Object.entries(ESTADOS).filter(([e]) => hay(e) || valor.includes(e)).map(([e, nombre]) => (
          <Chip key={e} value={e} size="sm" className="filtro-estado">
            <i className={`punto punto-${e}`} />
            {nombre}
            <span className="filtro-cuenta">{cuenta(e)}</span>
          </Chip>
        ))}
      </Group>
    </Chip.Group>
  );
}

// Elegir el orden de una lista (I63).
export function SelectorOrden({ valor, alCambiar, ...resto }) {
  return <NativeSelect aria-label="Ordenar la lista" data={ORDENES} value={valor} onChange={(e) => alCambiar(e.currentTarget.value)} w={250} maw="100%" {...resto} />;
}

// La fecha que se enseña es la misma por la que se ordena (I63).
export function fechaDeLista(pieza, orden, porDefecto, prefijo = "") {
  if (!orden?.startsWith("envio")) return fechaLocal(porDefecto, { soloDia: true });
  return pieza.enviado ? `${prefijo}${fechaLocal(pieza.enviado, { soloDia: true })}` : "sin enviar";
}

// Botón "Filtros" de Textos y Galería (I58). Cada campo: { titulo, opciones, valor, alCambiar }.
export function BotonFiltros({ campos }) {
  const puestos = campos.reduce((n, c) => n + c.valor.length, 0);
  return (
    <Popover width={280} position="bottom-end" shadow="md">
      <Popover.Target>
        <Button variant="default" leftSection={<Filter size={16} />}>Filtros{puestos ? ` (${puestos})` : ""}</Button>
      </Popover.Target>
      <Popover.Dropdown>
        <Stack gap="sm">
          {campos.map((c) => (
            <MultiSelect key={c.titulo} label={c.titulo} placeholder={c.valor.length ? "" : "Todos"} data={c.opciones} value={c.valor} onChange={c.alCambiar} clearable clearButtonProps={{ "aria-label": `Quitar ${c.titulo.toLowerCase()}` }} comboboxProps={{ withinPortal: false }} />
          ))}
        </Stack>
      </Popover.Dropdown>
    </Popover>
  );
}

// Los filtros puestos, a la vista y con su aspa: al volver a la lista siguen ahí y
// "Filtros (1)" no decía cuál era (I59). Mismos campos que BotonFiltros.
export function FiltrosPuestos({ campos }) {
  const puestos = campos.flatMap((c) => c.valor.map((v) => ({
    clave: `${c.titulo}:${v}`,
    texto: `${c.titulo}: ${c.opciones.find((o) => o.value === v)?.label ?? v}`,
    quitar: () => c.alCambiar(c.valor.filter((x) => x !== v)),
  })));
  if (!puestos.length) return null;
  return (
    <Group gap={6} mb="md">
      {puestos.map((p) => (
        <Pill key={p.clave} size="md" withRemoveButton onRemove={p.quitar} className="filtro-puesto" removeButtonProps={{ "aria-label": `Quitar ${p.texto}`, "aria-hidden": false, tabIndex: 0 }}>{p.texto}</Pill>
      ))}
      {puestos.length > 1 && <Button size="compact-xs" variant="subtle" onClick={() => campos.forEach((c) => c.alCambiar([]))}>Quitar todos</Button>}
    </Group>
  );
}

export const QUE_MIRAR = "letras o logotipos inventados, manos y caras raras, y gente u objetos que el encargo no pide";

// Imagen a tamaño real (I59): en la ficha se ve reducida y hay fallos que no se notan.
// Va dentro del marco de la imagen, que debe tener position: relative.
export function AmpliarImagen({ pieza, abierta, alCambiar, alFallar, revisar = false }) {
  return (
    <>
      <Button size="compact-sm" variant="default" className="boton-ampliar" leftSection={<ZoomIn size={14} />} onClick={() => alCambiar(true)}>Ampliar</Button>
      <Modal opened={abierta} onClose={() => alCambiar(false)} fullScreen title="Imagen a tamaño real" padding="md" zIndex={250} classNames={{ content: "ampliada-ventana", body: "ampliada-cuerpo" }}>
        {revisar && <Text size="sm" ta="center" mb="sm"><b>Antes de aprobar, mira si hay</b> {QUE_MIRAR}.</Text>}
        <div className="imagen-ampliada"><img src={pieza.url} alt={pieza.descripcion} onError={alFallar} /></div>
      </Modal>
    </>
  );
}

export function Contador({ pieza }) {
  const abiertos = Number(pieza.comentarios_abiertos || 0);
  if (abiertos <= 0) return null;
  return (
    <span className="contador" title={`${abiertos} comentarios sin resolver`}>
      <MessageSquare size={12} /> {abiertos}
    </span>
  );
}

export function ClienteTexto({ cliente }) {
  return cliente ? <span>{cliente}</span> : <span className="sin-cliente">Sin cliente</span>;
}

const PASOS = ["Borrador", "En revisión", "Aprobado"];
const PASO_ACTUAL = { borrador: 0, en_revision: 1, rechazado: 1, aprobado: 2 };

// Los tres pasos con el actual resaltado, como el seguimiento de un pedido.
// "Cambios pedidos" ocupa el segundo paso en rojo: la pieza vuelve al autor.
export function Pasos({ estado }) {
  const actual = PASO_ACTUAL[estado];
  return (
    <div className="pasos">
      {PASOS.map((nombre, i) => {
        let clase = "falta";
        let marca = i + 1;
        if (estado === "rechazado" && i === 1) {
          clase = "pedido";
          marca = "!";
          nombre = "Cambios pedidos";
        } else if (i < actual || estado === "aprobado") {
          clase = "hecho";
          marca = <Check size={11} strokeWidth={3} />;
        } else if (i === actual) {
          clase = "ahora";
        }
        const hecha = i < actual || estado === "aprobado";
        return (
          <span key={nombre} className="pasos-grupo">
            <span className={`paso ${clase}`}><i>{marca}</i>{nombre}</span>
            {i < PASOS.length - 1 && <span className={`pasos-linea${hecha ? " ok" : ""}`} />}
          </span>
        );
      })}
    </div>
  );
}

// Una fila: qué pieza es, para qué cliente, su estado y a quién le toca. Toda
// la fila abre la pieza. La comparten Inicio y Textos (I29). Con conTexto se ve
// también cómo empieza el texto y de quién es, para distinguir títulos parecidos (I58).
export function FilaPieza({ pieza, mostrarTipo = false, conTexto = false, orden }) {
  const IconoTipo = pieza.tipo === "texto" ? FileText : IconoImagen;
  return (
    <a className={`fila${pieza.me_toca ? " fila-mia" : ""}`} href={rutaDePieza(pieza)}>
      {mostrarTipo && (
        // Miniatura para las imágenes y un recuadro con icono para los textos (I38).
        <div className="fila-icono fila-tipo">
          {pieza.tipo === "imagen" && pieza.url ? <img src={pieza.miniatura || pieza.url} alt="" loading="lazy" /> : <IconoTipo size={18} className="icono-suave" />}
        </div>
      )}
      <div className="fila-texto">
        <Text fw={600} size="sm" truncate>{tituloCorto(pieza.titulo)}</Text>
        {conTexto && pieza.texto_actual && <Text size="sm" c="dimmed" truncate>{tituloCorto(pieza.texto_actual, 200)}</Text>}
        <Text size="xs" c="dimmed" className="detalle">
          {mostrarTipo && <span className="fila-tipo-nombre">{pieza.tipo === "texto" ? "Texto" : "Imagen"} ·</span>}
          <ClienteTexto cliente={pieza.cliente} />
          {conTexto && pieza.autor_nombre && <span>· {nombrePila(pieza.autor_nombre)}</span>}
          {pieza.version_actual ? <span>· versión {pieza.version_actual}</span> : null}
          <span className="fila-fecha">· {fechaDeLista(pieza, orden, pieza.actualizado || pieza.fecha, "envío: ")}</span>
          <Contador pieza={pieza} />
        </Text>
      </div>
      <div className="fila-estado">
        <EstadoBadge estado={pieza.estado} size="sm" />
        <Text size="xs" fw={pieza.me_toca ? 600 : 400} c={pieza.me_toca ? "cielo.9" : "dimmed"} truncate>
          {pieza.me_toca ? "Te toca a ti" : pieza.a_quien_le_toca}
        </Text>
      </div>
      <ChevronRight size={16} className="icono-suave fila-flecha" />
    </a>
  );
}

export function Trozos({ trozos }) {
  return (
    <div className="diff">
      {trozos.map(([tipo, texto], i) =>
        tipo === "quitado" ? <del key={i}>{texto}</del> : tipo === "anadido" ? <ins key={i}>{texto}</ins> : <span key={i}>{texto}</span>,
      )}
    </div>
  );
}
