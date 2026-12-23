// Cliente y encargo, iguales en Nuevo texto, Generar y la ficha (I59): se sugieren
// los clientes que ya existen y se puede reutilizar el último encargo de cada uno.
import { useId } from "react";
import { Autocomplete, Button, Group, Text, Title } from "@mantine/core";
import { CopyPlus } from "lucide-react";
import { useApp } from "../contexto.jsx";
import { coincide, distintos, esUnoDe } from "../util.js";

// Bloque de un formulario, igual en Generar y Nuevo texto (I62). `campo` es el id del
// único campo del bloque, si lo hay: el título le sirve de etiqueta.
export function Bloque({ titulo, ayuda, accion, campo, children }) {
  const id = useId();
  return (
    <section className="bloque" aria-labelledby={id}>
      <Group justify="space-between" mb={ayuda ? 2 : "xs"} mih={26}>
        <Title order={2} id={id} fz="lg">{campo ? <label htmlFor={campo}>{titulo}</label> : titulo}</Title>
        {accion}
      </Group>
      {ayuda && <Text size="xs" c="dimmed" mb="sm">{ayuda}</Text>}
      {children}
    </section>
  );
}

export function CampoCliente(props) {
  const { piezas } = useApp();
  return (
    <Autocomplete
      label="Cliente"
      placeholder="Nombre del cliente"
      maxLength={60}
      limit={6}
      data={distintos(piezas.map((p) => p.cliente).filter(Boolean))}
      // Ya escrito igual, la lista no aporta nada y taparía lo de debajo.
      filter={({ options, search }) => options.filter((o) => o.label !== search && coincide(search, o.label))}
      {...props}
    />
  );
}

// Solo con el encargo vacío, para no pisar nada de lo escrito. Se busca entre las piezas
// del mismo tipo: el encargo de una foto no sirve para un texto (I61).
export function UltimoEncargo({ tipo, cliente, encargo, alUsar }) {
  const { piezas } = useApp();
  if (!cliente.trim() || encargo.trim()) return null;
  const ultima = piezas
    .filter((p) => p.tipo === tipo && p.cliente && p.briefing && esUnoDe(p.cliente.trim(), [cliente.trim()]))
    .sort((a, b) => (b.fecha || "").localeCompare(a.fecha || ""))[0];
  if (!ultima) return null;
  return (
    <div>
      <Button size="compact-sm" variant="light" leftSection={<CopyPlus size={14} />} onClick={() => alUsar(ultima.briefing)}>
        {tipo === "texto" ? "Usar el encargo de su último texto" : "Usar el encargo de su última imagen"}
      </Button>
      <Text size="xs" c="dimmed" mt={4} lineClamp={2}>"{ultima.briefing}"</Text>
    </div>
  );
}
