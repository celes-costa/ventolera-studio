import { useState } from "react";
import { Accordion, Alert, Anchor, Button, Card, Group, Image, List, Progress, SimpleGrid, Stack, Table, Text, TextInput, Title, Tooltip } from "@mantine/core";
import { BadgeCheck, ChevronDown, FilePlus2, ImagePlus, ReceiptText, Search } from "lucide-react";
import { Cargando, useApp, useDatos, useListaAlDia, useRenovarImagenes } from "../contexto.jsx";
import { CabeceraPagina, FilaPieza, SelectorOrden } from "../componentes/Pieza.jsx";
import { useRecordado } from "../ruta.js";
import { COLOR_ESTADO } from "../tema.js";
import { coincide, descargarTexto, ESTADOS, fechaLocal, formatoUsd, fraseOrden, hoyLargo, nombrePila, ordenar, ordenPendientes, ROLES, tituloCorto } from "../util.js";

const PENDIENTES_A_LA_VISTA = 5;
const ORDEN_ESTADOS = Object.keys(ESTADOS);

const NOMBRES_PERMISOS = {
  generar_imagen: "Generar imágenes",
  ver_textos: "Leer los textos y su historial",
  ver_galeria: "Ver la galería",
  descargar: "Descargar piezas aprobadas para publicarlas",
  editar_texto: "Editar textos con Claude",
  comentar: "Comentar piezas",
  enviar_a_revision: "Enviar piezas a revisión",
  aprobar: "Aprobar piezas o pedir cambios",
  ver_costes: "Ver el gasto y la actividad del día",
  gestionar_usuarios: "Gestionar usuarios (por script, no desde la app)",
};

// Cabecera sencilla: quién eres, la fecha y los atajos de tu rol.
function Cabecera() {
  const { usuario, puede } = useApp();
  // El relleno marca la tarea del rol. Quien puede hacer las dos (el admin) no tiene
  // una principal, así que sus dos botones van iguales (I55).
  const variante = puede("generar_imagen") && puede("editar_texto") ? "default" : "filled";
  return (
    <CabeceraPagina titulo={`Hola, ${nombrePila(usuario.nombre)}`} subtitulo={`${ROLES[usuario.rol]} · ${hoyLargo()}`}>
      <Group gap="xs">
        {puede("generar_imagen") && <Button component="a" href="#/generar" variant={variante} leftSection={<ImagePlus size={16} />}>Generar imagen</Button>}
        {puede("editar_texto") && (
          <Button component="a" href="#/textos/nuevo" variant={variante} leftSection={<FilePlus2 size={16} />}>Nuevo texto</Button>
        )}
      </Group>
    </CabeceraPagina>
  );
}

// Cifras de la cabecera según el rol. El admin ve las dos: genera imágenes y
// también controla el gasto (antes solo veía su cupo, I40).
function cifrasDelRol(datos, config, puede) {
  const cifras = [];
  if (puede("ver_costes")) cifras.push({ titulo: "Gasto en IA hoy", valor: formatoUsd(datos.gasto_hoy), ayuda: `Suma de las llamadas a Bedrock de hoy, con los precios del ${config.fecha_precios}.` });
  if (datos.cuota) cifras.push({ titulo: "Tus imágenes hoy", valor: `${datos.cuota.usadas} de ${datos.cuota.limite}`, ayuda: "Límite diario por usuario para proteger el presupuesto. Las imágenes simuladas no cuentan." });
  return cifras;
}

