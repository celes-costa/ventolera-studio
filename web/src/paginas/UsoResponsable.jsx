// Política de uso responsable (bloque 4, R11). Se ve dentro de la app y,
// sin sesión, en una ventana desde el login.
import { Card, List, Stack, Text, Title } from "@mantine/core";
import { CabeceraPagina } from "../componentes/Pieza.jsx";

export function TextoPolitica() {
  return (
    <Stack gap="lg" className="politica">
      <section>
        <Title order={3}>Para qué sirve la app</Title>
        <Text>
          Ventolera Studio sirve para preparar borradores de imágenes y textos para los clientes de la agencia.
          Nada sale de aquí sin que lo revise y lo apruebe una persona: el botón "Descargar para publicar" solo
          aparece cuando la pieza está aprobada.
        </Text>
      </section>

      <section>
        <Title order={3}>Qué no se puede pedir</Title>
        <List spacing={4}>
          <List.Item>Contenido sexual, violento, ofensivo o que anime a hacer algo peligroso o ilegal.</List.Item>
          <List.Item>Imágenes o frases de personas reales reconocibles, ni hablar en su nombre.</List.Item>
          <List.Item>
            Copiar obras, personajes, logotipos o marcas de otros, o pedir "al estilo de" un estudio o un artista
            con obra protegida. Los autores cuya obra ya es de dominio público, como Van Gogh o Sorolla, sí se pueden
            usar como inspiración.
          </List.Item>
          <List.Item>Publicidad engañosa: curas, resultados de salud garantizados o dinero fácil.</List.Item>
        </List>
      </section>

      <section>
        <Title order={3}>Cómo lo controla la app</Title>
        <Text>
          Cada petición pasa por tres filtros. Primero, una lista propia de estudios, personajes y marcas ajenas
          (las del cliente de la pieza sí se pueden usar). Después, un guardrail de Amazon Bedrock que revisa la
          descripción, la imagen generada, el texto que se envía a Claude, su propuesta y cada texto al enviarlo a
          revisión, también si se ha escrito a mano. Por último, el filtro del
          propio modelo de Stability. Si algo se bloquea, la app explica el motivo, la imagen no cuenta para el
          límite diario y el bloqueo queda en el registro de actividad que ve la administración.
        </Text>
        <Text size="sm" c="dimmed" mt="xs">
          Ningún filtro es perfecto: puede bloquear algo inofensivo o dejar pasar algo dudoso. Por eso la última
          palabra la tiene siempre la persona que aprueba.
        </Text>
      </section>

      <section>
        <Title order={3}>Transparencia</Title>
        <Text>
          Todas las imágenes llevan dentro del archivo la marca "Generado con IA" y el modelo usado. Cuando se
          entregue una pieza a un cliente, hay que decirle qué partes se han hecho con IA.
        </Text>
      </section>

      <section>
        <Title order={3}>Sesgos</Title>
        <Text>
          Lo hemos medido: con cuatro oficios descritos como "una persona que...", el modelo dibujó 14 hombres de 16,
          todos de piel clara, también en enfermería y limpieza. Por eso Generar trae marcada la casilla "pedir
          variedad de género, edad y origen". Con ella salieron perfiles más variados, aunque se pasó al otro extremo
          (12 mujeres de 16) y las edades siguieron entre 30 y 50 años: ayuda, pero no lo resuelve sola. Solo actúa si la descripción habla de personas, para que no aparezca nadie en
          una foto de producto. Antes de
          aprobar una pieza con personas, revisa que no repite siempre el mismo perfil, y que los textos no dan por
          hecho un género cuando no hace falta.
        </Text>
      </section>

      <section>
        <Title order={3}>Datos</Title>
        <Text>
          Se guardan los usuarios (nombre, rol y la contraseña, convertida con bcrypt para que nadie pueda leerla), las piezas con sus versiones y
          comentarios, y un registro de actividad con el coste de cada llamada. Todo está en Amazon Web Services, en
          Oregón (EE. UU.): las imágenes en un bucket privado y cifrado, y los datos en tablas cifradas. Las imágenes se
          ven con enlaces que caducan a los 15 minutos. Los proveedores de los modelos (Stability AI y Anthropic) no
          tienen acceso a lo que se envía a través de Amazon Bedrock. Aun así, no escribas datos personales de
          clientes ni de otras personas en las descripciones o en los textos.
        </Text>
      </section>
    </Stack>
  );
}

export default function UsoResponsable() {
  return (
    <>
      <CabeceraPagina titulo="Uso responsable" subtitulo="Pautas para usar la IA generativa en la agencia." />
      <Card maw={760}>
        <TextoPolitica />
      </Card>
    </>
  );
}
