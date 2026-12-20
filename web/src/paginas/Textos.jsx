// Textos (bloques 2 y 3): la lista de textos y, al abrir uno, el editor con
// Claude a la izquierda y el encargo y los comentarios a la derecha (I29, I31).
import { useEffect, useMemo, useState } from "react";
import {
  Alert, Badge, Button, Card, Chip, Grid, Group, Modal, NativeSelect, Paper, Popover, Stack, Table, Tabs,
  TagsInput, Text, Textarea, TextInput, Title, Tooltip,
} from "@mantine/core";
import {
  ArrowLeft, Check, CheckCircle2, ChevronDown, FilePlus2, FileText, History, Maximize2, Minimize2, PenLine,
  RefreshCcw, RotateCcw, Save, Search, Shuffle, SlidersHorizontal, Sparkles, SpellCheck, TriangleAlert, Undo2, X,
} from "lucide-react";
import { ErrorApi, llamar } from "../api.js";
import { avisar, Cargando, useApp, useDatos } from "../contexto.jsx";
import { CabeceraPagina, FilaPieza, Trozos } from "../componentes/Pieza.jsx";
import { CabeceraPieza, Comentarios, Encargo } from "../componentes/Revision.jsx";
import { ir } from "../ruta.js";
import { ESTADOS, fechaLocal, formatoSegundos, formatoUsd, ordenPendientes } from "../util.js";

const ICONO_OPERACION = { resumir: Minimize2, expandir: Maximize2, corregir: SpellCheck, variaciones: Shuffle };
const MOSTRAR_OTROS = 6;

// --- Lista ---------------------------------------------------------------------

function NuevoTexto({ abierto, alCerrar }) {
  const { config } = useApp();
  const [campos, setCampos] = useState({ titulo: "", cliente: "", texto: "", marcas: [], encargo: "" });
  const [error, setError] = useState("");
  const [creando, setCreando] = useState(false);
  const poner = (campo) => (e) => setCampos({ ...campos, [campo]: e?.currentTarget ? e.currentTarget.value : e });
  const completo = campos.titulo.trim() && campos.cliente.trim() && campos.texto.trim();

  async function crear() {
    setCreando(true);
    setError("");
    try {
      const { pieza } = await llamar("api/textos", { metodo: "POST", cuerpo: campos });
      avisar("Texto creado como v1");
      setCampos({ titulo: "", cliente: "", texto: "", marcas: [], encargo: "" });
      alCerrar();
      ir(`#/textos/${pieza.activo_id}`);
    } catch (e) {
      setError(e.message);
    } finally {
      setCreando(false);
    }
  }

  return (
    <Modal opened={abierto} onClose={alCerrar} title="Nuevo texto" size="lg">
      <Stack gap="sm">
        <Group grow align="flex-start">
          <TextInput label="Título" placeholder="Por ejemplo: Post de lanzamiento" maxLength={80} required value={campos.titulo} onChange={poner("titulo")} data-autofocus />
          <TextInput label="Cliente" placeholder="Nombre del cliente" maxLength={60} required value={campos.cliente} onChange={poner("cliente")} />
        </Group>
        <Textarea label="Texto" placeholder="Pega o escribe el borrador" autosize minRows={5} maxRows={14} maxLength={config.texto.max_caracteres} required value={campos.texto} onChange={poner("texto")} />
        <TagsInput
          label="Marcas y nombres que no se pueden perder"
          description="Si una propuesta de Claude los quita, te aviso. El cliente ya se comprueba solo."
          placeholder="Escribe y pulsa Intro"
          maxTags={20}
          value={campos.marcas}
          onChange={poner("marcas")}
        />
        <Textarea label="Qué pidió el cliente (opcional)" description={config.revision.ayuda_encargo} autosize minRows={2} maxLength={config.revision.max_encargo} value={campos.encargo} onChange={poner("encargo")} />
        {error && <Alert color="red">{error}</Alert>}
        <Group justify="flex-end">
          <Button variant="subtle" onClick={alCerrar}>Cancelar</Button>
          <Button leftSection={<FilePlus2 size={16} />} disabled={!completo} loading={creando} onClick={crear}>Crear texto</Button>
        </Group>
      </Stack>
    </Modal>
  );
}