function ComoVa({ datos }) {
  const { config, puede } = useApp();
  const piezas = datos.piezas;
  const cuenta = Object.fromEntries(ORDEN_ESTADOS.map((e) => [e, piezas.filter((p) => p.estado === e).length]));
  const total = piezas.length;
  const cifras = cifrasDelRol(datos, config, puede);
  return (
    <Card padding="md">
      <Group justify="space-between" mb="sm">
        <Text fw={600} size="sm">Estado del trabajo <Text span c="dimmed" fw={400}>· {total} piezas</Text></Text>
        <Group gap="lg">
          {cifras.map((c) => (
            <Tooltip key={c.titulo} label={c.ayuda}>
              <Text size="sm" c="dimmed">{c.titulo}: <b className="oscuro">{c.valor}</b></Text>
            </Tooltip>
          ))}
        </Group>
      </Group>
      <Progress.Root size={8}>
        {ORDEN_ESTADOS.filter((e) => cuenta[e]).map((e) => (
          <Tooltip key={e} label={`${ESTADOS[e]}: ${cuenta[e]}`}>
            <Progress.Section aria-label={`${ESTADOS[e]}: ${cuenta[e]}`} value={(100 * cuenta[e]) / Math.max(total, 1)} color={e === "borrador" ? "gray.4" : `${COLOR_ESTADO[e]}.6`} />
          </Tooltip>
        ))}
      </Progress.Root>
      <Group gap="lg" mt="sm">
        {ORDEN_ESTADOS.map((e) => (
          <Group key={e} gap={6}>
            <span className={`punto punto-${e}`} />
            <Text size="xs" c="dimmed">{ESTADOS[e]} <b className="oscuro">{cuenta[e]}</b></Text>
          </Group>
        ))}
      </Group>
    </Card>
  );
}

// Registro legible para personas (I41). El CSV de auditoría sigue con los datos crudos.
const ACCION_ESTADO = { enviar: "envió a revisión", retirar: "retiró de revisión", aprobar: "aprobó", pedir_cambios: "pidió cambios", deshacer_aprobacion: "deshizo la aprobación" };
const OPERACION = { resumir: "resumir", expandir: "expandir", corregir: "corregir", variaciones: "variaciones" };

// Dónde paró la moderación una petición (bloque 4).
const BLOQUEO = {
  descripcion: "descripción bloqueada",
  referencia: "imagen de referencia bloqueada",
  imagen: "imagen generada descartada",
  texto: "texto bloqueado antes de Claude",
  propuesta: "propuesta de Claude descartada",
  revision: "texto bloqueado al enviarlo a revisión",
};

function fraseEvento(e) {
  const v = e.version ? ` la v${e.version}` : "";
  switch (e.tipo) {
    case "login_ok": return "entró en la app";
    case "login_fallido": return "intento de entrada fallido";
    case "logout": return "salió de la app";
    case "texto_creado": return "creó el texto";
    case "imagen_generada": return "generó la imagen";
    case "imagen_filtrada": return "imagen bloqueada por el filtro de Stability";
    case "contenido_bloqueado": return `${BLOQUEO[e.donde] || "contenido bloqueado"} (${e.motivo})`;
    case "limite_alcanzado": return "llegó al límite diario de imágenes";
    case "error_bedrock": return "error al llamar a Bedrock";
    case "edicion_propuesta": return `pidió a Claude: ${OPERACION[e.operacion] || e.operacion}`;
    case "edicion_descartada": return "descartó la propuesta de Claude";
    case "version_guardada": return `guardó${v}${e.origen && e.origen !== "manual" ? " (propuesta de Claude)" : ""}`;
    case "conflicto": return "conflicto al guardar: otra persona guardó antes";
    case "estado_cambiado": return `${ACCION_ESTADO[e.accion] || e.accion}${v && e.accion === "pedir_cambios" ? " en" : v && e.accion === "deshacer_aprobacion" ? " de" : ""}${v}`;
    case "comentario": return "comentó";
    case "comentario_resuelto": return "marcó un comentario como resuelto";
    case "ajustes_editados": return "cambió el tono o los nombres protegidos";
    case "briefing_editado": return "editó el encargo del cliente";
    case "descarga": return "descargó para publicar";
    case "pieza_borrada": return "borró la pieza";
    default: return e.tipo;
  }
}

