import { useState } from "react";
import { Alert, Anchor, Button, Modal, PasswordInput, Stack, Text, TextInput, Title } from "@mantine/core";
import { CircleAlert, Info } from "lucide-react";
import { entrar } from "../api.js";
import { normal } from "../util.js";
import { TextoPolitica } from "./UsoResponsable.jsx";

export default function Login({ alEntrar, aviso }) {
  const [usuario, setUsuario] = useState("");
  const [contrasena, setContrasena] = useState("");
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [politica, setPolitica] = useState(false);

  async function enviar(evento) {
    evento.preventDefault();
    if (!usuario.trim() || !contrasena) {
      setError("Escribe el usuario y la contraseña.");
      return;
    }
    setEnviando(true);
    setError("");
    try {
      // "Diseñador" también vale: los usuarios se crean sin tildes ni eñes (I59).
      alEntrar(await entrar(normal(usuario.trim()), contrasena));
    } catch (e) {
      setError(e.message);
      setEnviando(false);
    }
  }

  return (
    <div className="login">
      <section className="login-marca">
        <div className="login-marca-arriba">
          <img src="/logo_claro.svg" alt="Ventolera Studio" width="210" />
          <span className="etiqueta-ia">Imagen generada con IA en esta app</span>
        </div>
        <div>
          <Title order={1} className="login-titulo">Estudio de contenidos de Ventolera Creativa</Title>
          <Text c="noche.2" mt="sm" maw={420}>
            Imágenes con Stability AI y textos con Claude, con revisión y aprobación antes de publicar.
          </Text>
          <Text size="xs" c="noche.3" mt="xl">Agencia ficticia del caso práctico 3.</Text>
        </div>
      </section>

      <section className="login-formulario">
        <form onSubmit={enviar} noValidate style={{ width: "min(380px, 100%)" }}>
          <Stack gap="md">
            <div>
              <Title order={2}>Inicia sesión</Title>
              <Text c="dimmed" size="sm">Usa el usuario que te ha dado la agencia.</Text>
            </div>
            {aviso && <Alert color="cielo" icon={<Info size={18} />}>{aviso}</Alert>}
            <TextInput
              label="Usuario"
              placeholder="p. ej. disenador"
              value={usuario}
              onChange={(e) => setUsuario(e.currentTarget.value)}
              autoComplete="username"
              size="md"
              data-autofocus
              autoFocus
            />
            <PasswordInput
              label="Contraseña"
              value={contrasena}
              onChange={(e) => setContrasena(e.currentTarget.value)}
              autoComplete="current-password"
              size="md"
            />
            {error && <Alert color="red" icon={<CircleAlert size={18} />} role="alert">{error}</Alert>}
            <Button type="submit" size="md" fullWidth loading={enviando}>Entrar</Button>
            <Text c="dimmed" size="xs">
              Al cerrar la pestaña hay que volver a entrar. Antes de usarla, lee las{" "}
              <Anchor component="button" type="button" size="xs" onClick={() => setPolitica(true)}>pautas de uso responsable</Anchor>.
            </Text>
          </Stack>
        </form>
      </section>
      <Modal opened={politica} onClose={() => setPolitica(false)} title="Uso responsable" size="lg">
        <TextoPolitica />
      </Modal>
    </div>
  );
}
