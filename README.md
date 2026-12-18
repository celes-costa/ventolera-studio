# Ventolera Studio

Prototipo del caso práctico 3 de la asignatura Generative AI (IEP): una aplicación web para que los diseñadores y redactores de **Ventolera Creativa**, una agencia de marketing ficticia de Valencia, generen imágenes con Stability AI y editen textos con Claude sobre Amazon Bedrock, y luego los comenten y aprueben en un solo sitio.

Todo lo que se cuenta de la agencia (plantilla, clientes, volumen de piezas) son supuestos para el caso.

## Estado

| Bloque | Requisitos | Estado |
|---|---|---|
| 0. Preparación | Estructura, login, permisos | Hecho, a falta de probar con AWS real |
| 1. Generación de imágenes | R1, R2, R3 | Hecho en modo simulado; falta la prueba con Bedrock |
| 2. Edición de contenido | R4, R5, R6 | Pendiente |
| 3. Colaboración | R7, R8, R9 | Matriz de permisos hecha; resto pendiente |
| 4. Ética y seguridad | R10, R11, R12 | Parcial (cifrado, URL prefirmadas, marca "Generado con IA") |
| 5. Despliegue y medición | R13, R14, R15 | Reintentos y límite diario hechos; resto pendiente |

## Cómo funciona

```
Navegador ──HTTPS──> Streamlit (app.py)
                       ├─ Bedrock (us-west-2): Stable Image Core, SD3.5 Large  [y Claude Haiku 5.5 en el bloque 2]
                       ├─ S3 privado, cifrado SSE-KMS: las imágenes
                       └─ DynamoDB cifrado: usuarios, activos y eventos (auditoría y costes)
```

El navegador solo habla con Streamlit. Las credenciales de AWS están en variables de entorno (archivo `.env` en local, secretos de Streamlit en la nube) y nunca llegan al navegador ni al repositorio.

Dos detalles que conviene saber:

- **Las llamadas de pago solo se hacen al pulsar "Generar imagen".** Streamlit vuelve a ejecutar la página con cada clic, así que la llamada a Bedrock está dentro del envío del formulario y el resultado se guarda en la sesión.
- **Modo simulado.** Con `SIMULAR_BEDROCK=1` la app no llama a Bedrock: dibuja una imagen gris con el prompt y no cuesta nada. S3 y DynamoDB sí son reales. Lo usamos mientras AWS verifica la cuenta; en la demo está desactivado.

## Estructura

```
app.py                  Entrada: login y menú según el rol
paginas/                Inicio, Generar imagen, Galería
ventolera/
  config.py             Configuración desde variables de entorno
  permisos.py           Roles y matriz de permisos (R8)
  auth.py               Login con bcrypt
  imagenes.py           Petición a Stability, lectura de la respuesta, modo simulado
  estilos.py            Los 6 estilos como plantillas de prompt (R2)
  datos.py              DynamoDB y S3
  costes.py             Precios de la lista oficial de AWS (18/12/2026)
  aws.py                Clientes de boto3
scripts/
  crear_tablas.py       Crea las tablas de DynamoDB (en CloudShell)
  crear_usuarios.py     Da de alta usuarios de prueba
  prueba_humo.py        Prueba los tres modelos y apunta su coste
iam/politica_ventolera_app.json   Permisos mínimos del usuario de la app
tests/                  Pruebas con pytest (no llaman a AWS)
ITERACIONES.md          Problemas encontrados y cómo se resolvieron
DECISIONES.md           Decisiones con alternativas y motivo
```

## Puesta en marcha

### 1. AWS (una sola vez, con el usuario administrador)

1. **Tablas.** En la consola de AWS, región Oregón (us-west-2), abre CloudShell, sube `scripts/crear_tablas.py` (Actions > Upload file) y ejecuta `python3 crear_tablas.py`. Debe terminar con las cinco tablas en `ACTIVE` y cifrado `KMS ENABLED`.
2. **Permisos del usuario de la app.** En IAM > Users > `ventolera-app` > Add permissions > Create inline policy > JSON, pega el contenido de `iam/politica_ventolera_app.json` cambiando `<ID_CUENTA>` por el ID de la cuenta (12 cifras, sin guiones) y `<BUCKET>` por el nombre del bucket. Nombre de la política: `ventolera-app-minimo`.

