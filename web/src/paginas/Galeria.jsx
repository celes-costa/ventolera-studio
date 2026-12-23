import { useEffect, useMemo, useState } from "react";
import { Accordion, Alert, Anchor, Button, Card, Code, Grid, Group, Image, Loader, Modal, Pagination, SimpleGrid, Stack, Text, TextInput } from "@mantine/core";
import { useMediaQuery } from "@mantine/hooks";
import { Expand, ImagePlus, Search } from "lucide-react";
import { Cargando, useApp, useDatos, useRenovarImagenes } from "../contexto.jsx";
import { AmpliarImagen, BotonFiltros, CabeceraPagina, ClienteTexto, Contador, EstadoBadge, FiltroEstados, fechaDeLista, FiltrosPuestos, QUE_MIRAR, SelectorOrden } from "../componentes/Pieza.jsx";
import { CabeceraPieza, Comentarios, Encargo, ImagenAnterior, lineaEstado, PeticionCambios } from "../componentes/Revision.jsx";
import { ir, useRecordado, volverA } from "../ruta.js";
import { coincide, distintos, esUnoDe, fechaLocal, formatoUsd, nombreCliente, nombrePila, ordenar } from "../util.js";

const POR_PAGINA = 12;

// La imagen ocupa su sitio desde el principio (con su proporción) y avisa mientras
// carga: el aprobador no debe ver la ficha vacía ni decidir sin la imagen (I38).
function ImagenFicha({ pieza, alFallar }) {
  const [estado, setEstado] = useState("cargando");
  const [ampliada, setAmpliada] = useState(false);
  // Al recargar la ficha, el enlace puede ser otro para la misma imagen. Se sigue con el
  // que ya ha cargado: si no, tras aprobar quedaba en gris hasta bajarla otra vez (I59).
  const [url, setUrl] = useState(pieza.url);
  useEffect(() => {
    if (estado === "error") setUrl(pieza.url);
    // Solo cuando llega un enlace nuevo.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pieza.url]);
  const fallo = () => { setEstado("error"); alFallar(); };   // enlace caducado: se pide otro
  const [an, al] = (pieza.aspecto || "1:1").split(":").map(Number);
  return (
    <div className={`imagen-ficha${lineaEstado(pieza) ? " con-linea" : ""}`} style={{ aspectRatio: `${an} / ${al}` }}>
      {/* La miniatura se ve al momento, mientras llega la grande (I50). */}
      {estado === "cargando" && pieza.miniatura !== pieza.url && <img className="imagen-ficha-previa" src={pieza.miniatura} alt="" />}
      {estado !== "lista" && (estado === "error" || pieza.miniatura === pieza.url) && (
        <Stack align="center" justify="center" gap={6} className="imagen-ficha-aviso">
          {estado === "cargando" ? <Loader size="sm" /> : null}
          <Text size="sm" c="dimmed">{estado === "cargando" ? "Cargando la imagen..." : "No se ha podido cargar la imagen. Lo intento de nuevo..."}</Text>
        </Stack>
      )}
      <img
        key={url}
        src={url}
        alt={pieza.descripcion}
        onLoad={() => setEstado("lista")}
        onError={fallo}
        style={{ opacity: estado === "lista" ? 1 : 0, cursor: "zoom-in" }}
        onClick={() => setAmpliada(true)}
      />
      {estado === "lista" && <AmpliarImagen pieza={{ ...pieza, url }} abierta={ampliada} alCambiar={setAmpliada} alFallar={fallo} revisar={pieza.acciones.includes("aprobar")} />}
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
      <CabeceraPieza nota={nota} setNota={setNota} pieza={p} hilo={datos.comentarios} titulo={p.titulo} detalle={fechaLocal(p.fecha)} alCambiar={cambiar} alBorrar={alBorrar} />
      <Grid gutter="lg">
        <Grid.Col span={{ base: 12, md: 6 }}>
          <ImagenFicha pieza={p} alFallar={renovar} />
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 6 }}>
          {datos.anterior && <ImagenAnterior anterior={datos.anterior} />}
          <PeticionCambios pieza={p} hilo={datos.comentarios} alCambiar={cambiar} />
          <Encargo key={`${p.cliente}|${p.briefing}`} pieza={p} alCambiar={cambiar} />
          {p.acciones.includes("aprobar") && (
            <Text size="sm" c="dimmed" mb="md" px="xs"><b className="oscuro">Antes de aprobar,</b> amplía la imagen y mira si hay {QUE_MIRAR}.</Text>
          )}
          {/* Aquí y no bajo la imagen: allí obligaba a hacer scroll (I55). */}
          <Accordion variant="contained" mb="sm">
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
          <Comentarios nota={nota} setNota={setNota} pieza={p} hilo={datos.comentarios} alCambiar={cambiar} />
        </Grid.Col>
      </Grid>
    </>
  );
}

