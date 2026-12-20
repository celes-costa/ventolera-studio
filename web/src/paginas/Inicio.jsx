import { useState } from "react";
import { Accordion, Alert, Anchor, Button, Card, Grid, Group, Image, List, Progress, SimpleGrid, Stack, Table, Text, Title, Tooltip } from "@mantine/core";
import { ArrowRight, BadgeCheck, ChevronDown, FileText, Images, ReceiptText, Sparkles } from "lucide-react";
import { Cargando, useApp, useDatos } from "../contexto.jsx";
import { FilaPieza } from "../componentes/Pieza.jsx";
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

function Bienvenida({ pendientes }) {
  const { usuario, puede } = useApp();
  const nombre = nombrePila(usuario.nombre);
  let titulo = `Hola, ${nombre}`;
  let texto = "Pega un texto y pide a Claude que lo resuma, lo amplíe, lo corrija o proponga variaciones. Tú decides qué cambios se quedan.";
  if (puede("generar_imagen")) {
    titulo = `¿Qué creamos hoy, ${nombre}?`;
    texto = "Describe una pieza y en menos de un minuto tendrás la imagen en la galería, lista para revisar.";
  } else if (puede("aprobar")) {
    texto = pendientes
      ? `Tienes ${pendientes} ${pendientes === 1 ? "pieza pendiente" : "piezas pendientes"} de revisión. Las tienes en la lista de abajo.`
      : "No hay piezas pendientes de revisión. Cuando el equipo envíe una, aparecerá aquí abajo.";
  }
  return (
    <div className="hero">
      <Text className="seccion" c="cielo.3">{ROLES[usuario.rol]} · {hoyLargo()}</Text>
      <Title order={1} c="white" mt={4}>{titulo}</Title>
      <Text c="noche.2" mt={6} maw={620}>{texto}</Text>
      <Group gap="sm" mt="lg">
        {puede("generar_imagen") && <Button component="a" href="#/generar" variant="white" leftSection={<Sparkles size={16} />}>Generar imagen</Button>}
        {puede("editar_texto") && <Button component="a" href="#/textos" variant="white" leftSection={<FileText size={16} />}>Editar textos</Button>}
        <Button component="a" href="#/galeria" variant="white" leftSection={<Images size={16} />}>Ver la galería</Button>
      </Group>
    </div>
  );
}

function ComoVa({ piezas }) {
  const cuenta = Object.fromEntries(ORDEN_ESTADOS.map((e) => [e, piezas.filter((p) => p.estado === e).length]));
  const total = piezas.length;
  return (
    <Card h="100%">
      <Text fw={600} mb="sm">Cómo va el trabajo · <Text span c="dimmed" fw={400}>{total} piezas</Text></Text>
      <Progress.Root size={14} radius="xl">
        {ORDEN_ESTADOS.filter((e) => cuenta[e]).map((e) => (
          <Tooltip key={e} label={`${ESTADOS[e]}: ${cuenta[e]}`}>
            <Progress.Section value={(100 * cuenta[e]) / Math.max(total, 1)} color={e === "borrador" ? "gray.4" : COLOR_ESTADO[e]} />
          </Tooltip>
        ))}
      </Progress.Root>
      <Group gap="lg" mt="md">
        {ORDEN_ESTADOS.map((e) => (
          <Group key={e} gap={6}>
            <span className={`punto punto-${e}`} />
            <Text size="sm" c="dimmed">{ESTADOS[e]} <b className="oscuro">{cuenta[e]}</b></Text>
          </Group>
        ))}
      </Group>
    </Card>
  );
}

function Cifra({ datos }) {
  const { config, puede } = useApp();
  let titulo, valor, ayuda;
  if (datos.cuota) {
    titulo = "Tus imágenes hoy";
    valor = `${datos.cuota.usadas} de ${datos.cuota.limite}`;
    ayuda = "Límite diario por usuario para proteger el presupuesto. Las imágenes simuladas no cuentan.";
  } else if (puede("ver_costes")) {
    titulo = "Gasto en IA hoy";
    valor = formatoUsd(datos.gasto_hoy);
    ayuda = `Suma de las llamadas a Bedrock de hoy, con los precios del ${config.fecha_precios}.`;
  } else {
    titulo = "Imágenes del equipo";
    valor = datos.piezas.filter((p) => p.tipo === "imagen").length;
    ayuda = "Imágenes guardadas en la galería.";
  }
  return (
    <Card h="100%">
      <Tooltip label={ayuda}><Text size="sm" c="dimmed" w="fit-content">{titulo}</Text></Tooltip>
      <Text fz={30} fw={650} ff="heading" mt={4}>{valor}</Text>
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
    <Accordion variant="contained" radius="lg" mt="lg">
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
  const { datos, error } = useDatos("api/inicio");
  const [verTodo, setVerTodo] = useState(false);

  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const pendientes = ordenPendientes(datos.piezas.filter((p) => p.me_toca));
  const visibles = verTodo ? pendientes : pendientes.slice(0, 5);
  const imagenes = datos.piezas.filter((p) => p.tipo === "imagen");

  return (
    <Stack gap="lg">
      <Bienvenida pendientes={pendientes.length} />

      <Card>
        <Text fw={600} mb="sm">Esperan algo de ti · <Text span c="dimmed" fw={400}>{pendientes.length}</Text></Text>
        {!pendientes.length && <Text size="sm" c="dimmed">Ahora mismo no tienes nada pendiente. Cuando una pieza te necesite, aparecerá aquí.</Text>}
        <Stack gap="xs">{visibles.map((p) => <FilaPieza key={p.activo_id} pieza={p} mostrarTipo />)}</Stack>
        {visibles.length < pendientes.length && (
          <Button variant="subtle" mt="xs" w="fit-content" leftSection={<ChevronDown size={16} />} onClick={() => setVerTodo(true)}>
            Ver las {pendientes.length - visibles.length} restantes
          </Button>
        )}
      </Card>

      <Grid gutter="lg">
        <Grid.Col span={{ base: 12, md: 8 }}><ComoVa piezas={datos.piezas} /></Grid.Col>
        <Grid.Col span={{ base: 12, md: 4 }}><Cifra datos={datos} /></Grid.Col>
      </Grid>

      {imagenes.length > 0 && (
        <div>
          <Group justify="space-between" mb="sm">
            <Title order={2}>Últimas piezas</Title>
            <Anchor href="#/galeria" size="sm">Ver todas <ArrowRight size={14} style={{ verticalAlign: "middle" }} /></Anchor>
          </Group>
          <SimpleGrid cols={{ base: 2, sm: 3, md: 5 }} spacing="md">
            {imagenes.slice(0, 5).map((p) => (
              <a key={p.activo_id} href={`#/galeria/${p.activo_id}`} className="miniatura-enlace">
                <Image src={p.url} alt={p.descripcion} radius="md" className="miniatura" />
                <Text size="xs" c="dimmed" mt={4} truncate>{tituloCorto(p.descripcion, 30)}</Text>
              </a>
            ))}
          </SimpleGrid>
        </div>
      )}

      {datos.actividad?.length > 0 && <Actividad eventos={datos.actividad} />}

      <Accordion variant="contained" radius="lg">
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
