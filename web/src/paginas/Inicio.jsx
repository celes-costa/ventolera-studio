import { useState } from "react";
import { Accordion, Alert, Anchor, Button, Card, Group, Image, List, Progress, SimpleGrid, Stack, Table, Text, Title, Tooltip } from "@mantine/core";
import { BadgeCheck, ChevronDown, ImagePlus, ReceiptText } from "lucide-react";
import { Cargando, useApp, useDatos, useRenovarImagenes } from "../contexto.jsx";
import { CabeceraPagina, FilaPieza } from "../componentes/Pieza.jsx";
import { COLOR_ESTADO } from "../tema.js";
import { descargarTexto, ESTADOS, fechaLocal, formatoUsd, hoyLargo, nombrePila, ordenPendientes, ROLES, tituloCorto } from "../util.js";

const ORDEN_ESTADOS = ["borrador", "rechazado", "en_revision", "aprobado"];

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
  return (
    <CabeceraPagina titulo={`Hola, ${nombrePila(usuario.nombre)}`} subtitulo={`${ROLES[usuario.rol]} · ${hoyLargo()}`}>
      <Group gap="xs">
        {puede("generar_imagen") && <Button component="a" href="#/generar" leftSection={<ImagePlus size={16} />}>Generar imagen</Button>}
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
            <Progress.Section value={(100 * cuenta[e]) / Math.max(total, 1)} color={e === "borrador" ? "gray.4" : `${COLOR_ESTADO[e]}.6`} />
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

function Actividad({ eventos }) {
  const filas = eventos.map((e) => ({
    Hora: fechaLocal(e.fecha_id).slice(-5),
    Usuario: e.usuario,
    Evento: e.tipo,
    Pieza: (e.activo_id || "").slice(0, 8),
    Detalle: ["accion", "desde", "hacia", "version", "operacion", "coste_usd"].filter((k) => k in e).map((k) => `${k}=${e[k]}`).join(" · "),
  }));
  function csv() {
    const cabecera = Object.keys(filas[0]);
    const lineas = [cabecera, ...filas.map((f) => cabecera.map((k) => `"${String(f[k]).replaceAll('"', '""')}"`))];
    descargarTexto(`actividad_${new Date().toISOString().slice(0, 10)}.csv`, lineas.map((l) => l.join(",")).join("\n"));
  }
  return (
    <Accordion variant="contained" radius="md">
      <Accordion.Item value="actividad">
        <Accordion.Control icon={<ReceiptText size={18} />}>Registro de actividad de hoy ({filas.length} eventos)</Accordion.Control>
        <Accordion.Panel>
          <Table.ScrollContainer minWidth={600} mah={360}>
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
  const [verTodo, setVerTodo] = useState(false);

  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const pendientes = ordenPendientes(datos.piezas.filter((p) => p.me_toca));
  const visibles = verTodo ? pendientes : pendientes.slice(0, 5);
  const imagenes = datos.piezas.filter((p) => p.tipo === "imagen");

  return (
    <Stack gap="lg">
      <Cabecera />

      <div>
        <Title order={2} mb="xs">Esperan algo de ti <Text span c="dimmed" fw={400} inherit>({pendientes.length})</Text></Title>
        {pendientes.length ? (
          <div className="lista">{visibles.map((p) => <FilaPieza key={p.activo_id} pieza={p} mostrarTipo />)}</div>
        ) : (
          <Text size="sm" c="dimmed">No tienes nada pendiente.</Text>
        )}
        {visibles.length < pendientes.length && (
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
                <Image src={p.url} alt={p.descripcion} radius="md" className="miniatura" onError={renovar} />
                <Text size="xs" c="dimmed" mt={4} truncate>{tituloCorto(p.descripcion, 30)}</Text>
              </a>
            ))}
          </SimpleGrid>
        </div>
      )}

      {datos.actividad?.length > 0 && <Actividad eventos={datos.actividad} />}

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
