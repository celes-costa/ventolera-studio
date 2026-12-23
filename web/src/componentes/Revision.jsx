// Revisión de una pieza (bloque 3): cabecera con pasos y decisión, encargo del
// cliente y comentarios. La usan la ficha de la Galería y los Textos.
// Las reglas vienen calculadas por la API (acciones, turno, falta_para_enviar)
// y la API las vuelve a comprobar al actuar.
import { useEffect, useState } from "react";
import { Accordion, ActionIcon, Alert, Anchor, Badge, Button, Card, Group, Image, Modal, Paper, Stack, Tabs, Text, Textarea, Title, Tooltip } from "@mantine/core";
import { ArrowRight, Check, ClipboardList, Download, History, MessageSquarePlus, ImagePlus, Pencil, Plus, RefreshCcw, Send, Trash2, TriangleAlert, Undo2 } from "lucide-react";
import { ErrorApi, llamar } from "../api.js";
import { avisar, useApp } from "../contexto.jsx";
import { olvidarCambiosSinGuardar, useSinGuardar } from "../ruta.js";
import { descargarTexto, fechaLocal, ordenPendientes, ROLES, rutaDePieza } from "../util.js";
import { CampoCliente, UltimoEncargo } from "./Campos.jsx";
import { ClienteTexto, Pasos, Trozos } from "./Pieza.jsx";

const AVISOS = {
  enviar: "Pieza enviada a revisión",
  retirar: "Pieza retirada de revisión",
  aprobar: "Pieza aprobada",
  pedir_cambios: "Cambios pedidos al autor",
  deshacer_aprobacion: "Aprobación deshecha: la pieza vuelve a revisión",
};

export function lineaEstado(p) {
  // Al enviar, las dos fechas son la misma; si no coinciden, se ha deshecho una aprobación (I49).
  if (p.estado === "en_revision" && p.enviado && p.estado_fecha && p.estado_fecha !== p.enviado)
    return `${p.estado_por_nombre || ""} deshizo la aprobación el ${fechaLocal(p.estado_fecha)}. Vuelve a estar en revisión.`;
  if (p.estado === "en_revision" && p.enviado)
    return `Enviada por ${p.estado_por_nombre || ""} el ${fechaLocal(p.enviado)}. Mientras está en revisión nadie la edita.`;
  if (p.estado === "aprobado")
    return `${p.aprobado_por_nombre || ""} aprobó ${p.version_aprobada ? `la v${p.version_aprobada}` : "la imagen"} el ${fechaLocal(p.aprobado_fecha)}.`;
  if (p.estado === "rechazado") {
    const texto = `${p.estado_por_nombre || ""} pidió cambios el ${fechaLocal(p.estado_fecha)}.`;
    if (p.sustituida) return `${texto} El autor ya ha enviado otra imagen en su lugar.`;
    return p.tipo === "imagen" ? `${texto} Las imágenes no tienen versiones: la nueva se envía como otra pieza.` : texto;
  }
  if (p.version_aprobada) return `La v${p.version_aprobada} estaba aprobada; desde entonces hay cambios sin revisar.`;
  return "";
}

export async function descargarParaPublicar(pieza) {
  const d = await llamar(`api/piezas/${pieza.activo_id}/descarga`);
  if (d.url) window.location.href = d.url;
  else descargarTexto(d.nombre, d.texto);
}

