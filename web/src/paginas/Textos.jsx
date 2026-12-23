// Textos (bloques 2 y 3): la lista de textos y, al abrir uno, el editor con
// Claude a la izquierda y el encargo y los comentarios a la derecha (I29, I31).
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ActionIcon, Alert, Anchor, Badge, Button, Card, Checkbox, Grid, Group, Modal, NativeSelect, Paper, Popover, Stack, Table, Tabs,
  TagsInput, Text, Textarea, TextInput, Title, Tooltip,
} from "@mantine/core";
import {
  ArrowLeft, Check, ChevronDown, FilePlus2, FileText, History, Maximize2, Minimize2, PenLine,
  RefreshCcw, RotateCcw, Save, Search, Send, Shuffle, SlidersHorizontal, SpellCheck, TriangleAlert, Undo2, X,
} from "lucide-react";
import { ErrorApi, llamar } from "../api.js";
import { avisar, Cargando, useApp, useDatos, useListaAlDia } from "../contexto.jsx";
import { Bloque, CampoCliente, UltimoEncargo } from "../componentes/Campos.jsx";
import { BotonFiltros, CabeceraPagina, FilaPieza, FiltroEstados, FiltrosPuestos, SelectorOrden, Trozos } from "../componentes/Pieza.jsx";
import { CabeceraPieza, Comentarios, Encargo, PeticionCambios, ultimaPeticion } from "../componentes/Revision.jsx";
import { ir, olvidarCambiosSinGuardar, useRecordado, useSinGuardar, volverA } from "../ruta.js";
import { coincide, distintos, esUnoDe, fechaLocal, formatoSegundos, formatoUsd, fraseCambios, fraseOrden, nombreCliente, ordenar, ordenPendientes } from "../util.js";

const ICONO_OPERACION = { resumir: Minimize2, expandir: Maximize2, corregir: SpellCheck, variaciones: Shuffle };
const MOSTRAR_OTROS = 6;

// --- Lista ---------------------------------------------------------------------

function NuevoTexto({ abierto, alCerrar }) {
  const { config } = useApp();
  const [campos, setCampos] = useState({ titulo: "", cliente: "", texto: "", marcas: [], encargo: "" });
  const [marcaEscrita, setMarcaEscrita] = useState("");   // en la caja, sin pulsar Intro
  const [error, setError] = useState("");
  const [creando, setCreando] = useState(false);
  const poner = (campo) => (e) => setCampos({ ...campos, [campo]: e?.currentTarget ? e.currentTarget.value : e });
  useSinGuardar("nuevo", Boolean(campos.titulo.trim() || campos.texto.trim() || campos.encargo.trim()));
  const completo = campos.titulo.trim() && campos.cliente.trim() && campos.texto.trim();

  async function crear() {
    setCreando(true);
    setError("");
    try {
      const { pieza } = await llamar("api/textos", { metodo: "POST", cuerpo: { ...campos, marcas: marcaEscrita.trim() ? [...campos.marcas, marcaEscrita.trim()] : campos.marcas } });
      avisar("Texto creado");
      setMarcaEscrita("");
      setCampos({ titulo: "", cliente: "", texto: "", marcas: [], encargo: "" });
      alCerrar();
      olvidarCambiosSinGuardar();
      ir(`#/textos/${pieza.activo_id}`);
    } catch (e) {
      setError(e.message);
    } finally {
      setCreando(false);
    }
  }

  return (
    <Modal opened={abierto} onClose={alCerrar} title="Nuevo texto" size="lg">
      <Stack gap="lg">
        {/* Primero para quién es y qué pidió, como en Generar imagen (I61). */}
        <Bloque titulo="1. Cliente y encargo" ayuda="El encargo hace falta para enviarlo a revisión, pero puedes escribirlo después.">
          <Stack gap="sm">
            <CampoCliente required value={campos.cliente} onChange={poner("cliente")} data-autofocus />
            <UltimoEncargo tipo="texto" cliente={campos.cliente} encargo={campos.encargo} alUsar={poner("encargo")} />
            <Textarea label="Qué pidió el cliente" description={config.revision.ayuda_encargo} autosize minRows={2} maxLength={config.revision.max_encargo} value={campos.encargo} onChange={poner("encargo")} />
          </Stack>
        </Bloque>
        <Bloque titulo="2. Título y texto">
          <Stack gap="sm">
            <TextInput label="Título" placeholder="Por ejemplo: Post de lanzamiento" maxLength={80} required value={campos.titulo} onChange={poner("titulo")} />
            <Textarea label="Texto" placeholder="Pega o escribe el borrador" autosize minRows={5} maxRows={14} maxLength={config.texto.max_caracteres} required value={campos.texto} onChange={poner("texto")} />
            <TagsInput
              label="Marcas y nombres que no se pueden perder"
              description="Si una propuesta de Claude los quita, te aviso. El cliente ya se comprueba solo."
              placeholder={campos.marcas.length ? "Añade otro" : "Escribe y pulsa Intro"}
              maxTags={20}
              value={campos.marcas}
              searchValue={marcaEscrita}
              onSearchChange={setMarcaEscrita}
              onChange={poner("marcas")}
            />
          </Stack>
        </Bloque>
        {error && <Alert color="red">{error}</Alert>}
        <Group justify="flex-end">
          <Button variant="subtle" onClick={alCerrar}>Cancelar</Button>
          <Button leftSection={<FilePlus2 size={16} />} disabled={!completo} loading={creando} onMouseDown={(e) => e.preventDefault()} onClick={crear}>Crear texto</Button>
        </Group>
      </Stack>
    </Modal>
  );
}