function Lista() {
  const { puede } = useApp();
  const { datos, error } = useDatos("api/piezas");
  const [busqueda, setBusqueda] = useState("");
  const [estados, setEstados] = useState([]);
  const [verTodos, setVerTodos] = useState(false);
  const [creando, setCreando] = useState(false);

  const lista = useMemo(() => (datos ? datos.piezas.filter((p) => p.tipo === "texto") : []), [datos]);
  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const texto = busqueda.trim().toLowerCase();
  const filtrados = lista.filter(
    (t) => (!texto || `${t.titulo} ${t.cliente || ""}`.toLowerCase().includes(texto)) && (!estados.length || estados.includes(t.estado)),
  );
  const pendientes = ordenPendientes(filtrados.filter((t) => t.me_toca));
  const orden = { rechazado: 0, en_revision: 1, borrador: 2, aprobado: 3 };
  const otros = filtrados
    .filter((t) => !t.me_toca)
    .sort((a, b) => orden[a.estado] - orden[b.estado] || (b.actualizado || "").localeCompare(a.actualizado || ""));
  const visibles = verTodos ? otros : otros.slice(0, MOSTRAR_OTROS);
  const cuenta = Object.fromEntries(Object.keys(ESTADOS).map((e) => [e, lista.filter((t) => t.estado === e).length]));

  return (
    <>
      <CabeceraPagina seccion="Estudio" titulo="Textos" subtitulo="Escribe, mejora con Claude y envía a revisión. Cada cambio guardado es una versión nueva.">
        {puede("editar_texto") && <Button leftSection={<FilePlus2 size={18} />} onClick={() => setCreando(true)}>Nuevo texto</Button>}
      </CabeceraPagina>
      <NuevoTexto abierto={creando} alCerrar={() => setCreando(false)} />

      {!lista.length ? (
        <Card className="lienzo"><Group gap="sm"><FileText size={20} /><Text>Todavía no hay textos.{puede("editar_texto") ? " Crea el primero con Nuevo texto." : ""}</Text></Group></Card>
      ) : (
        <>
          <Group mb="lg" gap="sm" wrap="wrap">
            <TextInput leftSection={<Search size={16} />} placeholder="Buscar por título o cliente" value={busqueda} onChange={(e) => setBusqueda(e.currentTarget.value)} w={300} />
            <Chip.Group multiple value={estados} onChange={setEstados}>
              <Group gap={6}>
                {Object.entries(ESTADOS).filter(([e]) => cuenta[e]).map(([e, nombre]) => (
                  <Chip key={e} value={e} size="sm">{nombre} · {cuenta[e]}</Chip>
                ))}
              </Group>
            </Chip.Group>
          </Group>

          <Title order={2} mb="xs">Esperan algo de ti</Title>
          <Stack gap="xs" mb="xl">
            {pendientes.length ? pendientes.map((t) => <FilaPieza key={t.activo_id} pieza={t} />) : (
              <Paper p="md" withBorder c="dimmed"><Group gap="xs"><CheckCircle2 size={18} />Nada pendiente por tu parte.</Group></Paper>
            )}
          </Stack>

          <Title order={2} mb="xs">Resto de textos</Title>
          <Stack gap="xs">
            {!otros.length && <Text c="dimmed" size="sm">{filtrados.length ? "No hay más textos." : "Ningún texto cumple los filtros."}</Text>}
            {visibles.map((t) => <FilaPieza key={t.activo_id} pieza={t} />)}
          </Stack>
          {otros.length > visibles.length && (
            <Button variant="subtle" mt="sm" leftSection={<ChevronDown size={16} />} onClick={() => setVerTodos(true)}>
              Ver los {otros.length - visibles.length} restantes
            </Button>
          )}
        </>
      )}
    </>
  );
}

// --- Editor con Claude ----------------------------------------------------------