// Borrar (I35): solo autor o admin, y solo en borrador o con cambios pedidos.
// La API vuelve a comprobarlo y responde 409 si la pieza ha cambiado.
// Es una papelera en gris, la última de los botones en todas las pantallas; se pone
// roja al pasar por encima y al confirmar (I57).
export function BotonBorrar({ pieza, alBorrar, alCambiar }) {
  const { refrescarPendientes } = useApp();
  const [abierto, setAbierto] = useState(false);
  const [borrando, setBorrando] = useState(false);
  const [error, setError] = useState("");
  if (!pieza.puede_borrar) return null;
  const nombre = pieza.tipo === "texto" ? "Borrar el texto" : "Borrar la imagen";
  const que = pieza.tipo === "texto" ? "el texto, todas sus versiones y sus comentarios" : "la imagen y sus comentarios";

  async function borrar() {
    setBorrando(true);
    setError("");
    try {
      await llamar(`api/piezas/${pieza.activo_id}/borrar`, { metodo: "POST", cuerpo: { estado: pieza.estado, version: pieza.version_actual ?? null } });
      olvidarCambiosSinGuardar();
      setAbierto(false);
      avisar(pieza.tipo === "texto" ? "Texto borrado" : "Imagen borrada");
      refrescarPendientes();
      alBorrar();
    } catch (e) {
      if (e instanceof ErrorApi && e.estado === 409) {
        setError("La pieza ha cambiado mientras la mirabas (alguien la ha enviado o editado), así que no la he borrado.");
        alCambiar?.();
      } else setError(e.message);
    } finally {
      setBorrando(false);
    }
  }

  const abrir = () => { setError(""); setAbierto(true); };
  return (
    <>
      <Tooltip label={nombre}>
        <ActionIcon variant="default" size={36} className="boton-borrar" aria-label={nombre} onClick={abrir}><Trash2 size={16} /></ActionIcon>
      </Tooltip>
      <Modal opened={abierto} onClose={() => setAbierto(false)} title={nombre} centered>
        <Text size="sm">Se borra {que}. No se puede deshacer.</Text>
        <Text size="sm" c="dimmed" mt="xs">En el registro de actividad queda constancia de quién la borró y cuándo, y su coste sigue contando en el gasto.</Text>
        {error && <Alert color="orange" mt="sm">{error}</Alert>}
        <Group justify="flex-end" mt="lg" gap="xs">
          <Button variant="default" onClick={() => setAbierto(false)} data-autofocus>Cancelar</Button>
          <Button color="red" loading={borrando} onClick={borrar}>Borrar</Button>
        </Group>
      </Modal>
    </>
  );
}

// Quién ha descargado lo que está aprobado ahora, para avisarle si se deshace (I59).
function descargasVigentes(hilo) {
  const desde = hilo.findLastIndex((e) => e.tipo === "evento" && e.accion === "aprobar");
  const descargas = hilo.slice(desde + 1).filter((e) => e.tipo === "evento" && e.accion === "descargar");
  return [...new Map(descargas.map((e) => [e.autor, e])).values()];
}

function BotonDeshacerAprobacion({ pieza, hilo, ocupado, alConfirmar }) {
  const [abierto, setAbierto] = useState(false);
  const descargas = descargasVigentes(hilo);
  return (
    <>
      <Button variant="default" leftSection={<Undo2 size={16} />} loading={ocupado} onClick={() => setAbierto(true)}>Deshacer aprobación</Button>
      <Modal opened={abierto} onClose={() => setAbierto(false)} title="Deshacer la aprobación" centered>
        <Text size="sm">{pieza.tipo === "texto" ? "El texto" : "La imagen"} vuelve a revisión y no se podrá descargar hasta que decidas otra vez.</Text>
        {descargas.length ? (
          <Alert color="orange" mt="sm" icon={<TriangleAlert size={18} />}>
            {descargas.length > 1 ? "Ya tienen" : "Ya tiene"} una copia {descargas.map((e) => `${e.autor_nombre}, desde el ${fechaLocal(e.fecha)}`).join("; ")}.
            {descargas.length > 1 ? " Avísales" : " Avísale"}: la app no puede retirarla.
          </Alert>
        ) : (
          <Text size="sm" c="dimmed" mt="xs">En la actividad no consta ninguna descarga para publicar.</Text>
        )}
        <Group justify="flex-end" mt="lg" gap="xs">
          <Button variant="default" onClick={() => setAbierto(false)} data-autofocus>Cancelar</Button>
          <Button onClick={() => { setAbierto(false); alConfirmar(); }}>Deshacer aprobación</Button>
        </Group>
      </Modal>
    </>
  );
}