function Lista({ nuevo = false }) {
  const { puede } = useApp();
  const { datos, error, recargar } = useDatos("api/piezas");
  useListaAlDia(datos?.piezas, recargar);
  const [busqueda, setBusqueda] = useRecordado("textos.busqueda", "");
  const [estados, setEstados] = useRecordado("textos.estados", []);
  const [clientes, setClientes] = useRecordado("textos.clientes", []);
  const [autores, setAutores] = useRecordado("textos.autores", []);
  const [orden, setOrden] = useRecordado("textos.orden", "recomendado");
  const [verTodos, setVerTodos] = useState(false);
  const [creando, setCreando] = useState(nuevo && puede("editar_texto"));   // #/textos/nuevo, desde Inicio

  const lista = useMemo(() => (datos ? datos.piezas.filter((p) => p.tipo === "texto") : []), [datos]);
  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const sinEstado = lista.filter(
    (t) =>
      coincide(busqueda, t.titulo, t.cliente, t.texto_actual) &&
      (!clientes.length || esUnoDe(nombreCliente(t), clientes)) &&
      (!autores.length || autores.includes(t.autor_nombre)),
  );
  const filtrados = sinEstado.filter((t) => !estados.length || estados.includes(t.estado));
  const campos = [
    { titulo: "Cliente", opciones: distintos(lista.map(nombreCliente)), valor: clientes, alCambiar: setClientes },
    { titulo: "Autor", opciones: distintos(lista.map((t) => t.autor_nombre)), valor: autores, alCambiar: setAutores },
  ];
  const quitarTodo = () => { setBusqueda(""); setEstados([]); setClientes([]); setAutores([]); };
  // Quien no escribe ni aprueba textos (el diseñador) nunca tendrá aquí pendientes: ve
  // la lista sin grupos y por fecha, como en la Galería (I60).
  const conPendientes = puede("editar_texto") || puede("aprobar");
  const pendientes = conPendientes ? ordenar(filtrados.filter((t) => t.me_toca), orden, ordenPendientes) : [];
  const prioridad = { rechazado: 0, en_revision: 1, borrador: 2, aprobado: 3 };
  const porEstado = (textos) => [...textos].sort(
    (a, b) => (conPendientes ? prioridad[a.estado] - prioridad[b.estado] : 0) || (b.actualizado || "").localeCompare(a.actualizado || ""),
  );
  const otros = ordenar(filtrados.filter((t) => !conPendientes || !t.me_toca), orden, porEstado);
  const frase = orden === "recomendado" ? fraseOrden(pendientes) : "";
  let subtitulo = "";
  if (conPendientes) subtitulo = ", primero los que esperan algo de ti";
  else if (orden === "recomendado") subtitulo = ", del más reciente al más antiguo";
  const visibles = verTodos ? otros : otros.slice(0, MOSTRAR_OTROS);
  const cuantos = `${lista.length} ${lista.length === 1 ? "texto" : "textos"}`;

  return (
    <>
      <CabeceraPagina titulo="Textos" subtitulo={`${cuantos}${subtitulo}.`}>
        {puede("editar_texto") && <Button leftSection={<FilePlus2 size={18} />} onClick={() => setCreando(true)}>Nuevo texto</Button>}
      </CabeceraPagina>
      <NuevoTexto abierto={creando} alCerrar={() => setCreando(false)} />

      {!lista.length ? (
        <Card className="lienzo"><Text size="sm" c="dimmed">Todavía no hay textos.{puede("editar_texto") ? " Crea el primero con Nuevo texto." : ""}</Text></Card>
      ) : (
        <>
          <Group mb="md" gap="sm" wrap="wrap">
            <TextInput leftSection={<Search size={16} />} placeholder="Buscar por título, cliente o texto" value={busqueda} onChange={(e) => setBusqueda(e.currentTarget.value)} w={300} />
            <FiltroEstados piezas={lista} filtradas={sinEstado} valor={estados} alCambiar={setEstados} />
            <SelectorOrden valor={orden} alCambiar={setOrden} ml="auto" />
            <BotonFiltros campos={campos} />
          </Group>
          <FiltrosPuestos campos={campos} />
          {!filtrados.length ? (
            <Alert color="gray">Ningún texto cumple los filtros. <Anchor component="button" type="button" size="sm" onClick={quitarTodo}>Quitar la búsqueda y los filtros</Anchor></Alert>
          ) : (
            <>
              {conPendientes ? (
                <>
                  <Title order={2} mb={frase ? 2 : "xs"}>Esperan algo de ti <Text span c="dimmed" fw={400} inherit>({pendientes.length})</Text></Title>
                  {frase && <Text size="sm" c="dimmed" mb="xs">{frase}</Text>}
                  {pendientes.length ? (
                    <div className="lista">{pendientes.map((t) => <FilaPieza key={t.activo_id} pieza={t} conTexto orden={orden} />)}</div>
                  ) : (
                    <Text size="sm" c="dimmed">{lista.some((t) => t.me_toca) ? "Ningún pendiente cumple los filtros." : "No tienes nada pendiente."}</Text>
                  )}
                  <Title order={2} mb="xs" mt="xl">Resto de textos <Text span c="dimmed" fw={400} inherit>({otros.length})</Text></Title>
                </>
              ) : filtrados.length !== lista.length && (
                <Text size="sm" c="dimmed" mb="sm">{filtrados.length} de {cuantos}</Text>
              )}
              {otros.length ? (
                <div className="lista">{visibles.map((t) => <FilaPieza key={t.activo_id} pieza={t} conTexto orden={orden} />)}</div>
              ) : (
                <Text c="dimmed" size="sm">No hay más textos.</Text>
              )}
              {otros.length > visibles.length && (
                <Button variant="subtle" mt="xs" size="compact-sm" leftSection={<ChevronDown size={16} />} onClick={() => setVerTodos(true)}>
                  Ver {otros.length - visibles.length} más
                </Button>
              )}
            </>
          )}
        </>
      )}
    </>
  );
}