function costeEvento(e) {
  return Number(e.coste_usd || 0) + Number(e.coste_moderacion_usd || 0);
}

function Actividad({ eventos, piezas, nombresUsuarios = {} }) {
  const titulos = Object.fromEntries(piezas.map((p) => [p.activo_id, p.titulo]));
  const nombres = { ...Object.fromEntries(piezas.map((p) => [p.autor, p.autor_nombre])), ...nombresUsuarios };
  const filas = eventos.map((e) => ({
    Hora: fechaLocal(e.fecha_id).slice(-5),
    Quién: nombres[e.usuario] || e.usuario,
    "Qué hizo": fraseEvento(e),
    Pieza: e.activo_id ? (titulos[e.activo_id] ? tituloCorto(titulos[e.activo_id]) : "(pieza borrada)") : "",
    // Incluye lo que cobra el guardrail por revisar (bloque 4).
    Coste: costeEvento(e) ? formatoUsd(costeEvento(e)) : "",
  }));
  // Datos crudos para la auditoría (R9, R13): lo mismo que guarda DynamoDB.
  const crudas = eventos.map((e) => ({
    hora: fechaLocal(e.fecha_id),
    usuario: e.usuario,
    evento: e.tipo,
    pieza: e.activo_id || "",
    detalle: ["accion", "desde", "hacia", "version", "operacion", "modelo", "coste_usd", "coste_moderacion_usd", "donde", "capa", "motivo"].filter((k) => k in e).map((k) => `${k}=${e[k]}`).join(" · "),
  }));
  function csv() {
    const cabecera = Object.keys(crudas[0]);
    const lineas = [cabecera, ...crudas.map((f) => cabecera.map((k) => `"${String(f[k]).replaceAll('"', '""')}"`))];
    descargarTexto(`actividad_${new Date().toISOString().slice(0, 10)}.csv`, lineas.map((l) => l.join(",")).join("\n"));
  }
  return (
    <Accordion variant="contained" radius="md">
      <Accordion.Item value="actividad">
        <Accordion.Control icon={<ReceiptText size={18} />}>Registro de actividad de hoy ({filas.length} eventos)</Accordion.Control>
        <Accordion.Panel>
          {/* maxHeight y no mah: mah recortaba la tabla sin dejar bajar (I61). */}
          <Table.ScrollContainer minWidth={600} maxHeight={360} scrollAreaProps={{ type: "auto" }}>
            <Table striped highlightOnHover stickyHeader fz="sm">
              <Table.Thead><Table.Tr>{Object.keys(filas[0]).map((k) => <Table.Th key={k}>{k}</Table.Th>)}</Table.Tr></Table.Thead>
              <Table.Tbody>
                {filas.map((f, i) => <Table.Tr key={i}>{Object.values(f).map((v, j) => <Table.Td key={j}>{v}</Table.Td>)}</Table.Tr>)}
              </Table.Tbody>
            </Table>
          </Table.ScrollContainer>
          <Button mt="sm" variant="default" size="xs" onClick={csv}>Descargar CSV</Button>
        </Accordion.Panel>
      </Accordion.Item>
    </Accordion>
  );
}