// nota: lo que hay escrito en la caja de comentarios. Si el aprobador pulsa "Pedir
// cambios" con algo escrito ahí, pasa a la petición para no escribirlo dos veces (I49).
export function CabeceraPieza({ nota = "", setNota = () => {}, pieza, hilo = [], titulo, detalle, avisos = [], alCambiar, alBorrar, sinGuardar = "", guardarYEnviar }) {
  // sinGuardar: "texto" (cambios en el editor), "propuesta" (de Claude, sin decidir) o "".
  const { usuario, puede, piezas, refrescarPendientes } = useApp();
  const [error, setError] = useState(null);
  const [decidida, setDecidida] = useState(false);   // se acaba de aprobar o devolver aquí
  const [pidiendo, setPidiendo] = useState(false);
  const [comentario, setComentario] = useState("");
  const [ocupado, setOcupado] = useState("");
  const [traido, setTraido] = useState(false);   // el texto venía de la caja de comentarios
  useSinGuardar("peticion", pidiendo && Boolean(comentario.trim()));
  const acciones = pieza.acciones;

  function abrirPeticion() {
    if (nota.trim() && !comentario.trim()) {
      setComentario(nota);
      setNota("");
      setTraido(true);
    }
    setPidiendo(true);
  }

  function cancelarPeticion() {
    if (traido && !nota.trim()) {
      setNota(comentario);
      setComentario("");
    }
    setTraido(false);
    setPidiendo(false);
  }
  const nombreVersion = pieza.version_actual ? `la v${pieza.version_actual}` : "la imagen";
  let frase = pieza.turno.frase;
  if (usuario.rol === "administrador" && acciones.length && !pieza.turno.le_toca) frase += " · puedes actuar como administrador";

  // Con cambios en el editor, enviar guarda antes: si no, el aprobador recibiría la
  // versión anterior y lo escrito se perdería (I46).
  async function enviar() {
    if (sinGuardar !== "texto") return aplicar("enviar");
    setOcupado("enviar");
    setError(null);
    await guardarYEnviar();
    setOcupado("");
  }

  async function aplicar(accion) {
    setOcupado(accion);
    setError(null);
    try {
      await llamar(`api/piezas/${pieza.activo_id}/estado`, {
        metodo: "POST",
        cuerpo: { accion, comentario: accion === "pedir_cambios" ? comentario : "", estado: pieza.estado, version: pieza.version_actual ?? null },
      });
      avisar(AVISOS[accion]);
      setPidiendo(false);
      setComentario("");
      setTraido(false);
      setDecidida(["aprobar", "pedir_cambios"].includes(accion));
      alCambiar();
      refrescarPendientes();
    } catch (e) {
      setError(e);
      if (e instanceof ErrorApi && e.estado === 409) {
        setPidiendo(false);
        alCambiar();
      }
    } finally {
      setOcupado("");
    }
  }

  const linea = lineaEstado(pieza);
  // Un solo botón con relleno a la vez, el del siguiente paso (I53): con cambios sin
  // guardar es el del editor, y en una imagen devuelta, generar la nueva.
  const tocaRehacer = pieza.tipo === "imagen" && pieza.estado === "rechazado" && !pieza.sustituida && pieza.puede_borrar && puede("generar_imagen");
  // Tras decidir, el siguiente paso es la próxima pieza por revisar (I59).
  const porRevisar = decidida ? ordenPendientes(piezas.filter((p) => p.me_toca && p.estado === "en_revision" && p.activo_id !== pieza.activo_id)) : [];
  const relleno = tocaRehacer || sinGuardar === "texto" || porRevisar.length ? "default" : "filled";
  return (
    <Card mb="md">
      <Group justify="space-between" align="flex-start" wrap="wrap" gap="md">
        <Stack gap={6} style={{ flex: "1 1 320px", minWidth: 0 }}>
          <Title order={3}>{titulo}</Title>
          <Text size="sm" c="dimmed">
            <b className="oscuro"><ClienteTexto cliente={pieza.cliente} /></b> · {pieza.autor_nombre} · {detalle}
          </Text>
          <Pasos estado={pieza.estado} />
        </Stack>
        <Stack gap={8} align="flex-end" style={{ flex: "0 1 auto" }}>
          <Text size="sm" fw={600} c={pieza.turno.le_toca ? "cielo.9" : "dimmed"} ta="right">{frase}</Text>
          <Group gap="xs" justify="flex-end">
            {tocaRehacer && (
              <Button component="a" href={`#/generar/${pieza.activo_id}`} leftSection={<ImagePlus size={16} />}>
                Generar otra con los cambios
              </Button>
            )}
            {pieza.sustituida && <Button component="a" variant="default" href={`#/galeria/${pieza.sustituida_por}`}>Ver la imagen nueva</Button>}
            {acciones.includes("deshacer_aprobacion") && (
              <BotonDeshacerAprobacion pieza={pieza} hilo={hilo} ocupado={ocupado === "deshacer_aprobacion"} alConfirmar={() => aplicar("deshacer_aprobacion")} />
            )}
            {acciones.includes("retirar") && (
              <Button variant="default" leftSection={<Undo2 size={16} />} loading={ocupado === "retirar"} onClick={() => aplicar("retirar")}>
                Retirar de revisión
              </Button>
            )}
            {acciones.includes("enviar") && (
              <Tooltip
                label={pieza.falta_para_enviar ? `Falta ${pieza.falta_para_enviar}` : "Antes acepta o descarta la propuesta de Claude"}
                disabled={!pieza.falta_para_enviar && sinGuardar !== "propuesta"}
              >
                <Button variant={relleno} leftSection={<Send size={16} />} disabled={Boolean(pieza.falta_para_enviar) || sinGuardar === "propuesta"} loading={ocupado === "enviar"} onClick={enviar}>
                  {sinGuardar === "texto" ? "Guardar y enviar a revisión" : "Enviar a revisión"}
                </Button>
              </Tooltip>
            )}
            {acciones.includes("aprobar") && !pidiendo && (
              <>
                <Button variant="default" onClick={abrirPeticion}>Pedir cambios</Button>
                <Button color="#15803d" leftSection={<Check size={16} />} loading={ocupado === "aprobar"} onClick={() => aplicar("aprobar")}>
                  Aprobar {nombreVersion}
                </Button>
              </>
            )}
            {pieza.puede_descargar && (
              <Button variant={relleno} leftSection={<Download size={16} />} onClick={() => descargarParaPublicar(pieza).then(alCambiar).catch((e) => setError(e))}>
                Descargar para publicar
              </Button>
            )}
            {porRevisar.length > 0 && (
              <Button component="a" href={rutaDePieza(porRevisar[0])} rightSection={<ArrowRight size={16} />}>Siguiente pendiente ({porRevisar.length})</Button>
            )}
            {alBorrar && <BotonBorrar pieza={pieza} alBorrar={alBorrar} alCambiar={alCambiar} />}
          </Group>
          {acciones.includes("enviar") && pieza.falta_para_enviar && (
            <Text size="xs" c="orange.9" ta="right">Para enviarla falta {pieza.falta_para_enviar}: añádelo en Encargo del cliente.</Text>
          )}
        </Stack>
      </Group>

      {linea && <Text size="sm" c="dimmed" mt="sm">{linea}</Text>}
      {error && (
        <Alert mt="sm" color={error.estado === 409 ? "orange" : "red"} icon={error.estado === 409 ? <RefreshCcw size={18} /> : <TriangleAlert size={18} />}>
          {error.estado === 409
            ? "Esta pieza ha cambiado mientras la mirabas (otra persona la ha movido o editado), así que no he aplicado tu acción. Aquí ves cómo está ahora."
            : error.message}
        </Alert>
      )}
      {acciones.includes("enviar") && avisos.map((a) => (
        <Alert key={a} mt="sm" color="yellow" icon={<TriangleAlert size={18} />}>{a}</Alert>
      ))}
      {pidiendo && (
        <Paper mt="md" p="md" bg="gray.0" withBorder>
          <Textarea
            label="Qué hay que cambiar"
            placeholder={`El autor lo verá en Comentarios. Por ejemplo: ${pieza.tipo === "imagen" ? "quita la gente del fondo y las letras de la etiqueta" : "falta la llamada a la acción con el enlace"}`}
            autosize
            minRows={3}
            maxLength={1000}
            value={comentario}
            onChange={(e) => setComentario(e.currentTarget.value)}
            autoFocus
          />
          <Group mt="sm" gap="xs">
            <Button loading={ocupado === "pedir_cambios"} disabled={!comentario.trim()} onClick={() => aplicar("pedir_cambios")}>
              Enviar la petición de cambios
            </Button>
            <Button variant="subtle" onClick={cancelarPeticion}>Cancelar</Button>
          </Group>
        </Paper>
      )}
    </Card>
  );
}

