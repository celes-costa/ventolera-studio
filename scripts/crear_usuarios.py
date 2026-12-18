"""Da de alta (o actualiza) un usuario de la aplicación.

Se ejecuta en tu equipo, desde la carpeta del proyecto y con el .env
configurado (usa el usuario IAM ventolera-app, que puede escribir en la tabla
de usuarios):

    python scripts/crear_usuarios.py disenador "Lucía (diseño)" disenador

Argumentos: nombre de usuario, nombre visible y rol (administrador,
disenador, redactor o aprobador). La contraseña se pide por teclado y no se
muestra; en la tabla solo se guarda su hash bcrypt.
"""

import sys
from getpass import getpass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ventolera import datos  # noqa: E402
from ventolera.contrasenas import hash_contrasena  # noqa: E402
from ventolera.permisos import ROLES  # noqa: E402


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(1)
    usuario, nombre, rol = sys.argv[1].strip().lower(), sys.argv[2].strip(), sys.argv[3]
    if rol not in ROLES:
        sys.exit(f"Rol no válido. Usa uno de: {', '.join(ROLES)}")

    contrasena = getpass(f"Contraseña para {usuario}: ")
    if len(contrasena) < 10:
        sys.exit("Usa al menos 10 caracteres.")
    if getpass("Repítela: ") != contrasena:
        sys.exit("Las contraseñas no coinciden.")

    existia = datos.obtener_usuario(usuario) is not None
    datos.guardar_usuario({
        "usuario": usuario,
        "nombre": nombre,
        "rol": rol,
        "hash": hash_contrasena(contrasena),
        "activo": True,
        "creado": datos.ahora_utc(),
    })
    datos.registrar_evento("script", "usuario_actualizado" if existia else "usuario_creado",
                           objetivo=usuario, rol=rol)
    print(f"{'Actualizado' if existia else 'Creado'}: {usuario} ({ROLES[rol]})")


if __name__ == "__main__":
    main()