// --- Editor con Claude ----------------------------------------------------------

function Propuesta({ propuesta, alAceptar, alDescartar }) {
  const [elegida, setElegida] = useState("0");
  const [ocupado, setOcupado] = useState("");
  const opcion = propuesta.opciones[Number(elegida)];

  async function aceptar() {
    setOcupado("aceptar");
    try {
      await alAceptar(opcion);
    } finally {
      setOcupado("");
    }
  }

  return (
    <Card className="tarjeta-propuesta" padding="md">
      <Group justify="space-between" mb="sm" wrap="wrap">
        <Text fw={600}>Propuesta de Claude</Text>
        <Text size="xs" c="dimmed">{propuesta.modelo} · {formatoUsd(propuesta.coste_usd)} · {formatoSegundos(propuesta.segundos)}</Text>
      </Group>
      {propuesta.opciones.length > 1 && (
        <Tabs value={elegida} onChange={setElegida} mb="sm" variant="pills">
          <Tabs.List>
            {propuesta.opciones.map((o, i) => <Tabs.Tab key={i} value={String(i)}>{o.enfoque || `Opción ${i + 1}`}</Tabs.Tab>)}
          </Tabs.List>
        </Tabs>
      )}
      <Paper p="md" bg="gray.0">
        <Trozos trozos={opcion.trozos} />
      </Paper>
      <Text size="xs" c="dimmed" mt={6}>
        En rojo tachado, lo que quita; en verde, lo que añade. {fraseCambios(opcion.cambios)}.
      </Text>
      {opcion.avisos.length ? (
        opcion.avisos.map((a) => <Alert key={a} mt="sm" color="yellow" icon={<TriangleAlert size={18} />}>{a}</Alert>)
      ) : (
        <Text size="sm" c="green.9" mt="sm">Se conservan las cifras, fechas y marcas.</Text>
      )}
      <Group mt="md" gap="xs" justify="flex-end">
        <Button variant="default" leftSection={<X size={16} />} disabled={Boolean(ocupado)} onClick={alDescartar}>Descartar</Button>
        <Button leftSection={<Check size={16} />} loading={ocupado === "aceptar"} onClick={aceptar}>Aceptar la propuesta</Button>
      </Group>
    </Card>
  );
}

