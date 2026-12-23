// Tablero (I30): todas las piezas del equipo por estado, en columnas. Solo lee;
// para actuar sobre una pieza se abre en Textos o en su ficha de la Galería.
import { Alert, Card, Group, Image, Paper, SegmentedControl, Select, SimpleGrid, Stack, Switch, Text, TextInput } from "@mantine/core";
import { FileText, Image as IconoImagen, Search } from "lucide-react";
import { Cargando, useDatos, useListaAlDia, useRenovarImagenes } from "../contexto.jsx";
import { CabeceraPagina, ClienteTexto, Contador, SelectorOrden } from "../componentes/Pieza.jsx";
import { useRecordado } from "../ruta.js";
import { coincide, distintos, esUnoDe, nombreCliente, ordenar, ordenPendientes, rutaDePieza, tituloCorto } from "../util.js";

const COLUMNAS = [
  ["borrador", "Borrador"],
  ["rechazado", "Cambios pedidos"],
  ["en_revision", "En revisión"],
  ["aprobado", "Aprobado"],
];
const TODOS = "Todos los clientes";

function Mini({ pieza, renovar }) {
  const Icono = pieza.tipo === "texto" ? FileText : IconoImagen;
  return (
    <Paper p="sm" withBorder className="mini" component="a" href={rutaDePieza(pieza)}>
      {pieza.tipo === "imagen" && pieza.url && <Image src={pieza.miniatura || pieza.url} loading="lazy" alt={pieza.descripcion} radius="sm" h={84} mb={8} onError={renovar} />}
      <Group gap={6} wrap="nowrap" align="flex-start">
        <Icono size={15} className="icono-suave" style={{ marginTop: 3, flexShrink: 0 }} />
        <Text size="sm" fw={600} lineClamp={2}>{tituloCorto(pieza.titulo, 52)}</Text>
      </Group>
      <Text size="xs" c="dimmed" mt={4} className="detalle"><ClienteTexto cliente={pieza.cliente} /><Contador pieza={pieza} /></Text>
      <Group justify="space-between" mt={6} wrap="nowrap">
        <Text size="xs" fw={pieza.me_toca ? 600 : 400} c={pieza.me_toca ? "cielo.9" : "dimmed"} truncate>
          {pieza.me_toca ? "Te toca a ti" : pieza.a_quien_le_toca}
        </Text>
      </Group>
    </Paper>
  );
}

export default function Tablero() {
  const { datos, error, recargar } = useDatos("api/piezas");
  const renovar = useRenovarImagenes(recargar);
  const [busqueda, setBusqueda] = useRecordado("tablero.busqueda", "");
  const [cliente, setCliente] = useRecordado("tablero.cliente", TODOS);
  const [tipo, setTipo] = useRecordado("tablero.tipo", "todo");
  const [soloMias, setSoloMias] = useRecordado("tablero.mias", false);
  const [orden, setOrden] = useRecordado("tablero.orden", "recomendado");
  useListaAlDia(datos?.piezas, recargar);

  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;
  const piezas = datos.piezas;
  const cabecera = (
    <CabeceraPagina titulo="Tablero" subtitulo="Todas las piezas del equipo según su estado." />
  );
  if (!piezas.length) {
    return (
      <>
        {cabecera}
        <Card className="lienzo"><Text size="sm" c="dimmed">Todavía no hay piezas. Crea un texto o genera una imagen.</Text></Card>
      </>
    );
  }

  const clientes = distintos(piezas.map(nombreCliente));
  const filtradas = piezas.filter(
    (p) =>
      coincide(busqueda, p.titulo, p.descripcion, p.cliente) &&
      (cliente === TODOS || esUnoDe(nombreCliente(p), [cliente])) &&
      (tipo === "todo" || p.tipo === tipo) &&
      (!soloMias || p.me_toca),
  );

  return (
    <>
      {cabecera}
      <Group mb="lg" gap="sm" wrap="wrap">
        <TextInput leftSection={<Search size={16} />} placeholder="Buscar por título o cliente" aria-label="Buscar en el Tablero" value={busqueda} onChange={(e) => setBusqueda(e.currentTarget.value)} w={260} />
        <Select data={[TODOS, ...clientes]} value={cliente} onChange={(v) => setCliente(v || TODOS)} allowDeselect={false} w={200} aria-label="Cliente" searchable />
        <SegmentedControl
          value={tipo}
          onChange={setTipo}
          data={[{ value: "todo", label: "Todo" }, { value: "texto", label: "Textos" }, { value: "imagen", label: "Imágenes" }]}
        />
        <SelectorOrden valor={orden} alCambiar={setOrden} />
        <Switch ml="auto" label="Solo lo que me toca" checked={soloMias} onChange={(e) => setSoloMias(e.currentTarget.checked)} />
      </Group>
      <SimpleGrid cols={{ base: 1, sm: 2, lg: 4 }} spacing="md">
        {COLUMNAS.map(([estado, titulo]) => {
          const grupo = ordenar(filtradas.filter((p) => p.estado === estado), orden, ordenPendientes);
          return (
            <div key={estado} className="columna-tablero">
              <Group gap={8} mb="sm" px={4}>
                <span className={`punto punto-${estado}`} />
                <Text fw={600} size="sm">{titulo}</Text>
                <Text size="sm" c="dimmed" ml="auto" className="cuenta-columna">{grupo.length}</Text>
              </Group>
              <Stack gap="xs">
                {!grupo.length && <Text size="xs" c="dimmed" px={4} pb={4}>Sin piezas</Text>}
                {grupo.map((p) => <Mini key={p.activo_id} pieza={p} renovar={renovar} />)}
              </Stack>
            </div>
          );
        })}
      </SimpleGrid>
    </>
  );
}