export function Encargo({ pieza, alCambiar, sinGuardar }) {
  const { config } = useApp();
  const [editando, setEditando] = useState(false);
  const [cliente, setCliente] = useState(pieza.cliente || "");
  const [encargo, setEncargo] = useState(pieza.briefing || "");
  const [error, setError] = useState("");
  const [guardando, setGuardando] = useState(false);
  const editable = pieza.puede_editar_encargo;
  useSinGuardar("encargo", editando && (cliente !== (pieza.cliente || "") || encargo !== (pieza.briefing || "")));
  const incompleta = Boolean(pieza.falta_para_enviar) && ["borrador", "rechazado"].includes(pieza.estado);
  const vacio = !pieza.briefing && !pieza.cliente;

  async function guardar() {
    setGuardando(true);
    setError("");
    try {
      await llamar(`api/piezas/${pieza.activo_id}/encargo`, { metodo: "PUT", cuerpo: { encargo, cliente } });
      avisar("Encargo guardado");
      setEditando(false);
      alCambiar();
    } catch (e) {
      setError(e.message);
    } finally {
      setGuardando(false);
    }
  }

  return (
    <Paper className="franja-encargo" p="md" mb="md">
      <Group justify="space-between" mb={editando || pieza.briefing ? "xs" : 0}>
        <Tooltip label={config.revision.ayuda_encargo}>
          <Group gap={6}><ClipboardList size={18} /><Text fw={600}>Encargo del cliente</Text></Group>
        </Tooltip>
        {editable && !editando && (
          <Button
            size="xs"
            variant={incompleta && !sinGuardar ? "filled" : "default"}
            leftSection={vacio ? <Plus size={14} /> : <Pencil size={14} />}
            onClick={() => { setCliente(pieza.cliente || ""); setEncargo(pieza.briefing || ""); setEditando(true); }}
          >
            {vacio ? "Añadir encargo" : "Editar"}
          </Button>
        )}
      </Group>
      {editando ? (
        <Stack gap="sm">
          {/* El cursor va a lo que falta. Al enfocarse solo, el campo no abre la lista de clientes. */}
          <CampoCliente value={cliente} onChange={setCliente} autoFocus={!pieza.cliente} />
          <UltimoEncargo tipo={pieza.tipo} cliente={cliente} encargo={encargo} alUsar={setEncargo} />
          <Textarea
            label="Qué pidió el cliente"
            placeholder="Objetivo, público, tono y palabras que evitar"
            autosize
            minRows={3}
            maxLength={config.revision.max_encargo}
            value={encargo}
            onChange={(e) => setEncargo(e.currentTarget.value)}
            autoFocus={Boolean(pieza.cliente)}
          />
          {error && <Alert color="red">{error}</Alert>}
          <Group gap="xs">
            <Button loading={guardando} onClick={guardar}>Guardar encargo</Button>
            <Button variant="subtle" onClick={() => setEditando(false)}>Cancelar</Button>
          </Group>
        </Stack>
      ) : (
        <>
          {pieza.briefing && <Text size="sm" style={{ whiteSpace: "pre-wrap" }}>{pieza.briefing}</Text>}
          {!pieza.briefing && !editable && <Text size="sm" c="dimmed">El autor aún no ha escrito qué pidió el cliente.</Text>}
          {/* En borrador ya lo dice la cabecera, junto al botón de enviar. */}
          {editable && incompleta && pieza.estado === "rechazado" && (
            <Text size="xs" c="orange.9" mt={4}>Falta {pieza.falta_para_enviar}: hace falta para enviar la pieza a revisión.</Text>
          )}
        </>
      )}
    </Paper>
  );
}

