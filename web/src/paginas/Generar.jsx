import { useEffect, useState, useRef, useSyncExternalStore } from "react";
import { Accordion, Alert, Anchor, Badge, Checkbox, Button, Card, Chip, Code, Grid, Group, Image, Modal, NumberInput, Paper, Progress, SimpleGrid, Slider, Stack, Text, Textarea, TextInput, Tooltip } from "@mantine/core";
import { Dropzone } from "@mantine/dropzone";
import { ArrowLeft, Download, Eraser, FlaskConical, ImagePlus, Palette, Pin, PinOff, RefreshCw, Send, Settings2, TriangleAlert, Undo2, X } from "lucide-react";
import { llamar } from "../api.js";
import { avisar, useApp } from "../contexto.jsx";
import { CampoCliente, UltimoEncargo } from "../componentes/Campos.jsx";
import { AmpliarImagen, CabeceraPagina, EstadoBadge } from "../componentes/Pieza.jsx";
import { BotonBorrar, descargarParaPublicar, ultimaPeticion } from "../componentes/Revision.jsx";
import { useSinGuardar } from "../ruta.js";
import { formatoSegundos, formatoUsd, tituloCorto } from "../util.js";

// Los seis formatos que más usa la agencia (I12).
// Rectángulo pequeño con la proporción del formato, para verla sin leer los números.
function Forma({ aspecto }) {
  const [an, al] = aspecto.split(":").map(Number);
  const lado = 14;
  const ancho = an >= al ? lado : Math.round((lado * an) / al);
  const alto = al >= an ? lado : Math.round((lado * al) / an);
  return <span className="forma" style={{ width: ancho, height: alto }} aria-hidden="true" />;
}

// Mientras se genera: el hueco de la imagen, con su proporción, y las líneas de
// viento del logotipo dibujándose. No hay porcentaje porque Bedrock no lo da (I50).
function Generando({ aspecto, inicio, servicio }) {
  const [an, al] = (aspecto || "1:1").split(":").map(Number);
  return (
    <Stack align="center" gap="sm">
      <div className="generando" style={{ aspectRatio: `${an} / ${al}`, "--proporcion": an / al }}>
        <svg viewBox="0 0 38 34" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden="true">
          <path pathLength="1" d="M4 13h17a5 5 0 1 0-5-5" />
          <path pathLength="1" d="M4 21h25a5 5 0 1 1-5 5" />
          <path pathLength="1" d="M4 29h10" />
        </svg>
      </div>
      <Text fw={600} role="status">Generando la imagen...</Text>
      <Text size="sm" c="dimmed" ta="center">Enviada a Amazon Bedrock ({servicio}). Suele tardar entre 10 y 45 segundos.</Text>
      <Cronometro inicio={inicio} />
    </Stack>
  );
}

const FORMATOS = { "1:1": "Post 1:1", "4:5": "Feed 4:5", "9:16": "Stories 9:16", "16:9": "Banner 16:9", "2:3": "Cartel 2:3", "21:9": "Web 21:9" };

// Cada ejemplo rellena también el estilo y el formato que le van (I59).
const EJEMPLOS = {
  Producto: { descripcion: "Botella de horchata artesanal sobre una mesa de madera clara, luz de mañana, fondo de huerta desenfocado", estilo: "realismo", aspecto: "1:1" },
  Lifestyle: { descripcion: "Grupo de amigos brindando con horchata en una terraza junto al mar al atardecer, ambiente de verano", estilo: "realismo", aspecto: "1:1" },
  Cartel: { descripcion: "Ilustración para un festival de música en la playa, palmeras, sol grande y colores cálidos", estilo: "plano", aspecto: "2:3" },
};

const FRASE_ESTADO = {
  borrador: "Guardada en la galería.",
  en_revision: "Enviada: ahora le toca al aprobador.",
  aprobado: "Aprobada: lista para publicar.",
  rechazado: "Te han pedido cambios: míralos en la galería.",
};

function leerBase64(archivo) {
  return new Promise((resolver, fallar) => {
    const lector = new FileReader();
    lector.onload = () => resolver(String(lector.result).split(",")[1]);
    lector.onerror = fallar;
    lector.readAsDataURL(archivo);
  });
}

