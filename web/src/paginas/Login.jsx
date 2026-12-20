import { useState } from "react";
import { Alert, Button, List, PasswordInput, Stack, Text, TextInput, Title } from "@mantine/core";
import { CircleAlert, Info } from "lucide-react";
import { entrar } from "../api.js";

export default function Login({ alEntrar, aviso }) {
  const [usuario, setUsuario] = useState("");
  const [contrasena, setContrasena] = useState("");
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(evento) {
    evento.preventDefault();
    if (!usuario.trim() || !contrasena) {
      setError("Escribe el usuario y la contraseña.");
      return;
    }
    setEnviando(true);
    setError("");
    try {
      alEntrar(await entrar(usuario.trim().toLowerCase(), contrasena));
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
          <span className="etiqueta-ia">Fondo generado con IA en esta app</span>
        </div>
        <div>
          <Title order={1} className="login-titulo">Imágenes y textos de campaña, en un mismo sitio</Title>
          <List spacing={6} c="noche.2" mt="md">
            <List.Item>Genera imágenes con Stability AI y mejora textos con Claude.</List.Item>
            <List.Item>Comenta, pide cambios y aprueba cada pieza antes de publicarla.</List.Item>
            <List.Item>Cada imagen lleva la marca "Generado con IA".</List.Item>
          </List>
          <Text size="sm" c="noche.3" mt="xl">
            Ventolera Creativa es una agencia ficticia del caso práctico 3. Todo lo que genera la IA pasa por
            revisión humana.
          </Text>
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
            <Text c="dimmed" size="xs">Al cerrar la pestaña hay que volver a entrar.</Text>
          </Stack>
        </form>
      </section>
    </div>
  );
}
