import { useState } from "react";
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
          <p className="etiqueta-ia">Fondo generado con IA en esta app</p>
        </div>
        <div>
          <h1>Imágenes y textos de campaña, en un mismo sitio</h1>
          <ul>
            <li>Genera imágenes con Stability AI y mejora textos con Claude.</li>
            <li>Comenta, pide cambios y aprueba cada pieza antes de publicarla.</li>
            <li>Cada imagen lleva la marca "Generado con IA".</li>
          </ul>
          <p className="login-nota">
            Ventolera Creativa es una agencia ficticia del caso práctico 3. Todo lo que genera
            la IA pasa por revisión humana.
          </p>
        </div>
      </section>

      <section className="login-formulario">
        <form onSubmit={enviar} noValidate>
          <h2>Inicia sesión</h2>
          <p className="ayuda">Usa el usuario que te ha dado la agencia.</p>
          {aviso && <p className="alerta alerta-info">{aviso}</p>}
          <label>
            Usuario
            <input
              value={usuario}
              onChange={(e) => setUsuario(e.target.value)}
              placeholder="p. ej. disenador"
              autoComplete="username"
              autoFocus
            />
          </label>
          <label>
            Contraseña
            <input
              type="password"
              value={contrasena}
              onChange={(e) => setContrasena(e.target.value)}
              autoComplete="current-password"
            />
          </label>
          {error && <p className="alerta alerta-error" role="alert">{error}</p>}
          <button className="boton-primario ancho" disabled={enviando}>
            {enviando ? "Entrando..." : "Entrar"}
          </button>
          <p className="ayuda">Al cerrar la pestaña hay que volver a entrar.</p>
        </form>
      </section>
    </div>
  );
}