export default function Inicio() {
  const { usuario, config } = useApp();
  const { datos, error, recargar } = useDatos("api/inicio");
  const renovar = useRenovarImagenes(recargar);
  useListaAlDia(datos?.piezas, recargar);
  const [verTodo, setVerTodo] = useState(false);
  const [busqueda, setBusqueda] = useRecordado("inicio.busqueda", "");
  const [orden, setOrden] = useRecordado("inicio.orden", "recomendado");

  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const pendientes = ordenar(datos.piezas.filter((p) => p.me_toca), orden, ordenPendientes);
  // Con pocos pendientes el buscador sobra (I55).
  const conBuscador = pendientes.length > PENDIENTES_A_LA_VISTA;
  const buscando = conBuscador && Boolean(busqueda.trim());
  const encontrados = buscando ? pendientes.filter((p) => coincide(busqueda, p.titulo, p.descripcion, p.cliente)) : pendientes;
  const visibles = verTodo || buscando ? encontrados : pendientes.slice(0, PENDIENTES_A_LA_VISTA);
  const frase = orden === "recomendado" ? fraseOrden(pendientes) : "";
  const imagenes = datos.piezas.filter((p) => p.tipo === "imagen");

  return (
    <Stack gap="lg">
      <Cabecera />

      <div>
        <Group justify="space-between" align="flex-end" mb="xs" gap="sm">
          <div>
            <Title order={2}>Esperan algo de ti <Text span c="dimmed" fw={400} inherit>({buscando ? `${encontrados.length} de ${pendientes.length}` : pendientes.length})</Text></Title>
            {frase && <Text size="sm" c="dimmed" mt={2}>{frase}</Text>}
          </div>
          {pendientes.length > 1 && (
            <Group gap="sm">
              {conBuscador && <TextInput leftSection={<Search size={16} />} placeholder="Buscar por título o cliente" aria-label="Buscar en tus pendientes" value={busqueda} onChange={(e) => setBusqueda(e.currentTarget.value)} w={260} maw="100%" />}
              <SelectorOrden valor={orden} alCambiar={setOrden} />
            </Group>
          )}
        </Group>
        {buscando && !encontrados.length ? (
          <Text size="sm" c="dimmed">Ningún pendiente coincide con la búsqueda.</Text>
        ) : pendientes.length ? (
          <div className="lista">{visibles.map((p) => <FilaPieza key={p.activo_id} pieza={p} mostrarTipo orden={orden} />)}</div>
        ) : (
          <Text size="sm" c="dimmed">No tienes nada pendiente.</Text>
        )}
        {!buscando && visibles.length < pendientes.length && (
          <Button variant="subtle" mt="xs" size="compact-sm" leftSection={<ChevronDown size={16} />} onClick={() => setVerTodo(true)}>
            Ver {pendientes.length - visibles.length} más
          </Button>
        )}
      </div>

      <ComoVa datos={datos} />

      {imagenes.length > 0 && (
        <div>
          <Group justify="space-between" mb="sm">
            <Title order={2}>Últimas imágenes</Title>
            <Anchor href="#/galeria" size="sm">Ir a la galería</Anchor>
          </Group>
          <SimpleGrid cols={{ base: 2, sm: 3, md: 5 }} spacing="md">
            {imagenes.slice(0, 5).map((p) => (
              <a key={p.activo_id} href={`#/galeria/${p.activo_id}`} className="miniatura-enlace">
                <Image src={p.miniatura || p.url} alt={p.descripcion} radius="md" className="miniatura" onError={renovar} />
                <Text size="xs" c="dimmed" mt={4} truncate>{tituloCorto(p.descripcion, 30)}</Text>
              </a>
            ))}
          </SimpleGrid>
        </div>
      )}

      {datos.actividad?.length > 0 && <Actividad eventos={datos.actividad} piezas={datos.piezas} nombresUsuarios={datos.nombres} />}

      <Accordion variant="contained" radius="md">
        <Accordion.Item value="permisos">
          <Accordion.Control icon={<BadgeCheck size={18} />}>Qué puedes hacer como {ROLES[usuario.rol]}</Accordion.Control>
          <Accordion.Panel>
            <List size="sm" spacing={4}>
              {config.permisos.map((p) => <List.Item key={p}>{NOMBRES_PERMISOS[p] || p}</List.Item>)}
            </List>
            <Text size="xs" c="dimmed" mt="sm">Las imágenes y textos se generan con IA y necesitan revisión humana antes de publicarse.</Text>
          </Accordion.Panel>
        </Accordion.Item>
      </Accordion>
    </Stack>
  );
}
