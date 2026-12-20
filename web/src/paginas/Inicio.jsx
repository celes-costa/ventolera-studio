import { useEffect, useState } from "react";
import { llamar } from "../api.js";

// Primera versión de Inicio: comprueba que el frontal llega a la API con el
// token. El diseño completo (Cómo va el trabajo, Esperan algo de ti) llega en
// el siguiente paso.
const ESTADOS = [
  ["borrador", "Borrador"],
  ["en_revision", "En revisión"],
  ["rechazado", "Cambios pedidos"],
  ["aprobado", "Aprobado"],
];

export default function Inicio({ usuario }) {
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    llamar("api/inicio").then(setDatos).catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <section className="hero">
        <p className="hero-seccion">Inicio</p>
        <h1>Hola, {usuario.nombre.split(" ")[0]}</h1>
        <p>Versión en React conectada a la API en AWS Lambda.</p>
      </section>

      {error && <p className="alerta alerta-error">{error}</p>}
      {!datos && !error && <p className="cargando">Cargando...</p>}
      {datos && (
        <section className="tarjeta">
          <h2>Cómo va el trabajo</h2>
          <div className="leyenda">
            {ESTADOS.map(([clave, nombre]) => (
              <span key={clave} className={`chip chip-${clave}`}>
                {nombre} <b>{datos.piezas.filter((p) => p.estado === clave).length}</b>
              </span>
            ))}
          </div>
          {datos.cuota && (
            <p className="ayuda">
              Imágenes generadas hoy: {datos.cuota.usadas} de {datos.cuota.limite}.
            </p>
          )}
        </section>
      )}
    </>
  );
}