export default function Galeria({ abrir }) {
  const { config, puede } = useApp();
  const { datos, error, recargar } = useDatos("api/piezas");
  const renovar = useRenovarImagenes(recargar);
  const [busqueda, setBusqueda] = useRecordado("galeria.busqueda", "");
  const [estados, setEstados] = useRecordado("galeria.estados", []);
  const [autores, setAutores] = useRecordado("galeria.autores", []);
  const [clientes, setClientes] = useRecordado("galeria.clientes", []);
  const [estilos, setEstilos] = useRecordado("galeria.estilos", []);
  const [orden, setOrden] = useRecordado("galeria.orden", "recomendado");
  const [pagina, setPagina] = useRecordado("galeria.pagina", 1);
  const movil = useMediaQuery("(max-width: 48em)");

  const imagenes = useMemo(() => (datos ? datos.piezas.filter((p) => p.tipo === "imagen") : []), [datos]);
  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const sinEstado = imagenes.filter(
    (i) =>
      coincide(busqueda, i.cliente, i.descripcion) &&
      (!clientes.length || esUnoDe(nombreCliente(i), clientes)) &&
      (!autores.length || autores.includes(i.autor_nombre)) &&
      (!estilos.length || estilos.includes(i.estilo)),
  );
  const filtradas = ordenar(sinEstado.filter((i) => !estados.length || estados.includes(i.estado)), orden);
  const campos = [
    { titulo: "Cliente", opciones: distintos(imagenes.map(nombreCliente)), valor: clientes, alCambiar: (v) => { setClientes(v); setPagina(1); } },
    { titulo: "Autor", opciones: distintos(imagenes.map((i) => i.autor_nombre)), valor: autores, alCambiar: (v) => { setAutores(v); setPagina(1); } },
    { titulo: "Estilo", opciones: Object.entries(config.imagen.estilos).map(([value, label]) => ({ value, label })), valor: estilos, alCambiar: (v) => { setEstilos(v); setPagina(1); } },
  ];
  const quitarTodo = () => { setBusqueda(""); setEstados([]); setClientes([]); setAutores([]); setEstilos([]); setPagina(1); };
  const paginas = Math.max(Math.ceil(filtradas.length / POR_PAGINA), 1);
  const actual = Math.min(pagina, paginas);
  const visibles = filtradas.slice((actual - 1) * POR_PAGINA, actual * POR_PAGINA);
  const n = imagenes.length;
  // Al cerrar la ficha se vuelve a donde se abrió: Inicio, Tablero, Generar o la Galería.
  const cerrar = () => ir(volverA("#/galeria"));
  // Con otra ventana encima (ampliar, borrar...), Esc cierra solo esa y no también la ficha (I59).
  const cerrarFicha = () => document.querySelectorAll(".mantine-Modal-content").length < 2 && cerrar();

  return (
    <>
      <CabeceraPagina titulo="Galería" subtitulo={`${n} ${n === 1 ? "imagen" : "imágenes"}${orden === "recomendado" ? ", de la más reciente a la más antigua" : ""}.`}>
        {puede("generar_imagen") && <Button component="a" href="#/generar" leftSection={<ImagePlus size={18} />}>Generar imagen</Button>}
      </CabeceraPagina>
      {!n ? (
        <Card className="lienzo"><Text size="sm" c="dimmed">Todavía no hay imágenes.{puede("generar_imagen") ? " Crea la primera con Generar imagen." : ""}</Text></Card>
      ) : (
        <>
          <Group mb="md" gap="sm" wrap="wrap">
            <TextInput leftSection={<Search size={16} />} placeholder="Buscar por cliente o descripción" value={busqueda} onChange={(e) => { setBusqueda(e.currentTarget.value); setPagina(1); }} w={300} />
            <FiltroEstados piezas={imagenes} filtradas={sinEstado} valor={estados} alCambiar={(v) => { setEstados(v); setPagina(1); }} />
            <SelectorOrden valor={orden} alCambiar={(v) => { setOrden(v); setPagina(1); }} ml="auto" />
            <BotonFiltros campos={campos} />
          </Group>
          <FiltrosPuestos campos={campos} />
          {filtradas.length !== n && <Text size="sm" c="dimmed" mb="sm">{filtradas.length} de {n} imágenes</Text>}
          {!filtradas.length && (
            <Alert color="gray">Ninguna imagen cumple los filtros. <Anchor component="button" type="button" size="sm" onClick={quitarTodo}>Quitar la búsqueda y los filtros</Anchor></Alert>
          )}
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
                    <Text size="xs" c="dimmed" className="detalle">{nombrePila(i.autor_nombre)} · {fechaDeLista(i, orden, i.fecha)}<Contador pieza={i} /></Text>
                    <Button component="a" href={`#/galeria/${i.activo_id}`} size="compact-sm" variant="subtle" leftSection={<Expand size={14} />}>Ver</Button>
                  </Group>
                </Stack>
              </Card>
            ))}
          </SimpleGrid>
          {paginas > 1 && <Group justify="center" mt="lg"><Pagination total={paginas} value={actual} onChange={setPagina} getControlProps={(c) => ({ "aria-label": c === "previous" ? "Página anterior" : "Página siguiente" })} /></Group>}
        </>
      )}
      <Modal opened={Boolean(abrir)} onClose={cerrarFicha} size="90rem" yOffset={16} fullScreen={movil} title="Ficha de la imagen" padding="lg">
        {abrir && <Ficha key={abrir} id={abrir} alCambiar={recargar} alBorrar={() => { cerrar(); recargar(); }} />}
      </Modal>
    </>
  );
}