function UnComentario({ c, pieza, alCambiar, arriba = false }) {
  const [ocupado, setOcupado] = useState(false);
  async function resolver() {
    setOcupado(true);
    try {
      await llamar(`api/piezas/${pieza.activo_id}/comentarios/resolver`, { metodo: "POST", cuerpo: { fecha_id: c.fecha_id, resuelto: !c.resuelto } });
      avisar(c.resuelto ? "Comentario reabierto" : "Comentario resuelto");
      alCambiar();
    } catch (e) {
      avisar(e.message, "error");
    } finally {
      setOcupado(false);
    }
  }
  return (
    <Paper p="sm" withBorder className={c.resuelto ? "comentario resuelto" : "comentario"}>
      <Text size="xs" c="dimmed">
        <b className="oscuro">{c.autor_nombre}</b> · {ROLES[c.rol] || c.rol} · {fechaLocal(c.fecha)}{c.version ? ` · v${c.version}` : ""}
      </Text>
      {arriba ? (
        <Text size="sm" mt={4} c="dimmed">Petición de cambios: la tienes destacada en esta misma página.</Text>
      ) : (
        <Text size="sm" mt={4} style={{ whiteSpace: "pre-wrap" }}>{c.texto}</Text>
      )}
      {c.puede_resolver && (
        <Button size="compact-xs" variant="subtle" mt={6} loading={ocupado} leftSection={c.resuelto ? <Undo2 size={12} /> : <Check size={12} />} onClick={resolver}>
          {c.resuelto ? "Reabrir" : "Marcar como resuelto"}
        </Button>
      )}
    </Paper>
  );
}

