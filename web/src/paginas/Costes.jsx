// Panel de costes (R13): gasto en IA de un mes por día, operación y persona.
// Sale del registro de eventos; la API hace las sumas (ventolera/gasto.py).
import { useState } from "react";
import { ActionIcon, Alert, Button, Card, Grid, Group, SimpleGrid, Table, Text, Title, Tooltip, VisuallyHidden } from "@mantine/core";
import { ChevronLeft, ChevronRight, Download } from "lucide-react";
import { Cargando, useDatos } from "../contexto.jsx";
import { CabeceraPagina } from "../componentes/Pieza.jsx";
import { descargarTexto, fechaLocal, formatoUsd } from "../util.js";

function moverMes(mes, pasos) {
  const [ano, m] = mes.split("-").map(Number);
  return new Date(Date.UTC(ano, m - 1 + pasos, 1)).toISOString().slice(0, 7);
}

function nombreMes(mes) {
  return new Intl.DateTimeFormat("es-ES", { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(`${mes}-01T00:00:00Z`));
}

// En las tablas la unidad va en la cabecera y siempre con cuatro decimales, para comparar.
const cifra = (n) => Number(n).toFixed(4).replace(".", ",");

const diaCorto = (dia) => `${Number(dia.slice(8))}/${Number(dia.slice(5, 7))}`;

function PorDia({ dias }) {
  const maximo = Math.max(...dias.map((d) => d.coste_usd));
  return (
    <Card padding="md">
      <Group justify="space-between" mb="md">
        <Text fw={600} size="sm">Gasto por día</Text>
        <Text size="xs" c="dimmed">Máximo: {formatoUsd(maximo)}</Text>
      </Group>
      <div className="barras" aria-hidden="true">
        {dias.map((d) => (
          <Tooltip key={d.dia} label={`${diaCorto(d.dia)}: ${formatoUsd(d.coste_usd)}`}>
            <div className="barras-dia">
              <div className="barras-hueco">
                {d.coste_usd > 0 && <div className="barra" style={{ height: `${Math.max((100 * d.coste_usd) / maximo, 2)}%` }} />}
              </div>
              <span>{Number(d.dia.slice(8))}</span>
            </div>
          </Tooltip>
        ))}
      </div>
      <VisuallyHidden>
        <table>
          <caption>Gasto por día</caption>
          <tbody>{dias.map((d) => <tr key={d.dia}><th scope="row">{diaCorto(d.dia)}</th><td>{formatoUsd(d.coste_usd)}</td></tr>)}</tbody>
        </table>
      </VisuallyHidden>
    </Card>
  );
}

function Tabla({ titulo, columnas, filas }) {
  return (
    <Card padding="md">
      <Text fw={600} size="sm" mb="xs">{titulo}</Text>
      <Table.ScrollContainer minWidth={280}>
        <Table fz="sm" verticalSpacing="xs" horizontalSpacing={6}>
          <Table.Thead>
            <Table.Tr>{columnas.map((c, i) => <Table.Th key={c} ta={i ? "right" : "left"}>{c}</Table.Th>)}</Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {filas.map((f) => (
              <Table.Tr key={f[0]}>{f.map((v, i) => <Table.Td key={i} ta={i ? "right" : "left"} className={i ? "cifra" : ""}>{v}</Table.Td>)}</Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      </Table.ScrollContainer>
    </Card>
  );
}

function descargarCsv(datos) {
  const cabecera = ["fecha", "usuario", "operacion", "modelo", "coste_modelo_usd", "coste_moderacion_usd"];
  const celda = (v) => `"${String(v).replaceAll('"', '""')}"`;
  const lineas = datos.detalle.map((d) => cabecera.map((k) => celda(k === "fecha" ? fechaLocal(d.fecha) : d[k])).join(","));
  descargarTexto(`costes_${datos.mes}.csv`, [cabecera.join(","), ...lineas].join("\n"));
}

export default function Costes() {
  const [mes, setMes] = useState("");
  const { datos, error } = useDatos(`api/costes${mes ? `?mes=${mes}` : ""}`);
  if (error) return <Alert color="red">{error}</Alert>;
  if (!datos) return <Cargando />;

  const cargando = Boolean(mes) && mes !== datos.mes;
  const cifras = [
    ["Total del mes", formatoUsd(datos.total_usd)],
    ["Media por imagen", datos.medio_imagen_usd == null ? "Sin datos" : formatoUsd(datos.medio_imagen_usd)],
    ["Media por edición de texto", datos.medio_edicion_usd == null ? "Sin datos" : formatoUsd(datos.medio_edicion_usd)],
  ];
  return (
    <>
      <CabeceraPagina titulo="Costes" subtitulo={`Gasto en IA desde la app, con los precios de AWS del ${datos.fecha_precios} y sin impuestos.`}>
        <Group gap="xs">
          <ActionIcon variant="default" size="lg" aria-label="Mes anterior" disabled={cargando} onClick={() => setMes(moverMes(datos.mes, -1))}><ChevronLeft size={16} /></ActionIcon>
          <Text size="sm" fw={600} ta="center" miw={140} aria-live="polite">{nombreMes(datos.mes)}</Text>
          <ActionIcon variant="default" size="lg" aria-label="Mes siguiente" disabled={cargando || datos.mes >= datos.mes_actual} onClick={() => setMes(moverMes(datos.mes, 1))}><ChevronRight size={16} /></ActionIcon>
        </Group>
      </CabeceraPagina>

      <SimpleGrid cols={{ base: 1, sm: 3 }} mb="md">
        {cifras.map(([titulo, valor]) => (
          <Card key={titulo} padding="md">
            <Text size="sm" c="dimmed">{titulo}</Text>
            <Title order={2} mt={2}>{valor}</Title>
          </Card>
        ))}
      </SimpleGrid>

      {datos.total_usd === 0 ? (
        <Card className="lienzo"><Text size="sm" c="dimmed">No hay gasto registrado en {nombreMes(datos.mes)}.</Text></Card>
      ) : (
        <>
          <PorDia dias={datos.por_dia} />
          <Grid gutter="md" mt="md">
            <Grid.Col span={{ base: 12, md: 7 }}>
              <Tabla
                titulo="Por operación"
                columnas={["Operación", "Llamadas", "Media (USD)", "Total (USD)"]}
                filas={datos.por_operacion.map((o) => [o.operacion, o.llamadas, cifra(o.medio_usd), cifra(o.coste_usd)])}
              />
            </Grid.Col>
            <Grid.Col span={{ base: 12, md: 5 }}>
              <Tabla
                titulo="Por persona"
                columnas={["Persona", "Imágenes", "Ediciones", "Total (USD)"]}
                filas={datos.por_persona.map((p) => [datos.nombres[p.usuario] || p.usuario, p.imagenes, p.ediciones, cifra(p.coste_usd)])}
              />
            </Grid.Col>
          </Grid>
          <Group justify="space-between" mt="md" gap="sm">
            <Text size="xs" c="dimmed" maw={620}>
              No es la factura de AWS: no incluye las pruebas hechas con scripts, el almacenamiento ni los impuestos.
            </Text>
            <Button variant="default" size="xs" leftSection={<Download size={14} />} onClick={() => descargarCsv(datos)}>Descargar CSV</Button>
          </Group>
        </>
      )}
    </>
  );
}
