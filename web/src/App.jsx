import { useEffect, useState } from "react";
import { cuandoCaduque, salir, sesionGuardada } from "./api.js";
import Login from "./paginas/Login.jsx";
import Inicio from "./paginas/Inicio.jsx";

const ROLES = {
  administrador: "Administrador",
  disenador: "Diseñador",
  redactor: "Redactor",
  aprobador: "Aprobador",
};

function iniciales(nombre) {
  return nombre
    .split(/\s+/)
    .filter((p) => /^\p{L}/u.test(p))
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");
}

export default function App() {
  const [sesion, setSesion] = useState(sesionGuardada);
  const [aviso, setAviso] = useState("");

  useEffect(() => {
    cuandoCaduque(() => {
      setSesion(null);
      setAviso("La sesión ha caducado. Vuelve a entrar.");
    });
  }, []);

  if (!sesion) {
    return <Login aviso={aviso} alEntrar={(s) => { setAviso(""); setSesion(s); }} />;
  }

  const { usuario } = sesion;
  return (
    <div className="marco">
      <aside className="lateral">
        <img src="/logo_claro.svg" alt="Ventolera Studio" className="lateral-logo" />
        <nav className="menu">
          <a className="menu-item activo" href="#/">Inicio</a>
        </nav>
        <div className="lateral-pie">
          <div className="avatar">{iniciales(usuario.nombre)}</div>
          <div>
            <strong>{usuario.nombre}</strong>
            <span>{ROLES[usuario.rol]}</span>
          </div>
          <button
            className="boton-terciario"
            onClick={async () => {
              await salir().catch(() => {});
              setSesion(null);
            }}
          >
            Cerrar sesión
          </button>
        </div>
      </aside>
      <main className="contenido">
        <Inicio usuario={usuario} />
      </main>
    </div>
  );
}