function Propuesta({ propuesta, pieza, alAceptar, alDescartar }) {
  const [elegida, setElegida] = useState("0");
  const [ocupado, setOcupado] = useState("");
  const opcion = propuesta.opciones[Number(elegida)];
  const v = pieza.version_actual;

  async function aceptar() {
    setOcupado("aceptar");
    try {
      await alAceptar(opcion);
    } finally {
      setOcupado("");
    }
  }

  return (
    <Card className="tarjeta-propuesta">
      <Group justify="space-between" mb="sm" wrap="wrap">
        <Group gap={8}><Sparkles size={18} /><Text fw={650}>Propuesta de Claude</Text></Group>
        <Text size="xs" c="dimmed">{propuesta.modelo} · {formatoUsd(propuesta.coste_usd)} · {formatoSegundos(propuesta.segundos)}</Text>
      </Group>
      {propuesta.opciones.length > 1 && (
        <Tabs value={elegida} onChange={setElegida} mb="sm" variant="pills">
          <Tabs.List>
            {propuesta.opciones.map((o, i) => <Tabs.Tab key={i} value={String(i)}>{o.enfoque || `Opción ${i + 1}`}</Tabs.Tab>)}
          </Tabs.List>
        </Tabs>
      )}
      <Paper p="md" bg="gray.0" withBorder>
        <Trozos trozos={opcion.trozos} />
      </Paper>
      <Text size="xs" c="dimmed" mt={6}>
        En rojo tachado, lo que quita; en verde, lo que añade. {opcion.cambios.quitadas} palabras quitadas y {opcion.cambios.anadidas} añadidas.
      </Text>
      {opcion.avisos.length ? (
        opcion.avisos.map((a) => <Alert key={a} mt="sm" color="yellow" icon={<TriangleAlert size={18} />}>{a}</Alert>)
      ) : (
        <Text size="sm" c="green.8" mt="sm"><Group gap={6} component="span"><CheckCircle2 size={16} />Cifras, fechas y marcas conservadas.</Group></Text>
      )}
      <Group mt="md" gap="xs" justify="flex-end">
        <Button variant="default" leftSection={<X size={16} />} disabled={Boolean(ocupado)} onClick={alDescartar}>Descartar</Button>
        <Button leftSection={<Check size={16} />} loading={ocupado === "aceptar"} onClick={aceptar}>Aceptar como v{v + 1}</Button>
      </Group>
    </Card>
  );
}