// Resultado de Generar por persona e imagen que se rehace. Vive fuera del componente
// para que siga ahí al ir a otra página y volver, también si la imagen llega
// mientras tanto (I49). Se borra al recargar.
const VACIO = { ultima: null, cuerpo: null, archivo: null, historial: [], generando: 0, error: "", bloqueo: false };
const resultados = new Map();
const oyentes = new Set();
function suscribir(f) {
  oyentes.add(f);
  return () => oyentes.delete(f);
}
function useResultado(clave) {
  const r = useSyncExternalStore(suscribir, () => resultados.get(clave) || VACIO);
  const poner = (cambio) => {
    const antes = resultados.get(clave) || VACIO;
    resultados.set(clave, { ...antes, ...(typeof cambio === "function" ? cambio(antes) : cambio) });
    oyentes.forEach((f) => f());
  };
  return [r, poner];
}

function Cronometro({ inicio }) {
  const pasados = () => Math.floor((Date.now() - inicio) / 1000);
  const [s, setS] = useState(pasados);
  useEffect(() => {
    const t = setInterval(() => setS(pasados()), 1000);
    return () => clearInterval(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [inicio]);
  return <Text size="sm" c="dimmed">{s} s</Text>;
}

// desde: id de una imagen con cambios pedidos que se quiere rehacer (#/generar/<id>).
export default function Generar({ desde = null }) {
  const { config, usuario, refrescarPendientes } = useApp();
  const cfg = config.imagen;
  // El formulario se conserva en la pestaña al cambiar de página (I46). Cada imagen
  // que se rehace tiene el suyo, para que su cliente no pase a una imagen nueva (I51).
  const clave = `ventolera_generar_${usuario.usuario}${desde ? `_${desde}` : ""}`;
  const [guardado] = useState(() => JSON.parse(sessionStorage.getItem(clave) || "null"));
  const [origen, setOrigen] = useState(null);   // la imagen que se rehace y lo que pidieron
  const [errorOrigen, setErrorOrigen] = useState("");
  const enBlanco = {
    descripcion: "", estilo: cfg.estilo_defecto, aspecto: "1:1", cliente: "", encargo: "", semilla: 0, negativo: "", fidelidad: cfg.fidelidad_defecto,
    diversidad: true,
  };
  const [form, setForm] = useState({ ...enBlanco, ...guardado?.form });
  const [referencia, setReferencia] = useState(null);
  const [cuota, setCuota] = useState(null);
  // generando: hora de inicio (o 0); cuerpo: la petición que generó la última;
  // bloqueo: 422, la ha parado la moderación.
  const [{ ultima, cuerpo: cuerpoUltima, archivo: archivoUltima, historial, generando, aspecto, conReferencia, error, bloqueo }, ponerResultado] = useResultado(`${usuario.usuario}/${desde || ""}`);
  const [completar, setCompletar] = useState(false);
  const [ampliada, setAmpliada] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [previo, setPrevio] = useState(null);   // lo que había antes de "Empezar de cero"
  const zonaResultado = useRef(null);

  useEffect(() => {
    llamar("api/imagenes/cuota").then(setCuota).catch(() => {});
  }, []);

  // Al volver, la última imagen puede haber cambiado de estado o estar borrada.
  // Si ya se envió a revisión, ese trabajo está hecho y se empieza en blanco (I51).
  // Se guarda también su id, porque al recargar el resultado se pierde y el formulario
  // no: sin él volvían el cliente y el encargo de una imagen ya enviada (I61).
  const idUltima = useRef(guardado?.id || "");
  useEffect(() => {
    const id = ultima?.activo_id || idUltima.current;
    if (!id || generando) return;
    const enviada = (p) => !desde && p && p.estado !== "borrador";
    if (enviada(ultima)) vaciar();
    else renovarImagen(id).then((p) => enviada(p) && vaciar());
    // Solo al abrir la página.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (desde && !origen) return;   // aún no se han copiado los datos de la imagen
    if (ultima) idUltima.current = ultima.estado === "borrador" ? ultima.activo_id : "";
    sessionStorage.setItem(clave, JSON.stringify({ form, id: idUltima.current }));
    // Solo el id: al enviarla cambia el estado y no hay que volver a guardar el formulario.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form, ultima?.activo_id, desde, origen, clave]);

  useEffect(() => {
    if (!desde) return;
    llamar(`api/piezas/${desde}`).then(({ pieza: p, comentarios }) => {
      if (p.tipo !== "imagen") throw new Error("Esta pieza no es una imagen.");
      setOrigen({ pieza: p, peticion: ultimaPeticion(comentarios)?.comentario.texto || "" });
      // Al volver a la misma imagen se respeta lo que ya se había retocado.
      if (guardado) return;
      setForm((f) => ({
        ...f, descripcion: p.descripcion, estilo: p.estilo, aspecto: p.aspecto, cliente: p.cliente || "",
        encargo: p.briefing || "", diversidad: p.diversidad ?? f.diversidad, semilla: 0, negativo: "",
      }));
    }).catch((e) => setErrorOrigen(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [desde]);

  // El valor se lee antes de setForm: dentro del actualizador el evento ya no
  // tiene currentTarget y se guardaría el evento en lugar del texto.
  const cambiar = (campo) => (valor) => {
    const nuevo = valor?.currentTarget ? valor.currentTarget.value : valor;
    setForm((f) => ({ ...f, [campo]: nuevo }));
  };
  function vaciar() {
    idUltima.current = "";
    setForm(enBlanco);
    setReferencia(null);
    ponerResultado({ ultima: null, cuerpo: null, archivo: null, error: "", bloqueo: false });
  }
  function empezarDeCero() {
    setPrevio({ form, referencia, ultima, cuerpo: cuerpoUltima, archivo: archivoUltima });
    vaciar();
  }
  function recuperar() {
    setForm(previo.form);
    setReferencia(previo.referencia);
    ponerResultado({ ultima: previo.ultima, cuerpo: previo.cuerpo, archivo: previo.archivo });
    setPrevio(null);
  }
  const hayAlgo = Boolean(form.descripcion.trim() || form.cliente.trim() || form.encargo.trim() || form.negativo.trim() || referencia || ultima);
  // Con una imagen sin enviar y el formulario igual, lo siguiente es enviarla: el
  // botón de generar pierde el relleno. Si se cambia algo, lo recupera (I53).
  const semilla = Number(form.semilla) || 0;
  const otraReceta = referencia !== archivoUltima
    || (referencia && form.fidelidad !== cuerpoUltima?.fidelidad)
    || ["descripcion", "estilo", "aspecto", "negativo", "diversidad"].some((c) => form[c] !== cuerpoUltima?.[c]);
  // Con la semilla de la imagen que se ve y sin cambiar nada más, saldría la misma y se
  // pagaría otra vez: se avisa junto al botón (I59).
  const repetiria = Boolean(ultima) && !generando && !otraReceta && semilla > 0 && semilla === ultima.semilla;
  const cambiado = otraReceta || semilla !== (cuerpoUltima?.semilla || 0);
  const tocaEnviar = !generando && ultima?.estado === "borrador" && (!cambiado || repetiria);
  const sinCupo = !config.simulado && cuota?.quedan === 0;

  // Nunca los dos a la vez: si toca generar, los botones del resultado lo pierden (I54).
  const relleno = tocaEnviar || sinCupo ? "filled" : "default";

  // Con el límite agotado se vuelve a preguntar cada minuto y al volver a la
  // pestaña, para que los botones se activen solos a medianoche (I54).
  useEffect(() => {
    if (!sinCupo) return;
    const mirar = () => llamar("api/imagenes/cuota").then(setCuota).catch(() => {});
    const t = setInterval(mirar, 60000);
    window.addEventListener("focus", mirar);
    return () => { clearInterval(t); window.removeEventListener("focus", mirar); };
  }, [sinCupo]);
  const precio = formatoUsd(Object.values(cfg.modelos)[0].precio_imagen);

  async function generar(anterior = null) {
    // "Otra variación" repite la petición de la imagen que se ve, aunque el
    // formulario haya cambiado, con otra semilla.
    const peticion = anterior ? { ...anterior, semilla: 0, cliente: ultima.cliente || "", encargo: ultima.briefing || "" } : form;
    if (!peticion.descripcion.trim()) {
      ponerResultado({ error: "Escribe una descripción de la imagen.", bloqueo: false });
      return;
    }
    ponerResultado({ generando: Date.now(), aspecto: peticion.aspecto, conReferencia: Boolean(!anterior && referencia), error: "", bloqueo: false });
    // Con el formulario desplazado (o en el móvil) el resultado queda fuera de la vista.
    zonaResultado.current?.scrollIntoView({ block: "start", behavior: "smooth" });
    try {
      const cuerpo = { ...peticion, semilla: Number(peticion.semilla) || 0, sustituye_a: desde || "" };
      if (!anterior && referencia) cuerpo.referencia = await leerBase64(referencia);
      const r = await llamar("api/imagenes", { metodo: "POST", cuerpo });
      ponerResultado(({ historial: h, archivo: a }) => ({ ultima: r.pieza, cuerpo, archivo: anterior ? a : referencia, historial: [r.pieza, ...h].slice(0, 6) }));
      setCuota(r.cuota);
      avisar("Imagen guardada en la galería como borrador");
    } catch (e) {
      ponerResultado({ error: e.message, bloqueo: e.estado === 422, ultima: null });
    } finally {
      ponerResultado({ generando: 0 });
    }
  }

  // Enlaces caducados (15 min): se pide la pieza otra vez con un enlace nuevo.
  const renovadas = useRef({});
  async function renovarImagen(id) {
    if (Date.now() - (renovadas.current[id] || 0) < 30000) return;
    renovadas.current[id] = Date.now();
    try {
      const { pieza } = await llamar(`api/piezas/${id}`);
      ponerResultado(({ ultima: u, historial: h }) => ({
        ultima: u?.activo_id === id ? pieza : u,
        historial: h.map((x) => (x.activo_id === id ? pieza : x)),
      }));
      return pieza;
    } catch (e) {
      if (e.estado === 404) quitarImagen(id);   // la han borrado desde su ficha
      // Si falla por otra cosa, se queda el hueco de la imagen; no hace falta avisar.
    }
  }

  function quitarImagen(id) {
    ponerResultado(({ ultima: u, historial: h }) => ({
      ultima: u?.activo_id === id ? null : u,
      historial: h.filter((x) => x.activo_id !== id),
    }));
  }

  async function enviar(pieza, encargo) {
    setOcupado(true);
    try {
      if (encargo) await llamar(`api/piezas/${pieza.activo_id}/encargo`, { metodo: "PUT", cuerpo: encargo });
      const r = await llamar(`api/piezas/${pieza.activo_id}/estado`, { metodo: "POST", cuerpo: { accion: "enviar", estado: "borrador" } });
      ponerResultado({ ultima: r.pieza });
      if (!desde) sessionStorage.removeItem(clave);   // la próxima empieza en blanco
      setCompletar(false);
      refrescarPendientes();
      avisar("Imagen enviada a revisión");
    } catch (e) {
      avisar(e.message, "error");
    } finally {
      setOcupado(false);
    }
  }

  return (
    <>
      <Button variant="subtle" leftSection={<ArrowLeft size={16} />} component="a" href="#/galeria" mb="sm" px={6}>Volver a la galería</Button>
      <CabeceraPagina titulo="Generar imagen" subtitulo="Cada imagen se guarda en la galería como borrador.">
        {config.simulado ? (
          <Badge color="gray" variant="outline" leftSection={<FlaskConical size={12} />}>Modo simulado: sin Bedrock ni coste</Badge>
        ) : cuota && (
          <Stack gap={4} miw={220}>
            <Text size="sm" c="dimmed" style={{ whiteSpace: "nowrap" }}>Hoy te quedan <b className="oscuro">{cuota.quedan} de {cuota.limite}</b> imágenes</Text>
            <Progress value={(100 * cuota.usadas) / cuota.limite} size="sm" />
          </Stack>
        )}
      </CabeceraPagina>

      <Grid gutter="xl">
        <Grid.Col span={{ base: 12, md: 5 }}>
          <Card className="tarjeta-formulario">
            <Stack gap="md">
              {errorOrigen && <Alert color="red">No se ha podido abrir la imagen que querías rehacer: {errorOrigen}</Alert>}
              {origen && (
                <Paper withBorder p="sm" className="peticion">
                  <Group gap="sm" wrap="nowrap" align="flex-start">
                    <Image src={origen.pieza.miniatura || origen.pieza.url} alt={origen.pieza.descripcion} w={64} h={64} radius="sm" />
                    <div style={{ minWidth: 0 }}>
                      <Text size="sm" fw={600}>{origen.peticion ? "Cambios que te han pedido" : "Imagen que vas a rehacer"}</Text>
                      {origen.peticion && <Text size="sm" mt={2} style={{ whiteSpace: "pre-wrap" }}>{origen.peticion}</Text>}
                    </div>
                  </Group>
                  <Text size="xs" c="dimmed" mt="xs">
                    He copiado su descripción, estilo, formato, cliente y encargo. No se copian la imagen de referencia ni las opciones avanzadas.
                    Al enviar la nueva, <Anchor href={`#/galeria/${desde}`} size="xs">la anterior</Anchor> sale de tus pendientes y el aprobador ve las dos.
                  </Text>
                </Paper>
              )}
              {/* Lo primero, como en Nuevo texto (I61). No es obligatorio para generar. */}
              <div>
                <Group justify="space-between" mb={2} mih={26}>
                  <Text size="sm" fw={500}>1. Cliente y encargo</Text>
                  {!desde && !generando && (hayAlgo ? (
                    <Button size="compact-sm" variant="subtle" leftSection={<Eraser size={14} />} onClick={empezarDeCero}>Empezar de cero</Button>
                  ) : previo && (
                    <Button size="compact-sm" variant="subtle" leftSection={<Undo2 size={14} />} onClick={recuperar}>Recuperar lo anterior</Button>
                  ))}
                </Group>
                <Text size="xs" c="dimmed" mb="xs">Hacen falta para enviarla a revisión. Para probar una idea puedes dejarlos en blanco.</Text>
                <Stack gap="sm">
                  <CampoCliente value={form.cliente} onChange={cambiar("cliente")} />
                  <UltimoEncargo tipo="imagen" cliente={form.cliente} encargo={form.encargo} alUsar={cambiar("encargo")} />
                  <Textarea
                    label="Qué pidió el cliente"
                    placeholder="Objetivo, público, tono y palabras que evitar"
                    autosize
                    minRows={2}
                    maxLength={config.revision.max_encargo}
                    value={form.encargo}
                    onChange={cambiar("encargo")}
                  />
                </Stack>
              </div>
              <div>
                <Text component="label" htmlFor="descripcion" size="sm" fw={500} display="block" mb={6}>2. Describe la imagen</Text>
                <Textarea
                  id="descripcion"
                  placeholder="Qué sale, dónde, con qué luz y colores. Por ejemplo: botella de horchata sobre una mesa de madera, luz de mañana"
                  autosize
                  minRows={4}
                  maxLength={cfg.max_caracteres}
                  value={form.descripcion}
                  onChange={cambiar("descripcion")}
                />
                {/* Los ejemplos solo salen con la caja vacía: antes borraban lo escrito (I59). */}
                <Group gap="xs" mt={8} mih={26}>
                  {form.descripcion.trim() ? (
                    <Text size="xs" c="dimmed">Si no sale lo que pides, prueba a escribirlo en inglés.</Text>
                  ) : (
                    <>
                      <Text size="xs" c="dimmed">Ejemplos:</Text>
                      {Object.entries(EJEMPLOS).map(([nombre, ejemplo]) => (
                        <Button key={nombre} size="compact-sm" variant="default" onClick={() => setForm((f) => ({ ...f, ...ejemplo }))}>{nombre}</Button>
                      ))}
                    </>
                  )}
                </Group>
              </div>
              <div>
                <Text size="sm" fw={500} mb={6}>3. Estilo</Text>
                <Chip.Group value={form.estilo} onChange={cambiar("estilo")}>
                  <SimpleGrid type="container" cols={{ base: 2, "560px": 3 }} spacing="xs" className="rejilla-opciones">
                    {Object.entries(cfg.estilos).map(([id, nombre]) => <Chip key={id} value={id} size="sm">{nombre}</Chip>)}
                  </SimpleGrid>
                </Chip.Group>
              </div>
              <div>
                <Text size="sm" fw={500} mb={6}>4. Formato</Text>
                <Chip.Group value={form.aspecto} onChange={cambiar("aspecto")}>
                  <SimpleGrid type="container" cols={{ base: 2, "560px": 3 }} spacing="xs" className="rejilla-opciones">
                    {Object.entries(FORMATOS).map(([id, nombre]) => (
                      <Chip key={id} value={id} size="sm"><Forma aspecto={id} />{nombre}</Chip>
                    ))}
                  </SimpleGrid>
                </Chip.Group>
              </div>
              <Checkbox
                label="Si salen personas, pedir variedad de género, edad y origen"
                description="Solo se aplica si la descripción habla de personas. Sin esto, el modelo dibuja casi siempre al mismo perfil."
                checked={form.diversidad}
                onChange={(e) => { const v = e.currentTarget.checked; setForm((f) => ({ ...f, diversidad: v })); }}
              />
              <Accordion variant="contained" chevronPosition="right">
                <Accordion.Item value="referencia">
                  <Accordion.Control icon={<Palette size={16} />}>
                    {referencia ? <>Copiando el estilo de <b>{tituloCorto(referencia.name, 30)}</b></> : "Copiar el estilo de una imagen (opcional)"}
                  </Accordion.Control>
                  <Accordion.Panel>
                    {referencia ? (
                      <Group justify="space-between" mb="sm">
                        <Text size="sm" truncate>{referencia.name}</Text>
                        <Button size="compact-sm" variant="subtle" leftSection={<X size={14} />} onClick={() => setReferencia(null)}>Quitar</Button>
                      </Group>
                    ) : (
                      <Dropzone
                        onDrop={(f) => setReferencia(f[0])}
                        onReject={() => avisar("Sube un PNG, JPG o WEBP de hasta 4 MB.", "error")}
                        maxSize={cfg.max_bytes_referencia}
                        accept={["image/png", "image/jpeg", "image/webp"]}
                        multiple={false}
                        mb="sm"
                      >
                        <Group justify="center" gap="sm" mih={80} style={{ pointerEvents: "none" }}>
                          <ImagePlus size={26} className="icono-suave" />
                          <div>
                            <Text size="sm">Arrastra una imagen o haz clic para elegirla</Text>
                            <Text size="xs" c="dimmed">Un moodboard o una pieza de la campaña. Se copia su estilo y sus colores, no su contenido. No se guarda.</Text>
                          </div>
                        </Group>
                      </Dropzone>
                    )}
                    <Text size="sm" mb={4}>Cuánto se parece al estilo de la referencia</Text>
                    <Slider min={0} max={1} step={0.1} value={form.fidelidad} onChange={cambiar("fidelidad")} marks={[{ value: 0, label: "0" }, { value: 1, label: "1" }]} mb="md" />
                  </Accordion.Panel>
                </Accordion.Item>
                <Accordion.Item value="avanzadas">
                  <Accordion.Control icon={<Settings2 size={16} />}>
                    Opciones avanzadas{semilla > 0 && <>: <b>semilla {semilla} fijada</b></>}{form.negativo.trim() && (semilla > 0 ? " y prompt negativo" : ": con prompt negativo")}
                  </Accordion.Control>
                  <Accordion.Panel>
                    <Stack gap="sm">
                      <NumberInput
                        label="Semilla (0 = al azar)"
                        description="Con la misma descripción, estilo y semilla sale la misma imagen. Sirve para comparar estilos."
                        min={0}
                        max={cfg.semilla_max}
                        allowDecimal={false}
                        value={form.semilla}
                        onChange={cambiar("semilla")}
                      />
                      <TextInput
                        label="Lo que no quieres que salga (prompt negativo)"
                        description={`Mejor en inglés. Siempre se añade "${cfg.negativo_base}".`}
                        placeholder="people, logo"
                        value={form.negativo}
                        onChange={cambiar("negativo")}
                      />
                    </Stack>
                  </Accordion.Panel>
                </Accordion.Item>
              </Accordion>
            </Stack>
            {/* Barra fija: el botón principal se ve siempre, aunque el formulario sea largo (I37). */}
            <div className="pie-generar">
              {repetiria && !sinCupo && (
                <Text size="xs" c="orange.9" mb={8} role="status">
                  Con la semilla fijada y sin cambiar nada más saldrá la misma imagen, y cuesta lo mismo que una nueva.{" "}
                  <Anchor component="button" type="button" size="xs" onClick={() => cambiar("semilla")(0)}>Quitar la semilla</Anchor>
                </Text>
              )}
              <Group justify="space-between" gap="sm" wrap="nowrap">
                <Text size="xs" c={sinCupo ? "orange.9" : "dimmed"}>
                  {sinCupo ? `Has usado las ${cuota.limite} imágenes de hoy. Podrás generar más a partir de medianoche.` : `${precio}, de 10 a 45 s`}
                  <br /><Anchor href="#/uso" size="xs">Pautas de uso</Anchor>
                </Text>
                <Button size="md" variant={tocaEnviar ? "default" : "filled"} className="boton-generar" style={{ flexShrink: 0 }} loading={Boolean(generando)} disabled={sinCupo} onClick={() => generar()}>
                  Generar imagen
                </Button>
              </Group>
            </div>
          </Card>
        </Grid.Col>

        <Grid.Col span={{ base: 12, md: 7 }}>
          <Card ref={zonaResultado} className={`zona-resultado ${ultima || generando ? "" : "lienzo"}`} mih={470}>
            {generando ? (
              <Generando aspecto={aspecto} inicio={generando} servicio={conReferencia ? "Stability Style Guide" : "Stability Control Structure"} />
            ) : error ? (
              <Stack justify="center" mih={430}>
                <Alert color="red" icon={<TriangleAlert size={18} />} title={bloqueo ? "Bloqueada por la política de uso" : "No se ha podido generar la imagen"}>{error}</Alert>
                <Text size="sm" c="dimmed">
                  Corrige lo que dice el aviso y vuelve a pulsar Generar imagen. Tus imágenes anteriores siguen en la galería.
                  {bloqueo && <> Si crees que es un error, revisa las <Anchor href="#/uso" size="sm">pautas de uso responsable</Anchor>.</>}
                </Text>
              </Stack>
            ) : ultima ? (
              <Stack gap="sm">
                <div className="marco-resultado">
                  <Image key={ultima.activo_id} src={ultima.url} alt={ultima.descripcion} radius="md" className="imagen-resultado" onClick={() => setAmpliada(true)} onError={() => renovarImagen(ultima.activo_id)} />
                  <AmpliarImagen pieza={ultima} abierta={ampliada} alCambiar={setAmpliada} alFallar={() => renovarImagen(ultima.activo_id)} />
                </div>
                <Group gap="xs">
                  <Text size="xs" c="dimmed">
                    {ultima.modelo_nombre} · {cfg.estilos[ultima.estilo]} · {ultima.aspecto} · semilla {ultima.semilla}{ultima.semilla_aleatoria ? " (al azar)" : ""} · {formatoUsd(ultima.coste_usd)} · {formatoSegundos(ultima.segundos)}
                  </Text>
                  {semilla === ultima.semilla ? (
                    <Button size="compact-xs" variant="subtle" leftSection={<PinOff size={12} />} onClick={() => cambiar("semilla")(0)}>Quitar la semilla fijada</Button>
                  ) : (
                    <Tooltip label="Usa la misma semilla en la próxima imagen, para comparar estilos con la misma base.">
                      <Button size="compact-xs" variant="subtle" leftSection={<Pin size={12} />} onClick={() => cambiar("semilla")(ultima.semilla)}>Fijar semilla</Button>
                    </Tooltip>
                  )}
                </Group>
                <Group gap="sm"><EstadoBadge estado={ultima.estado} /><Text size="sm" c="dimmed">{FRASE_ESTADO[ultima.estado]}</Text></Group>
                <Group gap="sm">
                  {ultima.estado === "borrador" && !ultima.falta_para_enviar && (
                    <Button variant={relleno} leftSection={<Send size={16} />} loading={ocupado} onClick={() => enviar(ultima)}>Enviar a revisión</Button>
                  )}
                  {ultima.estado === "borrador" && ultima.falta_para_enviar && (
                    <Tooltip label={`Falta ${ultima.falta_para_enviar}. Lo pones aquí mismo y se envía.`}>
                      <Button variant={relleno} leftSection={<Send size={16} />} onClick={() => setCompletar(true)}>Completar y enviar</Button>
                    </Tooltip>
                  )}
                  {ultima.puede_descargar && <Button variant={relleno} leftSection={<Download size={16} />} onClick={() => descargarParaPublicar(ultima)}>Descargar para publicar</Button>}
                  <Tooltip label="La misma descripción, estilo y formato con otra semilla.">
                    <Button variant="default" leftSection={<RefreshCw size={16} />} disabled={sinCupo} onClick={() => generar(cuerpoUltima)}>Otra variación</Button>
                  </Tooltip>
                  <BotonBorrar pieza={ultima} alBorrar={() => quitarImagen(ultima.activo_id)} />
                </Group>
                {sinCupo && ultima.estado === "borrador" && (
                  <Text size="sm" c="dimmed">
                    Hoy no puedes generar más. Puedes enviar esta imagen o preparar los cambios para mañana.
                  </Text>
                )}
                <Accordion variant="contained">
                  <Accordion.Item value="prompt">
                    <Accordion.Control>Prompt enviado al modelo</Accordion.Control>
                    <Accordion.Panel>
                      <Code block>{ultima.prompt_modelo}</Code>
                      <Text size="sm" fw={600} mt="sm">Prompt negativo</Text>
                      <Code block>{ultima.negative_prompt || "(ninguno)"}</Code>
                    </Accordion.Panel>
                  </Accordion.Item>
                </Accordion>
              </Stack>
            ) : (
              <Stack justify="center" align="center" mih={430} maw={420} mx="auto" gap={6}>
                <ImagePlus size={28} className="icono-suave" />
                <Text fw={600}>Aún no hay imagen</Text>
                <Text size="sm" c="dimmed" ta="center">Describe la imagen, elige estilo y formato y pulsa Generar imagen. Llevará dentro del archivo la marca "Generado con IA".</Text>
              </Stack>
            )}
            {historial.length > 1 && (
              <>
                <Text size="sm" fw={600} mt="md" mb={6}>En esta sesión</Text>
                <SimpleGrid cols={6} spacing="xs">
                  {historial.map((p) => (
                    <a key={p.activo_id} href={`#/galeria/${p.activo_id}`}><Image src={p.miniatura || p.url} alt={p.descripcion} radius="sm" className="miniatura" onError={() => renovarImagen(p.activo_id)} /></a>
                  ))}
                </SimpleGrid>
              </>
            )}
          </Card>
        </Grid.Col>
      </Grid>

      {ultima && <CompletarYEnviar key={ultima.activo_id} abierto={completar} cerrar={() => setCompletar(false)} pieza={ultima} form={form} enviar={enviar} ocupado={ocupado} />}
    </>
  );
}

function CompletarYEnviar({ abierto, cerrar, pieza, form, enviar, ocupado }) {
  const { config } = useApp();
  const [cliente, setCliente] = useState(pieza.cliente || "");
  const [encargo, setEncargo] = useState(pieza.briefing || "");
  // Lo que se escriba en el formulario después de generar no se pide otra vez (I61).
  useEffect(() => {
    if (!abierto) return;
    setCliente((c) => c || form.cliente);
    setEncargo((e) => e || form.encargo);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [abierto]);
  useSinGuardar("completar", abierto && (cliente !== (pieza.cliente || "") || encargo !== (pieza.briefing || "")));
  return (
    <Modal opened={abierto} onClose={cerrar} title="Completar y enviar a revisión" centered>
      <Stack>
        <Text size="sm" c="dimmed">El aprobador necesita saber para quién es y qué pidió el cliente.</Text>
        <CampoCliente value={cliente} onChange={setCliente} data-autofocus={!cliente || undefined} />
        <UltimoEncargo tipo="imagen" cliente={cliente} encargo={encargo} alUsar={setEncargo} />
        <Textarea label="Qué pidió el cliente" description={config.revision.ayuda_encargo} autosize minRows={3} maxLength={config.revision.max_encargo} value={encargo} onChange={(e) => setEncargo(e.currentTarget.value)} data-autofocus={pieza.cliente ? true : undefined} />
        <Group justify="flex-end">
          <Button variant="subtle" onClick={cerrar}>Cancelar</Button>
          <Button leftSection={<Send size={16} />} loading={ocupado} disabled={!cliente.trim() || !encargo.trim()} onClick={() => enviar(pieza, { cliente, encargo })}>
            Guardar y enviar
          </Button>
        </Group>
      </Stack>
    </Modal>
  );
}