export function Comentarios({ pieza, hilo, alCambiar, nota: texto, setNota: setTexto }) {
  const { config, puede } = useApp();
  useSinGuardar("comentario", Boolean(texto.trim()));
  const [enviando, setEnviando] = useState(false);
  const comentarios = hilo.filter((c) => c.tipo === "comentario");
  const eventos = hilo.filter((c) => c.tipo === "evento").reverse();
  const abiertos = comentarios.filter((c) => !c.resuelto);
  const resueltos = comentarios.filter((c) => c.resuelto);
  // La petición que ya se ve destacada no se repite entera aquí (I47).
  const peticion = peticionPendiente(pieza, hilo);

  async function comentar() {
    setEnviando(true);
    try {
      await llamar(`api/piezas/${pieza.activo_id}/comentarios`, { metodo: "POST", cuerpo: { texto } });
      setTexto("");
      avisar("Comentario publicado");
      alCambiar();
    } catch (e) {
      avisar(e.message, "error");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <Card padding="md">
      <Tabs defaultValue="comentarios">
        <Tabs.List mb="sm">
          <Tabs.Tab value="comentarios">Comentarios ({comentarios.length})</Tabs.Tab>
          <Tabs.Tab value="actividad">Actividad ({eventos.length})</Tabs.Tab>
        </Tabs.List>
        <Tabs.Panel value="comentarios">
          <Stack gap="sm">
            {abiertos.length > 0 && <Badge color="orange" c="#9a3412" w="fit-content">{abiertos.length} sin resolver</Badge>}
            {!comentarios.length && <Text size="sm" c="dimmed">Nadie ha comentado todavía.</Text>}
            {abiertos.map((c) => <UnComentario key={c.fecha_id} c={c} pieza={pieza} alCambiar={alCambiar} arriba={c.fecha_id === peticion?.comentario.fecha_id} />)}
            {resueltos.length > 0 && (
              <Accordion variant="contained" chevronPosition="left">
                <Accordion.Item value="resueltos">
                  <Accordion.Control>Resueltos ({resueltos.length})</Accordion.Control>
                  <Accordion.Panel>
                    <Stack gap="sm">{resueltos.map((c) => <UnComentario key={c.fecha_id} c={c} pieza={pieza} alCambiar={alCambiar} />)}</Stack>
                  </Accordion.Panel>
                </Accordion.Item>
              </Accordion>
            )}
            {puede("comentar") && (
              <>
                <Textarea
                  placeholder="Escribe un comentario para el equipo"
                  autosize
                  minRows={2}
                  maxLength={config.revision.max_comentario}
                  value={texto}
                  onChange={(e) => setTexto(e.currentTarget.value)}
                  aria-label="Nuevo comentario"
                />
                {pieza.acciones.includes("pedir_cambios") && (
                  <Text size="xs" c="dimmed">Un comentario no devuelve la pieza al autor. Para eso, usa Pedir cambios.</Text>
                )}
                <Button variant="default" leftSection={<MessageSquarePlus size={16} />} w="fit-content" disabled={!texto.trim()} loading={enviando} onClick={comentar}>
                  Comentar
                </Button>
              </>
            )}
          </Stack>
        </Tabs.Panel>
        <Tabs.Panel value="actividad">
          <Stack gap={6}>
            {!eventos.length && <Text size="sm" c="dimmed">Todavía no ha pasado nada con esta pieza.</Text>}
            {eventos.map((e) => (
              <Group key={e.fecha_id} gap={6} wrap="nowrap" align="flex-start">
                <History size={14} className="icono-suave" style={{ marginTop: 3, flexShrink: 0 }} />
                <Text size="sm" c="dimmed"><b className="oscuro">{e.autor_nombre}</b> {e.texto} · {fechaLocal(e.fecha)}</Text>
              </Group>
            ))}
          </Stack>
        </Tabs.Panel>
      </Tabs>
    </Card>
  );
}

// Última petición de cambios del hilo: la entrada de actividad "pidió cambios"
// y el comentario que la acompaña (se guardan seguidos, ver datos.cambiar_estado).
export function ultimaPeticion(hilo = []) {
  for (let i = hilo.length - 1; i >= 0; i--) {
    const e = hilo[i];
    // Una aprobación posterior cierra la ronda: esa petición ya no viene al caso.
    if (e.tipo === "evento" && e.accion === "aprobar") return null;
    if (e.tipo === "evento" && e.accion === "pedir_cambios") {
      const comentario = hilo.slice(i + 1).find((c) => c.tipo === "comentario" && c.autor === e.autor);
      return comentario ? { evento: e, comentario } : null;
    }
  }
  return null;
}

// La petición que el autor (o el admin) tiene delante hasta que la resuelve.
export function peticionPendiente(pieza, hilo) {
  const peticion = ultimaPeticion(hilo);
  if (!peticion || !["rechazado", "borrador"].includes(pieza.estado)) return null;
  return peticion.comentario.resuelto || !peticion.comentario.puede_resolver ? null : peticion;
}

// La imagen nueva que sustituye a una devuelta: qué se pidió y cómo era la anterior,
// para comparar sin buscarla (I49).
export function ImagenAnterior({ anterior }) {
  const { usuario } = useApp();
  const peticion = ultimaPeticion(anterior.comentarios);
  const p = anterior.pieza;
  const quien = peticion?.evento.autor === usuario.usuario ? "Pediste" : `${peticion?.evento.autor_nombre} pidió`;
  return (
    <Paper withBorder p="md" mb="md" className="peticion">
      <Group gap="md" wrap="nowrap" align="flex-start">
        <a href={`#/galeria/${p.activo_id}`} style={{ flexShrink: 0 }}>
          <Image src={p.miniatura || p.url} alt={`Imagen anterior: ${p.descripcion}`} w={120} radius="sm" />
        </a>
        <div style={{ minWidth: 0 }}>
          <Text size="sm" fw={600}>{peticion ? `${quien} cambios en la imagen anterior` : "Sustituye a otra imagen"}</Text>
          {peticion && <Text size="sm" mt={4} className="peticion-cita">{peticion.comentario.texto}</Text>}
          <Anchor href={`#/galeria/${p.activo_id}`} size="sm" mt={6} display="inline-block">Ver la anterior</Anchor>
        </div>
      </Group>
    </Paper>
  );
}

// Petición de cambios junto al contenido (I39).
// - Al autor, mientras no la resuelve: qué le pidieron y el botón para resolverla.
// - En la segunda revisión: qué se pidió, si se resolvió y, en textos, qué ha
//   cambiado desde la versión revisada, sin pasar por el Historial.
export function PeticionCambios({ pieza, hilo, alCambiar }) {
  const { usuario } = useApp();
  const peticion = ultimaPeticion(hilo);
  const [comparacion, setComparacion] = useState(null);
  const vRevisada = peticion?.evento.version;
  const segundaRevision = Boolean(peticion) && pieza.estado === "en_revision";
  const esTexto = pieza.tipo === "texto";

  useEffect(() => {
    setComparacion(null);
    if (!segundaRevision || !esTexto || !vRevisada || vRevisada >= pieza.version_actual) return;
    llamar(`api/textos/${pieza.activo_id}/comparar?antes=${vRevisada}&despues=${pieza.version_actual}`)
      .then(setComparacion)
      .catch(() => setComparacion(null));
  }, [segundaRevision, esTexto, vRevisada, pieza.activo_id, pieza.version_actual]);

  if (!peticion) return null;
  const { evento, comentario } = peticion;
  const quien = evento.autor === usuario.usuario ? "Pediste" : `${evento.autor_nombre} pidió`;
  const enVersion = vRevisada ? ` en la v${vRevisada}` : "";

  if (segundaRevision) {
    return (
      <Paper withBorder p="md" mb="md" className="peticion">
        <Text size="sm" fw={600}>{quien} cambios{enVersion}</Text>
        <Text size="sm" mt={4} className="peticion-cita">{comentario.texto}</Text>
        <Text size="xs" c={comentario.resuelto ? "green.8" : "orange.9"} mt={6}>
          {comentario.resuelto ? "El autor lo marcó como resuelto." : "El autor no lo ha marcado como resuelto."}
        </Text>
        {esTexto && vRevisada && (
          vRevisada >= pieza.version_actual ? (
            <Text size="xs" c="dimmed" mt="sm">El texto no ha cambiado desde la v{vRevisada}.</Text>
          ) : comparacion ? (
            <>
              <Text size="sm" fw={600} mt="md" mb={6}>Qué ha cambiado desde la v{vRevisada} hasta la v{pieza.version_actual}</Text>
              <Paper p="sm" bg="gray.0" withBorder><Trozos trozos={comparacion.trozos} /></Paper>
              <Text size="xs" c="dimmed" mt={4}>En rojo tachado, lo que se ha quitado; en verde, lo que se ha añadido.</Text>
            </>
          ) : null
        )}
      </Paper>
    );
  }

  // Autor (o admin) con la pieza devuelta: la petición se ve hasta resolverla.
  if (!peticionPendiente(pieza, hilo)) return null;
  return (
    <Alert color="red" variant="light" mb="md" icon={<TriangleAlert size={18} />} title={`${quien} cambios${enVersion}`}>
      <Text size="sm" className="peticion-cita">{comentario.texto}</Text>
      {esTexto && (
        <Text size="xs" c="dimmed" mt="sm">
          {pieza.estado === "rechazado"
            ? 'Corrige el texto y pulsa "Guardar y reenviar a revisión": se marca como resuelta al enviarlo.'
            : "Cuando hayas hecho el cambio, márcala como resuelta en Comentarios y envía el texto a revisión."}
        </Text>
      )}
    </Alert>
  );
}
