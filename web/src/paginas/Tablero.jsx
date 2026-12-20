// Tablero (I30): todas las piezas del equipo por estado, en columnas. Solo lee;
// para actuar sobre una pieza se abre en Textos o en su ficha de la Galería.
import { useState } from "react";
import { Alert, Anchor, Card, Group, Image, Paper, SegmentedControl, Select, SimpleGrid, Stack, Switch, Text } from "@mantine/core";
import { ArrowRight, FileText, Image as IconoImagen, KanbanSquare } from "lucide-react";
import { Cargando, useDatos } from "../contexto.jsx";
import { CabeceraPagina, ClienteTexto, Contador } from "../componentes/Pieza.jsx";
import { ordenPendientes, rutaDePieza, tituloCorto } from "../util.js";

const COLUMNAS = [
  ["borrador", "Borrador"],
  ["rechazado", "Cambios pedidos"],
  ["en_revision", "En revisión"],
  ["aprobado", "Aprobado"],
];
const TODOS = "Todos los clientes";

function Mini({ pieza }) {
  const Icono = pieza.tipo === "texto" ? FileText : IconoImagen;
  return (
    <Paper p="sm" withBorder className={`mini${pieza.me_toca ? " mini-mia" : ""}`} component="a" href={rutaDePieza(pieza)}>
      {pieza.tipo === "imagen" && pieza.url && <Image src={pieza.url} alt={pieza.descripcion} radius="sm" h={110} mb={8} />}
      <Group gap={6} wrap="nowrap" align="flex-start">
        <Icono size={15} className="icono-suave" style={{ marginTop: 3, flexShrink: 0 }} />
        <Text size="sm" fw={600} lineClamp={2}>{tituloCorto(pieza.titulo, 52)}</Text>
      </Group>
      <Text size="xs" c="dimmed" mt={4} className="detalle"><ClienteTexto cliente={pieza.cliente} /><Contador pieza={pieza} /></Text>
      <Group justify="space-between" mt={6} wrap="nowrap">
        <Text size="xs" fw={pieza.me_toca ? 700 : 400} c={pieza.me_toca ? "cielo.8" : "dimmed"} truncate>
          {pieza.me_toca ? "Te toca a ti" : pieza.a_quien_le_toca}
        </Text>
        <Anchor component="span" size="xs" fw={600} style={{ display: "inline-flex", alignItems: "center", gap: 2, flexShrink: 0 }}>
          Abrir <ArrowRight size={12} />
        </Anchor>
      </Group>
    </Paper>
  );
}

export default function Tablero() {
  const { datos, error } = useDatos("api/piezas");
  const [cliente, setCliente] = useState(TODOS);
  const [tipo, setTipo] = useState("todo");
  const [soloMias, setSoloMias] = useState(false);

  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;
  const piezas = datos.piezas;
  const cabecera = (
    <CabeceraPagina seccion="General" titulo="Tablero" subtitulo="Todas las piezas del equipo según su estado. Abre una para revisarla o seguir trabajando en ella." />
  );
  if (!piezas.length) {
    return (
      <>
        {cabecera}
        <Card className="lienzo"><Group gap="sm"><KanbanSquare size={20} /><Text>Todavía no hay piezas. Crea un texto o genera una imagen.</Text></Group></Card>
      </>
    );
  }

  const nombreCliente = (p) => p.cliente || "Sin cliente";
  const clientes = [...new Set(piezas.map(nombreCliente))].sort((a, b) => a.localeCompare(b, "es"));
  const filtradas = piezas.filter(
    (p) =>
      (cliente === TODOS || nombreCliente(p) === cliente) &&
      (tipo === "todo" || p.tipo === tipo) &&
      (!soloMias || p.me_toca),
  );

  return (
    <>
      {cabecera}
      <Group mb="lg" gap="sm" wrap="wrap">
        <Select data={[TODOS, ...clientes]} value={cliente} onChange={(v) => setCliente(v || TODOS)} allowDeselect={false} w={240} aria-label="Cliente" searchable />
        <SegmentedControl
          value={tipo}
          onChange={setTipo}
          data={[{ value: "todo", label: "Todo" }, { value: "texto", label: "Textos" }, { value: "imagen", label: "Imágenes" }]}
        />
        <Switch ml="auto" label="Solo lo que me toca" checked={soloMias} onChange={(e) => setSoloMias(e.currentTarget.checked)} />
      </Group>
      <SimpleGrid cols={{ base: 1, sm: 2, lg: 4 }} spacing="md">
        {COLUMNAS.map(([estado, titulo]) => {
          const grupo = ordenPendientes(filtradas.filter((p) => p.estado === estado));
          return (
            <div key={estado} className="columna-tablero">
              <Group gap={8} mb="sm" px={4}>
                <span className={`punto punto-${estado}`} />
                <Text fw={650}>{titulo}</Text>
                <Text size="sm" c="dimmed" ml="auto" className="cuenta-columna">{grupo.length}</Text>
              </Group>
              <Stack gap="xs">
                {!grupo.length && <Text size="sm" c="dimmed" px={4}>Nada por aquí.</Text>}
                {grupo.map((p) => <Mini key={p.activo_id} pieza={p} />)}
              </Stack>
            </div>
          );
        })}
      </SimpleGrid>
    </>
  );
}