function Editor({ pieza, alGuardar, setConflicto }) {
  const { config } = useApp();
  const v = pieza.version_actual;
  const original = pieza.texto_actual;
  const [texto, setTexto] = useState(original);
  const [tono, setTono] = useState("");
  const [pidiendo, setPidiendo] = useState("");
  const [propuesta, setPropuesta] = useState(null);
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);
  const cambiado = texto.trim() !== original.trim();
  const operaciones = config.texto.operaciones;

  // Si llega una versión nueva (guardada aquí o por otra persona), el editor la muestra.
  useEffect(() => setTexto(original), [original, v]);

  async function tratar(promesa, textoUsuario) {
    try {
      const r = await promesa;
      alGuardar(r);
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 409) setConflicto(textoUsuario);
      else setError(e.message);
      throw e;
    }
  }

  async function pedir(op) {
    setPidiendo(op);
    setError("");
    try {
      const r = await llamar(`api/textos/${pieza.activo_id}/claude`, {
        metodo: "POST",
        cuerpo: { texto, operacion: op, tono, base_version: v },
      });
      setPropuesta({ ...r, texto_base: texto });
    } catch (e) {
      setError(e.message);
    } finally {
      setPidiendo("");
    }
  }

  async function guardar() {
    setGuardando(true);
    setError("");
    await tratar(
      llamar(`api/textos/${pieza.activo_id}/versiones`, { metodo: "POST", cuerpo: { texto, base_version: v } }),
      texto,
    ).then(() => avisar(`Guardado como v${v + 1}`)).catch(() => {});
    setGuardando(false);
  }

  async function aceptar(opcion) {
    await tratar(
      llamar(`api/textos/${pieza.activo_id}/aceptar`, { metodo: "POST", cuerpo: { propuesta: opcion.token } }),
      opcion.texto,
    ).then(() => {
      avisar(`Propuesta guardada como v${v + 1}`);
      setPropuesta(null);
    }).catch(() => {});
  }

  function descartar() {
    llamar(`api/textos/${pieza.activo_id}/descartar`, { metodo: "POST", cuerpo: { operacion: propuesta.operacion } }).catch(() => {});
    setTexto(propuesta.texto_base);
    setPropuesta(null);
  }

  if (propuesta) {
    return (
      <>
        {error && <Alert color="red" mb="sm">{error}</Alert>}
        <Propuesta propuesta={propuesta} pieza={pieza} alAceptar={aceptar} alDescartar={descartar} />
      </>
    );
  }

  const modelos = config.texto.modelo_corregir && config.texto.modelo_corregir !== config.texto.modelo
    ? `${config.texto.modelo}; para corregir, ${config.texto.modelo_corregir}`
    : config.texto.modelo;
  const coste = config.texto.coste_min != null ? `entre ${formatoUsd(config.texto.coste_min)} y ${formatoUsd(config.texto.coste_max)}` : "unos céntimos";

  return (
    <Card className="tarjeta-editor" padding="md">
      <div className="barra-claude">
        <Group justify="space-between" mb="xs" wrap="nowrap">
          <Tooltip label={`Claude escribe una propuesta sobre lo que hay en el editor y tú decides si se queda. Modelo: ${modelos}. Cada propuesta cuesta ${coste}.`}>
            <Group gap={6}><Sparkles size={18} /><Text fw={650}>Mejorar con Claude</Text></Group>
          </Tooltip>
          <Popover width={300} position="bottom-end" shadow="md">
            <Popover.Target>
              <Button size="compact-sm" variant="subtle" leftSection={<SlidersHorizontal size={14} />}>
                {tono ? `Tono: ${tono.length > 22 ? `${tono.slice(0, 22)}…` : tono}` : "Tono de marca"}
              </Button>
            </Popover.Target>
            <Popover.Dropdown>
              <TextInput
                label="Tono de marca (opcional)"
                description="Claude lo tiene en cuenta en todas las propuestas de este texto."
                placeholder="Por ejemplo: cercano, tuteo, sin tecnicismos"
                maxLength={200}
                value={tono}
                onChange={(e) => setTono(e.currentTarget.value)}
              />
            </Popover.Dropdown>
          </Popover>
        </Group>
        <div className="botones-claude">
          {Object.entries(operaciones).map(([op, datos]) => {
            const Icono = ICONO_OPERACION[op] || Sparkles;
            return (
              <Tooltip key={op} label={datos.ayuda}>
                <Button
                  variant="default"
                  leftSection={<Icono size={16} />}
                  loading={pidiendo === op}
                  disabled={Boolean(pidiendo) && pidiendo !== op}
                  onClick={() => pedir(op)}
                >
                  {datos.nombre}
                </Button>
              </Tooltip>
            );
          })}
        </div>
        {pidiendo && <Text size="xs" c="dimmed" mt={6}>Claude está trabajando ({operaciones[pidiendo].nombre.toLowerCase()})...</Text>}
      </div>
      <Textarea
        aria-label={`Texto (v${v})`}
        autosize
        minRows={7}
        maxRows={24}
        maxLength={config.texto.max_caracteres}
        value={texto}
        onChange={(e) => setTexto(e.currentTarget.value)}
        my="sm"
      />
      {error && <Alert color="red" mb="sm">{error}</Alert>}
      <Group justify="space-between" wrap="wrap" gap="xs">
        {cambiado ? (
          <Text size="sm" c="orange.8"><Group gap={6} component="span"><PenLine size={14} />Cambios sin guardar</Group></Text>
        ) : (
          <Text size="sm" c="dimmed">v{v} guardada · escribe en el texto o pide ayuda a Claude</Text>
        )}
        <Group gap="xs">
          {cambiado && <Button variant="subtle" leftSection={<Undo2 size={16} />} onClick={() => setTexto(original)}>Deshacer</Button>}
          <Button leftSection={<Save size={16} />} variant={cambiado ? "filled" : "default"} disabled={!cambiado || !texto.trim()} loading={guardando} onClick={guardar}>
            Guardar como v{v + 1}
          </Button>
        </Group>
      </Group>
    </Card>
  );
}

// --- Historial -----------------------------------------------------------------