### 2. En tu equipo

```bash
git clone https://github.com/celes-costa/ventolera-studio.git
cd ventolera-studio
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env      # en Windows: copy .env.example .env
```

Rellena `.env` con la clave de `ventolera-app`, el nombre del bucket y, mientras Bedrock no dé acceso, `SIMULAR_BEDROCK=1`.

Crea un usuario por rol (la contraseña se pide por teclado y solo se guarda su hash):

```bash
python scripts/crear_usuarios.py admin "Admin" administrador
python scripts/crear_usuarios.py disenador "Lucía (diseño)" disenador
python scripts/crear_usuarios.py redactor "Pablo (redacción)" redactor
python scripts/crear_usuarios.py aprobador "Marta (cuentas)" aprobador
```

Comprueba y arranca:

```bash
pytest
streamlit run app.py
```

### 3. Streamlit Community Cloud

Se despliega desde este repositorio con `app.py` como archivo principal y Python 3.14. En Settings > Secrets van las mismas variables que en `.env`, en formato TOML (`AWS_DEFAULT_REGION = "us-west-2"`), con `SIMULAR_BEDROCK = "0"`.

## Roles y permisos (R8)

| Acción | Administrador | Diseñador | Redactor | Aprobador |
|---|:-:|:-:|:-:|:-:|
| Generar imágenes | Sí | Sí | No | No |
| Ver la galería y descargar | Sí | Sí | Sí | Sí |
| Editar textos con Claude | Sí | No | Sí | No |
| Comentar | Sí | Sí | Sí | Sí |
| Enviar a revisión | Sí | Sí | Sí | No |
| Aprobar o rechazar | No | No | No | Sí |
| Ver costes | Sí | No | No | Sí |
| Gestionar usuarios | Sí | No | No | No |

Las acciones de textos, comentarios, revisión y costes llegan en los bloques 2 a 5, pero la matriz está completa desde el principio y `tests/test_permisos.py` prueba cada celda.

## Matriz de trazabilidad

| Req. | Dónde se cumple | Evidencia | Estado |
|---|---|---|---|
| R1 | `paginas/generar.py`, `ventolera/imagenes.py` | Captura + activo en DynamoDB | Código listo; falta prueba con Bedrock |
| R2 | `ventolera/estilos.py`, formulario de Generar | `tests/test_imagenes.py`; tríptico pendiente | Código listo |
| R3 | `paginas/galeria.py`, `datos.url_firmada` | Captura; prueba de URL caducada pendiente | Código listo |
| R4-R7, R9 | Bloques 2 y 3 | | Pendiente |
| R8 | `ventolera/permisos.py`, comprobación en `datos.guardar_imagen` | `tests/test_permisos.py` (36 celdas) | Hecho para imágenes |
| R10 | Bucket SSE-KMS, tablas con aws/dynamodb, bcrypt, `.env` fuera del repo | `tests/test_auth.py`; capturas de AWS pendientes | Parcial |
| R11 | Metadatos "Generado con IA" en cada PNG | `tests/test_imagenes.py` | Parcial |
| R12, R13, R14 | Bloques 4 y 5 | | Pendiente |
| R15 | Reintentos de botocore, mensajes de error, límite diario | Pendiente de error provocado | Parcial |

## Seguridad

- Las claves de AWS no están en el código ni en el repositorio: `.env` y `.streamlit/secrets.toml` están en `.gitignore` y GitHub tiene activada la protección de push contra secretos.
- El usuario IAM de la app solo puede invocar los modelos elegidos, leer y escribir en el bucket de la galería y en las tablas `ventolera_*`, todo en us-west-2.
- Las contraseñas se guardan con bcrypt. Los errores en el navegador son genéricos y la app no envía estadísticas de uso a Streamlit.
- Al terminar la evaluación se borran la clave de acceso y los usuarios de prueba.
