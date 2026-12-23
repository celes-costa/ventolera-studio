import { useEffect, useState } from "react";
import { AppShell, Avatar, Badge, Burger, Button, Group, Modal, NavLink, Stack, Text, UnstyledButton } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { FileText, Home, Images, KanbanSquare, LogOut, ReceiptText, ShieldCheck } from "lucide-react";
import { cuandoCaduque, salir, sesionGuardada } from "./api.js";
import { ProveedorApp, useApp } from "./contexto.jsx";
import { alIntentarSalir, hayCambiosSinGuardar, olvidarCambiosSinGuardar, olvidarRecordado, useRuta } from "./ruta.js";
import { iniciales, ROLES } from "./util.js";
import Login from "./paginas/Login.jsx";
import Inicio from "./paginas/Inicio.jsx";
import Generar from "./paginas/Generar.jsx";
import Galeria from "./paginas/Galeria.jsx";
import Textos from "./paginas/Textos.jsx";
import Tablero from "./paginas/Tablero.jsx";
import Costes from "./paginas/Costes.jsx";
import UsoResponsable from "./paginas/UsoResponsable.jsx";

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
  return (
    <ProveedorApp usuario={sesion.usuario}>
      <Marco alSalir={() => setSesion(null)} />
    </ProveedorApp>
  );
}

// Una entrada por tipo de contenido: las dos abren su lista y crear es el botón de
// arriba. Generar imagen es una página dentro de la Galería (I55).
const MENU = [
  { pagina: "inicio", nombre: "Inicio", icono: Home, seccion: "General" },
  { pagina: "tablero", nombre: "Tablero", icono: KanbanSquare, seccion: "General" },
  { pagina: "galeria", nombre: "Galería", icono: Images, seccion: "Contenido", permiso: "ver_galeria" },
  { pagina: "textos", nombre: "Textos", icono: FileText, seccion: "Contenido", permiso: "ver_textos" },
  { pagina: "costes", nombre: "Costes", icono: ReceiptText, seccion: "Seguimiento", permiso: "ver_costes" },
  { pagina: "uso", nombre: "Uso responsable", icono: ShieldCheck, seccion: "Ayuda" },
];

function Marco({ alSalir }) {
  const { usuario, puede, pendientes } = useApp();
  const { pagina, id } = useRuta();
  const [abierto, { toggle, close }] = useDisclosure();
  // Destino al que se quería ir con cambios sin guardar ("salir" = cerrar sesión).
  const [salidaPendiente, setSalidaPendiente] = useState(null);

  useEffect(() => {
    alIntentarSalir(setSalidaPendiente);
    // Recargar o cerrar la pestaña: el navegador muestra su propio aviso.
    const antesDeCerrar = (e) => {
      if (hayCambiosSinGuardar()) e.preventDefault();
    };
    window.addEventListener("beforeunload", antesDeCerrar);
    return () => window.removeEventListener("beforeunload", antesDeCerrar);
  }, []);

  async function cerrarSesion() {
    olvidarCambiosSinGuardar();
    olvidarRecordado();
    await salir().catch(() => {});
    window.location.hash = "";
    alSalir();
  }

  function salirSinGuardar() {
    const destino = salidaPendiente;
    setSalidaPendiente(null);
    olvidarCambiosSinGuardar();
    if (destino === "salir") cerrarSesion();
    else window.location.hash = destino;
  }
  const opciones = MENU.filter((m) => !m.permiso || puede(m.permiso));
  const actual = pagina === "generar" ? (puede("generar_imagen") ? "generar" : "inicio") : opciones.some((m) => m.pagina === pagina) ? pagina : "inicio";
  const marcada = actual === "generar" ? "galeria" : actual;

  useEffect(close, [pagina, close]);

  let contenido;
  if (actual === "generar") contenido = <Generar key={id || "nueva"} desde={id} />;
  else if (actual === "galeria") contenido = <Galeria abrir={id} />;
  else if (actual === "textos") contenido = <Textos abierto={id} />;
  else if (actual === "tablero") contenido = <Tablero />;
  else if (actual === "costes") contenido = <Costes />;
  else if (actual === "uso") contenido = <UsoResponsable />;
  else contenido = <Inicio />;

  return (
    <AppShell
      navbar={{ width: 250, breakpoint: "sm", collapsed: { mobile: !abierto } }}
      header={{ height: 56, collapsed: true }}
      padding={0}
    >
      <AppShell.Navbar className="lateral" p="md">
        <Group justify="space-between" mb="lg">
          <img src="/logo_claro.svg" alt="Ventolera Studio" width={180} />
          <Burger opened={abierto} onClick={toggle} hiddenFrom="sm" color="white" size="sm" aria-label="Cerrar el menú" />
        </Group>
        <Stack gap={2} style={{ flex: 1 }}>
          {opciones.map((m, i) => (
            <div key={m.pagina}>
              {(i === 0 || opciones[i - 1].seccion !== m.seccion) && (
                <Text className="lateral-seccion">{m.seccion}</Text>
              )}
              <NavLink
                href={`#/${m.pagina === "inicio" ? "" : m.pagina}`}
                label={m.nombre}
                leftSection={<m.icono size={18} strokeWidth={1.8} />}
                active={marcada === m.pagina}
                rightSection={m.pagina === "inicio" && pendientes > 0 ? (
                  <Badge size="sm" color="cielo.3" variant="filled" c="noche.9" title={`${pendientes} piezas esperan algo de ti`}>{pendientes}</Badge>
                ) : null}
                className="lateral-enlace"
              />
            </div>
          ))}
        </Stack>
        <Group gap="sm" wrap="nowrap" className="lateral-pie">
          <Avatar color="cielo" variant="filled" radius="xl" size={36} styles={{ placeholder: { color: "#0a2540", background: "var(--mantine-color-cielo-3)" } }}>
            {iniciales(usuario.nombre)}
          </Avatar>
          <div style={{ flex: 1, minWidth: 0 }}>
            <Text fw={600} size="sm" c="white" truncate>{usuario.nombre}</Text>
            <Text size="xs" c="noche.2">{ROLES[usuario.rol]}</Text>
          </div>
          <UnstyledButton
            aria-label="Cerrar sesión"
            title="Cerrar sesión"
            className="lateral-salir"
            onClick={() => (hayCambiosSinGuardar() ? setSalidaPendiente("salir") : cerrarSesion())}
          >
            <LogOut size={18} />
          </UnstyledButton>
        </Group>
      </AppShell.Navbar>

      <AppShell.Main>
        <Group hiddenFrom="sm" className="barra-movil" justify="space-between">
          <img src="/logo_claro.svg" alt="Ventolera Studio" width={150} />
          <Burger opened={abierto} onClick={toggle} color="white" size="sm" aria-label="Abrir el menú" />
        </Group>
        <div className="contenido">{contenido}</div>
      </AppShell.Main>

      <Modal opened={salidaPendiente !== null} onClose={() => setSalidaPendiente(null)} title="Tienes cambios sin guardar" centered zIndex={400}>
        <Text size="sm">Si sales ahora, pierdes lo que has escrito y no has guardado o enviado.</Text>
        <Group justify="flex-end" mt="lg" gap="xs">
          <Button variant="default" onClick={() => setSalidaPendiente(null)} data-autofocus>Seguir editando</Button>
          <Button color="red" onClick={salirSinGuardar}>Salir sin guardar</Button>
        </Group>
      </Modal>
    </AppShell>
  );
}
