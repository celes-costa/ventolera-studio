import { useEffect, useState } from "react";
import { AppShell, Avatar, Burger, Group, NavLink, Stack, Text, UnstyledButton } from "@mantine/core";
import { useDisclosure } from "@mantine/hooks";
import { FileText, Home, Images, KanbanSquare, LogOut, ImagePlus } from "lucide-react";
import { cuandoCaduque, salir, sesionGuardada } from "./api.js";
import { ProveedorApp, useApp } from "./contexto.jsx";
import { useRuta } from "./ruta.js";
import { iniciales, ROLES } from "./util.js";
import Login from "./paginas/Login.jsx";
import Inicio from "./paginas/Inicio.jsx";
import Generar from "./paginas/Generar.jsx";
import Galeria from "./paginas/Galeria.jsx";
import Textos from "./paginas/Textos.jsx";
import Tablero from "./paginas/Tablero.jsx";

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

const MENU = [
  { pagina: "inicio", nombre: "Inicio", icono: Home, seccion: "General" },
  { pagina: "tablero", nombre: "Tablero", icono: KanbanSquare, seccion: "General" },
  { pagina: "generar", nombre: "Generar imagen", icono: ImagePlus, seccion: "Estudio", permiso: "generar_imagen" },
  { pagina: "textos", nombre: "Textos", icono: FileText, seccion: "Estudio", permiso: "ver_textos" },
  { pagina: "galeria", nombre: "Galería", icono: Images, seccion: "Biblioteca", permiso: "ver_galeria" },
];

function Marco({ alSalir }) {
  const { usuario, puede } = useApp();
  const { pagina, id } = useRuta();
  const [abierto, { toggle, close }] = useDisclosure();
  const opciones = MENU.filter((m) => !m.permiso || puede(m.permiso));
  const actual = opciones.some((m) => m.pagina === pagina) ? pagina : "inicio";

  useEffect(close, [pagina, close]);

  let contenido;
  if (actual === "generar") contenido = <Generar />;
  else if (actual === "galeria") contenido = <Galeria abrir={id} />;
  else if (actual === "textos") contenido = <Textos abierto={id} />;
  else if (actual === "tablero") contenido = <Tablero />;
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
          <Burger opened={abierto} onClick={toggle} hiddenFrom="sm" color="white" size="sm" />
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
                active={actual === m.pagina}
                className="lateral-enlace"
              />
            </div>
          ))}
        </Stack>
        <Group gap="sm" wrap="nowrap" className="lateral-pie">
          <Avatar color="cielo" variant="filled" radius="xl" size={36} styles={{ placeholder: { color: "#0a2540" } }}>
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
            onClick={async () => {
              await salir().catch(() => {});
              window.location.hash = "";
              alSalir();
            }}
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
    </AppShell>
  );
}
