import { useMemo, useState } from "react";
import { Accordion, Alert, Button, Card, Chip, Code, Grid, Group, Image, Loader, Modal, MultiSelect, Pagination, Popover, SimpleGrid, Stack, Text, TextInput } from "@mantine/core";
import { useMediaQuery } from "@mantine/hooks";
import { Expand, Filter, Search } from "lucide-react";
import { Cargando, useApp, useDatos, useRenovarImagenes } from "../contexto.jsx";
import { CabeceraPagina, ClienteTexto, Contador, EstadoBadge } from "../componentes/Pieza.jsx";
import { CabeceraPieza, Comentarios, Encargo, ImagenAnterior, PeticionCambios } from "../componentes/Revision.jsx";
import { ir, useRecordado, volverA } from "../ruta.js";
import { coincide, ESTADOS, fechaLocal, formatoUsd, nombrePila } from "../util.js";

const POR_PAGINA = 12;

// La imagen ocupa su sitio desde el principio (con su proporción) y avisa mientras
// carga: el aprobador no debe ver la ficha vacía ni decidir sin la imagen (I38).
function ImagenFicha({ pieza, alFallar }) {
  const [estado, setEstado] = useState("cargando");
  const [an, al] = (pieza.aspecto || "1:1").split(":").map(Number);
  return (
    <div className="imagen-ficha" style={{ aspectRatio: `${an} / ${al}` }}>
      {/* La miniatura se ve al momento, mientras llega la grande (I50). */}
      {estado === "cargando" && pieza.miniatura !== pieza.url && <img className="imagen-ficha-previa" src={pieza.miniatura} alt="" />}
      {estado !== "lista" && (estado === "error" || pieza.miniatura === pieza.url) && (
        <Stack align="center" justify="center" gap={6} className="imagen-ficha-aviso">
          {estado === "cargando" ? <Loader size="sm" /> : null}
          <Text size="sm" c="dimmed">{estado === "cargando" ? "Cargando la imagen..." : "No se ha podido cargar la imagen. Lo intento de nuevo..."}</Text>
        </Stack>
      )}
      <img
        key={pieza.url}
        src={pieza.url}
        alt={pieza.descripcion}
        onLoad={() => setEstado("lista")}
        onError={() => { setEstado("error"); alFallar(); }}
        style={{ opacity: estado === "lista" ? 1 : 0 }}
      />
    </div>
  );
}

function Ficha({ id, alCambiar, alBorrar }) {
  const { config } = useApp();
  const { datos, error, recargar } = useDatos(`api/piezas/${id}`);
  const renovar = useRenovarImagenes(recargar);
  const [nota, setNota] = useState("");
  const cambiar = () => {
    recargar();
    alCambiar();
  };
  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;
  const p = datos.pieza;
  return (
    <>
      <CabeceraPieza nota={nota} setNota={setNota} pieza={p} titulo={p.titulo} detalle={fechaLocal(p.fecha)} alCambiar={cambiar} alBorrar={alBorrar} />
      <Grid gutter="lg">
        <Grid.Col span={{ base: 12, md: 6 }}>
          <ImagenFicha pieza={p} alFallar={renovar} />
          <Accordion variant="contained" mt="sm">
            <Accordion.Item value="datos">
              <Accordion.Control>Descripción y datos de generación</Accordion.Control>
              <Accordion.Panel>
                <Text size="sm" mb="sm" style={{ whiteSpace: "pre-wrap" }}>{p.descripcion}</Text>
                <Text size="sm"><b>Modelo:</b> {p.modelo_nombre}</Text>
                <Text size="sm"><b>Estilo:</b> {config.imagen.estilos[p.estilo] || p.estilo}</Text>
                <Text size="sm"><b>Formato:</b> {p.aspecto} · <b>Semilla:</b> {p.semilla}</Text>
                {p.diversidad != null && <Text size="sm"><b>Variedad de personas:</b> {p.diversidad ? "pedida" : "no pedida"}</Text>}
                <Text size="sm" mb="sm"><b>Coste:</b> {formatoUsd(p.coste_usd)}</Text>
                <Text size="sm" fw={600}>Prompt enviado al modelo</Text>
                <Code block>{p.prompt_modelo}</Code>
                {p.negative_prompt && (
                  <>
                    <Text size="sm" fw={600} mt="sm">Prompt negativo</Text>
                    <Code block>{p.negative_prompt}</Code>
                  </>
                )}
              </Accordion.Panel>
            </Accordion.Item>
          </Accordion>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 6 }}>
          {datos.anterior && <ImagenAnterior anterior={datos.anterior} />}
          <PeticionCambios pieza={p} hilo={datos.comentarios} alCambiar={cambiar} />
          <Encargo key={`${p.cliente}|${p.briefing}`} pieza={p} alCambiar={cambiar} />
          <Comentarios nota={nota} setNota={setNota} pieza={p} hilo={datos.comentarios} alCambiar={cambiar} />
        </Grid.Col>
      </Grid>
    </>
  );
}

