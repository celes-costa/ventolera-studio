// Piezas de interfaz que se repiten: cabecera de página, etiqueta de estado,
// pasos del flujo y la fila de una pieza en las listas.
import { Badge, Button, Group, Paper, Stack, Text, Title } from "@mantine/core";
import { ArrowRight, Check, CheckCircle2, FileText, Hourglass, Image as IconoImagen, MessageSquare, Pencil, Undo2 } from "lucide-react";
import { COLOR_ESTADO } from "../tema.js";
import { ESTADOS, fechaLocal, rutaDePieza, tituloCorto } from "../util.js";

const ICONO_ESTADO = { borrador: Pencil, en_revision: Hourglass, rechazado: Undo2, aprobado: CheckCircle2 };

export function CabeceraPagina({ seccion, titulo, subtitulo, children }) {
  return (
    <Group justify="space-between" align="flex-end" mb="lg" wrap="wrap" gap="md">
      <div>
        {seccion && <Text className="seccion">{seccion}</Text>}
        <Title order={1}>{titulo}</Title>
        {subtitulo && <Text c="dimmed" size="sm" mt={4}>{subtitulo}</Text>}
      </div>
      {children}
    </Group>
  );
}

export function EstadoBadge({ estado, size = "md" }) {
  const Icono = ICONO_ESTADO[estado];
  return (
    <Badge color={COLOR_ESTADO[estado]} size={size} leftSection={<Icono size={12} />} style={{ textTransform: "none" }}>
      {ESTADOS[estado]}
    </Badge>
  );
}

export function Contador({ pieza }) {
  const abiertos = Number(pieza.comentarios_abiertos || 0);
  if (abiertos <= 0) return null;
  return (
    <span className="contador" title={`${abiertos} comentarios sin resolver`}>
      <MessageSquare size={13} /> {abiertos}
    </span>
  );
}

export function ClienteTexto({ cliente }) {
  return cliente ? <span>{cliente}</span> : <span className="sin-cliente">Sin cliente</span>;
}

const PASOS = ["Borrador", "En revisión", "Aprobado"];
const PASO_ACTUAL = { borrador: 0, en_revision: 1, rechazado: 1, aprobado: 2 };

// Los tres pasos con el actual resaltado, como el seguimiento de un pedido.
// "Cambios pedidos" ocupa el segundo paso en rojo: la pieza vuelve al autor.
export function Pasos({ estado }) {
  const actual = PASO_ACTUAL[estado];
  return (
    <div className="pasos">
      {PASOS.map((nombre, i) => {
        let clase = "falta";
        let marca = i + 1;
        if (estado === "rechazado" && i === 1) {
          clase = "pedido";
          marca = "!";
          nombre = "Cambios pedidos";
        } else if (i < actual || estado === "aprobado") {
          clase = "hecho";
          marca = <Check size={11} strokeWidth={3} />;
        } else if (i === actual) {
          clase = "ahora";
        }
        const hecha = i < actual || estado === "aprobado";
        return (
          <span key={nombre} className="pasos-grupo">
            <span className={`paso ${clase}`}><i>{marca}</i>{nombre}</span>
            {i < PASOS.length - 1 && <span className={`pasos-linea${hecha ? " ok" : ""}`} />}
          </span>
        );
      })}
    </div>
  );
}

// Una fila: qué pieza es, para qué cliente, su estado, a quién le toca y Abrir.
// La comparten Inicio y Textos, para que una pieza se vea igual en los dos (I29).
export function FilaPieza({ pieza, mostrarTipo = false }) {
  const IconoTipo = pieza.tipo === "texto" ? FileText : IconoImagen;
  return (
    <Paper className={`fila fila-${pieza.estado}`} p="sm" withBorder>
      <Group wrap="nowrap" gap="md">
        <Stack gap={2} style={{ flex: 1, minWidth: 0 }}>
          <Group gap={6} wrap="nowrap">
            {mostrarTipo && <IconoTipo size={16} className="icono-suave" />}
            <Text fw={600} truncate>{tituloCorto(pieza.titulo)}</Text>
          </Group>
          <Text size="sm" c="dimmed" className="detalle">
            <ClienteTexto cliente={pieza.cliente} />
            {pieza.version_actual ? ` · v${pieza.version_actual}` : ""}
            <Contador pieza={pieza} />
          </Text>
        </Stack>
        <Stack gap={4} w={200} visibleFrom="sm">
          <EstadoBadge estado={pieza.estado} />
          <Text size="xs" fw={pieza.me_toca ? 700 : 400} c={pieza.me_toca ? "cielo.8" : "dimmed"}>
            {pieza.me_toca ? "Te toca a ti" : pieza.a_quien_le_toca}
          </Text>
        </Stack>
        <Text size="xs" c="dimmed" w={110} visibleFrom="md">{fechaLocal(pieza.actualizado || pieza.fecha)}</Text>
        <Button
          component="a"
          href={rutaDePieza(pieza)}
          variant={pieza.me_toca ? "filled" : "subtle"}
          rightSection={<ArrowRight size={16} />}
          size="sm"
        >
          Abrir
        </Button>
      </Group>
    </Paper>
  );
}

export function Trozos({ trozos }) {
  return (
    <div className="diff">
      {trozos.map(([tipo, texto], i) =>
        tipo === "quitado" ? <del key={i}>{texto}</del> : tipo === "anadido" ? <ins key={i}>{texto}</ins> : <span key={i}>{texto}</span>,
      )}
    </div>
  );
}