function Editor({ pieza, avisos = [], alGuardar, setConflicto, peticion = null, alCambiarAjustes, alCambiarBorrador, alPerder, acciones }) {
  const { config, refrescarPendientes } = useApp();
  // Con cambios pedidos, el botón principal guarda, resuelve la petición y reenvía (I42).
  const devuelta = pieza.estado === "rechazado";
  const puedeResolver = Boolean(peticion && !peticion.comentario.resuelto && peticion.comentario.puede_resolver);
  const [resolverAlEnviar, setResolverAlEnviar] = useState(true);
  const v = pieza.version_actual;
  const original = pieza.texto_actual;
  const [texto, setTexto] = useState(original);
  // Tono y nombres protegidos: se guardan con el texto (I49). borradorAjustes es lo
  // que se está cambiando; null si no hay nada por guardar.
  const [borradorAjustes, setBorradorAjustes] = useState(null);
  const [nombreEscrito, setNombreEscrito] = useState("");   // en la caja, sin pulsar Intro
  const [ajustesAbiertos, setAjustesAbiertos] = useState(false);
  const [guardandoAjustes, setGuardandoAjustes] = useState(false);
  const { tono, marcas } = borradorAjustes || { tono: pieza.tono || "", marcas: pieza.marcas || [] };
  const marcasPorGuardar = nombreEscrito.trim() ? [...new Set([...marcas, nombreEscrito.trim().slice(0, 60)])] : marcas;
  const ajustesCambiados = Boolean(borradorAjustes || nombreEscrito.trim()) && (tono !== (pieza.tono || "") || marcasPorGuardar.join("\n") !== (pieza.marcas || []).join("\n"));
  const [pidiendo, setPidiendo] = useState("");
  const [propuesta, setPropuesta] = useState(null);
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);
  const cambiado = texto.trim() !== original.trim();
  const operaciones = config.texto.operaciones;

  // Si llega una versión nueva, el editor la muestra. Si es de otra persona y aquí
  // había algo sin guardar, se aparta en el aviso de conflicto en vez de perderse (I46).
  const base = useRef({ original, v });
  const guardadoAqui = useRef(null);   // lo último que se ha guardado desde este editor
  useEffect(() => {
    const anterior = base.current;
    base.current = { original, v };
    if (anterior.original === original && anterior.v === v) return;
    const mio = guardadoAqui.current !== null && guardadoAqui.current.texto.trim() === original.trim();
    const enviado = guardadoAqui.current?.enviado;
    guardadoAqui.current = null;
    // Si se ha seguido escribiendo mientras se guardaba, eso se queda en el editor.
    if (mio && texto !== enviado) return;
    if (!mio && texto.trim() !== anterior.original.trim() && texto.trim() !== original.trim()) alPerder(texto);
    setTexto(original);
    // Solo al cambiar la versión: "texto" es lo que había escrito en ese momento.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [original, v]);

  // La cabecera de la pieza necesita saber si hay algo sin guardar para no enviar
  // a revisión la versión anterior.
  const pendiente = propuesta ? "propuesta" : cambiado && texto.trim() ? "texto" : "";
  useEffect(() => {
    alCambiarBorrador(pendiente, cambiado ? texto : "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pendiente, texto, cambiado]);

  // Avisar antes de salir si hay algo que se perdería: texto sin guardar o
  // una propuesta de Claude sin aceptar (que ya se ha pagado).
  useSinGuardar("editor", cambiado || Boolean(propuesta));
  useSinGuardar("ajustes", ajustesCambiados);

  // Copia del texto sin guardar en el navegador (I33): si la sesión caduca a
  // mitad de trabajo, al volver a entrar se recupera.
  const claveBorrador = `ventolera_borrador_${pieza.activo_id}`;
  const [recuperado, setRecuperado] = useState(null);
  useEffect(() => {
    const guardado = JSON.parse(sessionStorage.getItem(claveBorrador) || "null");
    if (guardado && guardado.texto.trim() !== original.trim()) {
      setRecuperado(guardado);
      if (guardado.version === v) setTexto(guardado.texto);
    }
    // Solo al abrir el texto.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (cambiado) sessionStorage.setItem(claveBorrador, JSON.stringify({ texto, version: v }));
    else sessionStorage.removeItem(claveBorrador);
  }, [texto, cambiado, v, claveBorrador]);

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

  async function guardarAjustes() {
    const r = await llamar(`api/textos/${pieza.activo_id}/ajustes`, { metodo: "PUT", cuerpo: { tono, marcas: marcasPorGuardar } });
    alCambiarAjustes({ tono: r.pieza.tono, marcas: r.pieza.marcas });
    setBorradorAjustes(null);
    setNombreEscrito("");
  }

  async function pulsarGuardarAjustes() {
    setGuardandoAjustes(true);
    setError("");
    try {
      await guardarAjustes();
      setAjustesAbiertos(false);
      avisar("Tono y nombres guardados");
    } catch (e) {
      setAjustesAbiertos(false);
      setError(e.message);
    } finally {
      setGuardandoAjustes(false);
    }
  }

  async function pedir(op) {
    setPidiendo(op);
    setError("");
    try {
      if (ajustesCambiados) await guardarAjustes();   // Claude y sus avisos usan lo último escrito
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
    guardadoAqui.current = { texto, enviado: texto };
    await tratar(
      llamar(`api/textos/${pieza.activo_id}/versiones`, { metodo: "POST", cuerpo: { texto, base_version: v } }),
      texto,
    ).then(() => avisar("Cambios guardados")).catch(() => { guardadoAqui.current = null; });
    setGuardando(false);
  }

  async function guardarYReenviar() {
    setGuardando(true);
    setError("");
    let guardada = null;
    guardadoAqui.current = { texto, enviado: texto };
    try {
      guardada = await llamar(`api/textos/${pieza.activo_id}/versiones`, { metodo: "POST", cuerpo: { texto, base_version: v } });
    } catch (e) {
      guardadoAqui.current = null;
      if (e instanceof ErrorApi && e.estado === 409) setConflicto(texto);
      else setError(e.message);
      setGuardando(false);
      return;
    }
    // La versión ya está guardada: si algo de lo siguiente falla, se dice qué falta.
    try {
      if (!devuelta) {
        // Lo recién escrito aún no ha pasado por los avisos de R5: si sale uno nuevo,
        // se queda guardado y se enseña antes de enviar.
        const ficha = await llamar(`api/piezas/${pieza.activo_id}`);
        if ((ficha.avisos || []).some((a) => !avisos.includes(a))) {
          avisar("Cambios guardados. Revisa el aviso de arriba antes de enviarlo");
          alGuardar(guardada);
          setGuardando(false);
          return;
        }
      }
      const nueva = guardada.pieza;
      await llamar(`api/piezas/${pieza.activo_id}/estado`, {
        metodo: "POST",
        cuerpo: { accion: "enviar", comentario: "", estado: nueva.estado, version: nueva.version_actual ?? null },
      });
      avisar("Cambios guardados y texto enviado a revisión");
      // La petición se resuelve después de enviar: si la moderación para el texto,
      // sigue a la vista (I56).
      if (devuelta && puedeResolver && resolverAlEnviar) {
        await llamar(`api/piezas/${pieza.activo_id}/comentarios/resolver`, { metodo: "POST", cuerpo: { fecha_id: peticion.comentario.fecha_id, resuelto: true } })
          .catch(() => avisar("El texto se ha enviado, pero la petición de cambios no se ha marcado como resuelta", "error"));
      }
    } catch (e) {
      // Se queda en pantalla, no en un aviso de 4 segundos: explica qué hay que cambiar.
      setError(`Los cambios se han guardado. ${e.message}`);
    }
    alGuardar(guardada);
    refrescarPendientes();
    setGuardando(false);
  }

  acciones.current = guardarYReenviar;

  async function aceptar(opcion) {
    guardadoAqui.current = { texto: opcion.texto, enviado: texto };
    await tratar(
      llamar(`api/textos/${pieza.activo_id}/aceptar`, { metodo: "POST", cuerpo: { propuesta: opcion.token } }),
      opcion.texto,
    ).then(() => {
      avisar("Propuesta aceptada y guardada");
      setPropuesta(null);
    }).catch(() => { guardadoAqui.current = null; });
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
        <Propuesta propuesta={propuesta} alAceptar={aceptar} alDescartar={descartar} />
      </>
    );
  }

  const modelos = config.texto.modelo_corregir && config.texto.modelo_corregir !== config.texto.modelo
    ? `${config.texto.modelo}; para corregir, ${config.texto.modelo_corregir}`
    : config.texto.modelo;
  const coste = config.texto.coste_min != null ? `entre ${formatoUsd(config.texto.coste_min)} y ${formatoUsd(config.texto.coste_max)}` : "unos céntimos";

  const avisoRecuperado = recuperado && (
    <Alert color="cielo" mb="sm" withCloseButton onClose={() => setRecuperado(null)} title="Hemos recuperado tu texto sin guardar">
      {recuperado.version === v ? (
        <>Lo escribiste sobre esta misma versión y ya está en el editor. Guárdalo o pulsa Deshacer para volver a la v{v}.</>
      ) : (
        <>
          Lo escribiste sobre la v{recuperado.version}, pero ahora hay una v{v}. Cópialo si lo necesitas:
          <Paper p="sm" mt="xs" withBorder style={{ whiteSpace: "pre-wrap" }}>{recuperado.texto}</Paper>
        </>
      )}
    </Alert>
  );

  return (
    <>
    {avisoRecuperado}
    <Card className="tarjeta-editor" padding="md">
      <div className="barra-claude">
        <Group justify="space-between" mb="xs" wrap="nowrap">
          <Tooltip label={`Claude escribe una propuesta sobre lo que hay en el editor y tú decides si se queda. Modelo: ${modelos}. Cada propuesta cuesta ${coste}.`}>
            <Text fw={600} size="sm">Mejorar con Claude</Text>
          </Tooltip>
          <Popover width={340} position="bottom-end" shadow="md" opened={ajustesAbiertos} onChange={setAjustesAbiertos} trapFocus>
            <Popover.Target>
              <Button size="compact-sm" variant="subtle" leftSection={<SlidersHorizontal size={14} />} onClick={() => setAjustesAbiertos((a) => !a)}>
                {ajustesCambiados ? "Tono y nombres (sin guardar)" : tono ? `Tono: ${tono.length > 22 ? `${tono.slice(0, 22)}…` : tono}` : "Tono y nombres"}
              </Button>
            </Popover.Target>
            <Popover.Dropdown>
              <TextInput
                label="Tono de marca (opcional)"
                description="Claude lo tiene en cuenta en todas las propuestas de este texto. El encargo del cliente no lo lee: si pide un tono, escríbelo aquí."
                placeholder="Por ejemplo: cercano y de tú"
                maxLength={200}
                value={tono}
                onChange={(e) => setBorradorAjustes({ tono: e.currentTarget.value, marcas })}
              />
              <TagsInput
                label="Marcas y nombres que no se pueden perder"
                description="Si una propuesta los quita, te aviso. El cliente ya se comprueba solo."
                placeholder={marcas.length ? "Añade otro" : "Escribe y pulsa Intro"}
                maxTags={20}
                mt="sm"
                value={marcas}
                searchValue={nombreEscrito}
                onSearchChange={setNombreEscrito}
                onChange={(m) => setBorradorAjustes({ tono, marcas: m.map((x) => x.slice(0, 60)) })}
              />
              <Group justify="flex-end" mt="sm">
                {/* Sin preventDefault, la caja pierde el foco al pulsar, la etiqueta nueva mueve el botón y el clic se pierde. */}
                <Button size="xs" disabled={!ajustesCambiados} loading={guardandoAjustes} onMouseDown={(e) => e.preventDefault()} onClick={pulsarGuardarAjustes}>Guardar</Button>
              </Group>
            </Popover.Dropdown>
          </Popover>
        </Group>
        <div className="botones-claude">
          {Object.entries(operaciones).map(([op, datos]) => {
            const Icono = ICONO_OPERACION[op] || PenLine;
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
      <Group justify="space-between" wrap="nowrap" gap="xs">
        {cambiado ? (
          <Text size="sm" c="orange.9" style={{ whiteSpace: "nowrap" }}><Group gap={6} component="span" wrap="nowrap"><PenLine size={14} />{devuelta ? "Sin guardar" : "Cambios sin guardar"}</Group></Text>
        ) : (
          <Text size="sm" c="dimmed">{devuelta ? `Todo guardado · corrige el texto para reenviarlo` : `Todo guardado · escribe en el texto o pide ayuda a Claude`}</Text>
        )}
        {devuelta ? (
          <Group gap="xs" wrap="nowrap">
            {cambiado && (
              <Tooltip label="Deshacer los cambios">
                <ActionIcon variant="subtle" color="gray" size="lg" aria-label="Deshacer" onClick={() => setTexto(original)}><Undo2 size={16} /></ActionIcon>
              </Tooltip>
            )}
            <Button variant="default" disabled={!cambiado || !texto.trim()} loading={guardando} onClick={guardar}>Solo guardar</Button>
            <Button leftSection={<Send size={16} />} disabled={!cambiado || !texto.trim()} loading={guardando} onClick={guardarYReenviar}>
              Guardar y reenviar a revisión
            </Button>
          </Group>
        ) : (
          <Group gap="xs" wrap="nowrap">
            {cambiado && <Button variant="subtle" leftSection={<Undo2 size={16} />} onClick={() => setTexto(original)}>Deshacer</Button>}
            <Button leftSection={<Save size={16} />} variant={cambiado ? "filled" : "default"} disabled={!cambiado || !texto.trim()} loading={guardando} onClick={guardar}>
              Guardar cambios
            </Button>
          </Group>
        )}
      </Group>
      {devuelta && puedeResolver && (
        <Group justify="flex-end" mt="xs">
          <Checkbox size="xs" checked={resolverAlEnviar} onChange={(e) => setResolverAlEnviar(e.currentTarget.checked)} label="Marcar la petición de cambios como resuelta" />
        </Group>
      )}
    </Card>
    </>
  );
}

// --- Historial -----------------------------------------------------------------

function Historial({ pieza, versiones, editable, sinGuardar, alGuardar, setConflicto }) {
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
      avisar(`Recuperado el texto de la v${destino}`);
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
          <Text fw={600} mb="xs">Comparar versiones</Text>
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
              <Text size="xs" c="dimmed" mt={6}>De v{antes} a v{despues}: {fraseCambios(comparacion.cambios)}.</Text>
            </>
          ) : <Cargando texto="Comparando..." />}
        </Card>
      )}

      {editable && versiones.length > 1 && (
        <Card padding="md">
          <Text fw={600} mb={4}>Recuperar una versión anterior</Text>
          <Text size="sm" c="dimmed" mb="sm">No borra nada: crea la v{actual + 1} con el texto de la versión que elijas.</Text>
          <Group gap="sm" align="flex-end">
            <NativeSelect label="Versión" data={opciones.filter((o) => Number(o.value) !== actual)} value={destino} onChange={(e) => setDestino(e.currentTarget.value)} w={110} />
            <Button variant="default" leftSection={<RotateCcw size={16} />} disabled={Boolean(sinGuardar)} loading={revirtiendo} onClick={revertir}>Recuperar este texto</Button>
          </Group>
          {sinGuardar && <Text size="xs" c="orange.9" mt="xs">Tienes cambios sin guardar en Editar: guárdalos o deshazlos antes.</Text>}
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
  const [sinGuardar, setSinGuardar] = useState("");
  const [nota, setNota] = useState("");   // caja de comentarios, compartida con la petición de cambios
  const acciones = useRef(null);      // guardar y enviar, lo pone el editor
  const borrador = useRef("");        // lo escrito y no guardado
  const alPerder = (textoUsuario) => setConflicto((c) => (!c || c === textoUsuario ? textoUsuario : `${c}\n\n${textoUsuario}`));

  // Otra persona ha enviado el texto a revisión mientras se escribía: el editor
  // desaparece, pero lo escrito se conserva en el aviso (I46).
  const editable = Boolean(datos) && puede("editar_texto") && datos.pieza.estado !== "en_revision";
  useEffect(() => {
    if (!datos || editable) return;
    if (borrador.current) alPerder(borrador.current);
    borrador.current = "";
    setSinGuardar("");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editable]);

  // Se vuelve a la página desde la que se abrió (I49).
  const vuelta = volverA("#/textos");
  const textoVuelta = vuelta === "#/" || vuelta === "#/inicio" ? "Volver a Inicio" : vuelta === "#/tablero" ? "Volver al Tablero" : vuelta === "#/textos" ? "Volver a la lista" : "Volver";

  if (error) {
    return (
      <>
        <Button variant="subtle" leftSection={<ArrowLeft size={16} />} component="a" href={vuelta} mb="md">{textoVuelta}</Button>
        <Alert color="red">{error}</Alert>
      </>
    );
  }
  if (!datos) return <Cargando />;

  const p = datos.pieza;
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
      <Button variant="subtle" leftSection={<ArrowLeft size={16} />} component="a" href={vuelta} mb="sm" px={6}>{textoVuelta}</Button>
      <CabeceraPieza nota={nota} setNota={setNota} pieza={p} hilo={datos.comentarios} titulo={p.titulo} detalle={`versión ${p.version_actual} · ${fechaLocal(p.actualizado)}`} avisos={datos.avisos || []} alCambiar={recargar} alBorrar={() => ir(vuelta)} sinGuardar={sinGuardar} guardarYEnviar={() => acciones.current()} />
      <Grid gutter="lg">
        <Grid.Col span={{ base: 12, md: 7 }}>
          {conflicto !== null && (
            <Alert color="orange" mb="md" icon={<RefreshCcw size={18} />} title={editable ? "Otra persona ha guardado antes que tú" : "Este texto ha pasado a revisión mientras escribías"} withCloseButton onClose={() => setConflicto(null)}>
              {editable ? "No he guardado tu cambio para no pisar el suyo. Ahora ves la versión nueva." : "Tu cambio no se ha guardado. Para editarlo hay que retirarlo de revisión."}
              {conflicto && (
                <>
                  {" "}Tu texto sigue aquí para que lo copies:
                  <Paper p="sm" mt="xs" withBorder style={{ whiteSpace: "pre-wrap" }}>{conflicto}</Paper>
                </>
              )}
            </Alert>
          )}
          <PeticionCambios pieza={p} hilo={datos.comentarios} alCambiar={recargar} />
          {editable && p.estado === "aprobado" && (
            <Alert color="yellow" mb="md" icon={<TriangleAlert size={18} />}>Este texto está aprobado. Si guardas una versión nueva, deja de estarlo: no se podrá descargar hasta que se revise otra vez.</Alert>
          )}
          <Tabs value={pestana} onChange={setPestana}>
            <Tabs.List mb="md">
              <Tabs.Tab value="texto" leftSection={editable ? <PenLine size={16} /> : <FileText size={16} />}>{editable ? "Editar" : "Texto"}</Tabs.Tab>
              <Tabs.Tab value="historial" leftSection={<History size={16} />}>Historial ({datos.versiones.length})</Tabs.Tab>
            </Tabs.List>
            <Tabs.Panel value="texto">
              {editable ? (
                <Editor key={p.activo_id} pieza={p} avisos={datos.avisos} alPerder={alPerder} alCambiarAjustes={(cambio) => setDatos((d) => ({ ...d, pieza: { ...d.pieza, ...cambio } }))} acciones={acciones} alCambiarBorrador={(tipo, texto) => { setSinGuardar(tipo); borrador.current = texto; }} alGuardar={alGuardar} setConflicto={conConflicto} peticion={ultimaPeticion(datos.comentarios)} />
              ) : (
                <Card padding="lg">
                  {p.estado === "en_revision" && <Text size="xs" c="dimmed" mb="xs">En revisión: nadie lo edita hasta que haya una decisión.</Text>}
                  <Text style={{ whiteSpace: "pre-wrap" }}>{p.texto_actual}</Text>
                </Card>
              )}
            </Tabs.Panel>
            <Tabs.Panel value="historial">
              {pestana === "historial" && (
                <Historial key={p.version_actual} pieza={p} versiones={datos.versiones} editable={editable} sinGuardar={sinGuardar} alGuardar={alGuardar} setConflicto={conConflicto} />
              )}
            </Tabs.Panel>
          </Tabs>
        </Grid.Col>
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Encargo key={`${p.cliente}|${p.briefing}`} pieza={p} sinGuardar={sinGuardar} alCambiar={recargar} />
          <Comentarios nota={nota} setNota={setNota} pieza={p} hilo={datos.comentarios} alCambiar={recargar} />
        </Grid.Col>
      </Grid>
    </>
  );
}

export default function Textos({ abierto }) {
  if (abierto === "nuevo") return <Lista nuevo />;
  return abierto ? <TextoAbierto key={abierto} id={abierto} /> : <Lista />;
}