export default function Galeria({ abrir }) {
  const { config } = useApp();
  const { datos, error, recargar } = useDatos("api/piezas");
  const renovar = useRenovarImagenes(recargar);
  const [busqueda, setBusqueda] = useRecordado("galeria.busqueda", "");
  const [estados, setEstados] = useRecordado("galeria.estados", []);
  const [autores, setAutores] = useRecordado("galeria.autores", []);
  const [estilos, setEstilos] = useRecordado("galeria.estilos", []);
  const [pagina, setPagina] = useRecordado("galeria.pagina", 1);
  const movil = useMediaQuery("(max-width: 48em)");

  const imagenes = useMemo(() => (datos ? datos.piezas.filter((p) => p.tipo === "imagen") : []), [datos]);
  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const filtradas = imagenes.filter(
    (i) =>
      coincide(busqueda, i.cliente, i.descripcion) &&
      (!estados.length || estados.includes(i.estado)) &&
      (!autores.length || autores.includes(i.autor_nombre)) &&
      (!estilos.length || estilos.includes(i.estilo)),
  );
  const paginas = Math.max(Math.ceil(filtradas.length / POR_PAGINA), 1);
  const actual = Math.min(pagina, paginas);
  const visibles = filtradas.slice((actual - 1) * POR_PAGINA, actual * POR_PAGINA);
  const cuenta = Object.fromEntries(Object.keys(ESTADOS).map((e) => [e, imagenes.filter((i) => i.estado === e).length]));
  const n = imagenes.length;
  // Al cerrar la ficha se vuelve a donde se abrió: Inicio, Tablero, Generar o la Galería.
  const cerrar = () => ir(volverA("#/galeria"));

  return (
    <>
      <CabeceraPagina titulo="Galería" subtitulo={`${n} ${n === 1 ? "imagen" : "imágenes"}, de la más reciente a la más antigua.`} />
      {!n ? (
        <Card className="lienzo"><Text size="sm" c="dimmed">Todavía no hay imágenes. Genera la primera desde Generar imagen.</Text></Card>
      ) : (
        <>
          <Group mb="md" gap="sm" wrap="wrap">
            <TextInput leftSection={<Search size={16} />} placeholder="Buscar por cliente o descripción" value={busqueda} onChange={(e) => { setBusqueda(e.currentTarget.value); setPagina(1); }} w={300} />
            <Chip.Group multiple value={estados} onChange={(v) => { setEstados(v); setPagina(1); }}>
              <Group gap={6}>
                {Object.entries(ESTADOS).filter(([e]) => cuenta[e]).map(([e, nombre]) => (
                  <Chip key={e} value={e} size="sm">{nombre} · {cuenta[e]}</Chip>
                ))}
              </Group>
            </Chip.Group>
            <Popover width={280} position="bottom-end" shadow="md">
              <Popover.Target>
                <Button variant="default" leftSection={<Filter size={16} />} ml="auto">Filtros{autores.length + estilos.length ? ` (${autores.length + estilos.length})` : ""}</Button>
              </Popover.Target>
              <Popover.Dropdown>
                <Stack gap="sm">
                  <MultiSelect label="Autor" placeholder="Todos" data={[...new Set(imagenes.map((i) => i.autor_nombre))].sort()} value={autores} onChange={setAutores} comboboxProps={{ withinPortal: false }} />
                  <MultiSelect label="Estilo" placeholder="Todos" data={Object.entries(config.imagen.estilos).map(([value, label]) => ({ value, label }))} value={estilos} onChange={setEstilos} comboboxProps={{ withinPortal: false }} />
                </Stack>
              </Popover.Dropdown>
            </Popover>
          </Group>
          {filtradas.length !== n && <Text size="sm" c="dimmed" mb="sm">{filtradas.length} de {n} imágenes</Text>}
          {!filtradas.length && <Alert color="gray">Ninguna imagen cumple los filtros.</Alert>}
          <SimpleGrid cols={{ base: 1, xs: 2, md: 3, lg: 4 }} spacing="md">
            {visibles.map((i) => (
              <Card key={i.activo_id} padding="xs" className="tarjeta-imagen">
                <a href={`#/galeria/${i.activo_id}`} className="miniatura-enlace">
                  <div className="miniatura-con-estado">
                    <Image src={i.miniatura || i.url} loading="lazy" alt={i.descripcion} radius="md" className="miniatura" onError={renovar} />
                    <span className="chip-estado"><EstadoBadge estado={i.estado} size="sm" /></span>
                  </div>
                </a>
                <Stack gap={2} px={4} pt="xs">
                  <Text fw={600} truncate><ClienteTexto cliente={i.cliente} /></Text>
                  <Text size="sm" c="dimmed" truncate title={i.descripcion}>{i.titulo}</Text>
                  <Group justify="space-between" wrap="nowrap">
                    <Text size="xs" c="dimmed" className="detalle">{nombrePila(i.autor_nombre)} · {fechaLocal(i.fecha, { soloDia: true })}<Contador pieza={i} /></Text>
                    <Button component="a" href={`#/galeria/${i.activo_id}`} size="compact-sm" variant="subtle" leftSection={<Expand size={14} />}>Ver</Button>
                  </Group>
                </Stack>
              </Card>
            ))}
          </SimpleGrid>
          {paginas > 1 && <Group justify="center" mt="lg"><Pagination total={paginas} value={actual} onChange={setPagina} getControlProps={(c) => ({ "aria-label": c === "previous" ? "Página anterior" : "Página siguiente" })} /></Group>}
        </>
      )}
      <Modal opened={Boolean(abrir)} onClose={cerrar} size="90rem" fullScreen={movil} title="Ficha de la imagen" padding="lg">
        {abrir && <Ficha key={abrir} id={abrir} alCambiar={recargar} alBorrar={() => { cerrar(); recargar(); }} />}
      </Modal>
    </>
  );
}