function Historial({ pieza, versiones, editable, alGuardar, setConflicto }) {
  const numeros = versiones.map((x) => x.version);
  const actual = pieza.version_actual;
  const aprobada = pieza.version_aprobada && pieza.version_aprobada !== actual ? pieza.version_aprobada : null;
  const [antes, setAntes] = useState(String(aprobada || numeros[1] || numeros[0]));
  const [despues, setDespues] = useState(String(actual));
  const [comparacion, setComparacion] = useState(null);
  const [destino, setDestino] = useState(String(numeros.find((n) => n !== actual) || ""));
  const [revirtiendo, setRevirtiendo] = useState(false);

  useEffect(() => {
    if (versiones.length < 2 || antes === despues) {
      setComparacion(null);
      return;
    }
    llamar(`api/textos/${pieza.activo_id}/comparar?antes=${antes}&despues=${despues}`).then(setComparacion).catch(() => setComparacion(null));
  }, [pieza.activo_id, antes, despues, versiones.length]);

  async function revertir() {
    setRevirtiendo(true);
    try {
      const r = await llamar(`api/textos/${pieza.activo_id}/revertir`, { metodo: "POST", cuerpo: { numero: Number(destino), base_version: actual } });
      avisar(`Recuperada la v${destino} como v${actual + 1}`);
      alGuardar(r);
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 409) setConflicto("");
      else avisar(e.message, "error");
    } finally {
      setRevirtiendo(false);
    }
  }

  const opciones = numeros.map((n) => ({ value: String(n), label: `v${n}` }));
  return (
    <Stack gap="md">
      <Card padding="xs">
        <Table.ScrollContainer minWidth={520}>
          <Table verticalSpacing="xs" highlightOnHover>
            <Table.Thead>
              <Table.Tr><Table.Th>Versión</Table.Th><Table.Th>Origen</Table.Th><Table.Th>Autor</Table.Th><Table.Th>Fecha</Table.Th><Table.Th ta="right">Coste</Table.Th></Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {versiones.map((x) => (
                <Table.Tr key={x.version}>
                  <Table.Td>
                    <Group gap={6} wrap="nowrap">
                      <b>v{x.version}</b>
                      {x.version === actual && <Badge size="xs" color="cielo">actual</Badge>}
                      {x.version === pieza.version_aprobada && <Badge size="xs" color="green">aprobada</Badge>}
                    </Group>
                  </Table.Td>
                  <Table.Td>{x.etiqueta}</Table.Td>
                  <Table.Td>{x.autor_nombre}</Table.Td>
                  <Table.Td>{fechaLocal(x.fecha)}</Table.Td>
                  <Table.Td ta="right">{x.coste_usd ? formatoUsd(x.coste_usd) : "—"}</Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      </Card>

      {versiones.length > 1 && (
        <Card padding="md">
          <Text fw={650} mb="xs">Comparar versiones</Text>
          <Group gap="sm" align="flex-end" mb="sm">
            <NativeSelect label="De" data={opciones} value={antes} onChange={(e) => setAntes(e.currentTarget.value)} w={90} />
            <NativeSelect label="A" data={opciones} value={despues} onChange={(e) => setDespues(e.currentTarget.value)} w={90} />
          </Group>
          {aprobada && <Text size="xs" c="dimmed" mb="xs">Empieza comparando con la v{aprobada}, la última aprobada.</Text>}
          {antes === despues ? (
            <Text size="sm" c="dimmed">Elige dos versiones distintas.</Text>
          ) : comparacion ? (
            <>
              <Paper p="md" bg="gray.0" withBorder><Trozos trozos={comparacion.trozos} /></Paper>
              <Text size="xs" c="dimmed" mt={6}>De v{antes} a v{despues}: {comparacion.cambios.quitadas} palabras quitadas y {comparacion.cambios.anadidas} añadidas.</Text>
            </>
          ) : <Cargando texto="Comparando..." />}
        </Card>
      )}

      {editable && versiones.length > 1 && (
        <Card padding="md">
          <Text fw={650} mb={4}>Recuperar una versión anterior</Text>
          <Text size="sm" c="dimmed" mb="sm">No borra nada: crea la v{actual + 1} con el texto de la versión que elijas.</Text>
          <Group gap="sm" align="flex-end">
            <NativeSelect label="Versión" data={opciones.filter((o) => Number(o.value) !== actual)} value={destino} onChange={(e) => setDestino(e.currentTarget.value)} w={110} />
            <Button variant="default" leftSection={<RotateCcw size={16} />} loading={revirtiendo} onClick={revertir}>Recuperar como v{actual + 1}</Button>
          </Group>
        </Card>
      )}
    </Stack>
  );
}

// --- Texto abierto -------------------------------------------------------------

function TextoAbierto({ id }) {
  const { puede } = useApp();
  const { datos, error, recargar, setDatos } = useDatos(`api/piezas/${id}`);
  const [pestana, setPestana] = useState("texto");
  const [conflicto, setConflicto] = useState(null);

  if (error) {
    return (
      <>
        <Button variant="subtle" leftSection={<ArrowLeft size={16} />} component="a" href="#/textos" mb="md">Volver a la lista</Button>
        <Alert color="red">{error}</Alert>
      </>
    );
  }
  if (!datos) return <Cargando />;

  const p = datos.pieza;
  const editable = puede("editar_texto") && p.estado !== "en_revision";
  const alGuardar = (r) => {
    setConflicto(null);
    setDatos({ ...datos, pieza: r.pieza });
    recargar();
  };
  const conConflicto = (textoUsuario) => {
    setConflicto(textoUsuario);
    recargar();
  };

  return (
    <>
      <Button variant="subtle" leftSection={<ArrowLeft size={16} />} component="a" href="#/textos" mb="sm" px={6}>Volver a la lista</Button>
      <CabeceraPieza pieza={p} titulo={p.titulo} detalle={`v${p.version_actual} · ${fechaLocal(p.actualizado)}`} avisos={datos.avisos || []} alCambiar={recargar} />
      <Grid gutter="lg">
        <Grid.Col span={{ base: 12, md: 7 }}>
          {conflicto !== null && (
            <Alert color="orange" mb="md" icon={<RefreshCcw size={18} />} title="Otra persona ha guardado antes que tú" withCloseButton onClose={() => setConflicto(null)}>
              No he guardado tu cambio para no pisar el suyo. Ahora ves la versión nueva.
              {conflicto && (
                <>
                  {" "}Tu texto sigue aquí para que lo copies:
                  <Paper p="sm" mt="xs" withBorder style={{ whiteSpace: "pre-wrap" }}>{conflicto}</Paper>
                </>
              )}
            </Alert>
          )}
          <Tabs value={pestana} onChange={setPestana}>
            <Tabs.List mb="md">
              <Tabs.Tab value="texto" leftSection={editable ? <PenLine size={16} /> : <FileText size={16} />}>{editable ? "Editar" : "Texto"}</Tabs.Tab>
              <Tabs.Tab value="historial" leftSection={<History size={16} />}>Historial ({datos.versiones.length})</Tabs.Tab>
            </Tabs.List>
            <Tabs.Panel value="texto">
              {editable ? (
                <Editor key={p.activo_id} pieza={p} alGuardar={alGuardar} setConflicto={conConflicto} />
              ) : (
                <Card padding="lg">
                  {p.estado === "en_revision" && <Text size="xs" c="dimmed" mb="xs">En revisión: nadie lo edita hasta que haya una decisión.</Text>}
                  <Text style={{ whiteSpace: "pre-wrap" }}>{p.texto_actual}</Text>
                </Card>
              )}
            </Tabs.Panel>
            <Tabs.Panel value="historial">
              {pestana === "historial" && (
                <Historial key={p.version_actual} pieza={p} versiones={datos.versiones} editable={editable} alGuardar={alGuardar} setConflicto={conConflicto} />
              )}
            </Tabs.Panel>
          </Tabs>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Encargo key={`${p.cliente}|${p.briefing}`} pieza={p} alCambiar={recargar} />
          <Comentarios pieza={p} hilo={datos.comentarios} alCambiar={recargar} />
        </Grid.Col>
      </Grid>
    </>
  );
}

export default function Textos({ abierto }) {
  return abierto ? <TextoAbierto key={abierto} id={abierto} /> : <Lista />;
}
