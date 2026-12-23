# API de Ventolera Studio (versión React)

API en Python (FastAPI) para el frontal en React. Corre en AWS Lambda en
Oregón con una URL de función y usa la misma lógica que la app de Streamlit
(paquete `ventolera/`). Decisión y alternativas descartadas en `DECISIONES.md` (D29).

```
Navegador (React en Amplify) ──HTTPS + token──> URL de función de Lambda (api/main.py)
                                                  ├─ Bedrock, DynamoDB y S3 con el rol de IAM de la función
                                                  └─ sin claves de acceso
```

## Rutas

Todas salvo `salud` y `login` piden el token en `Authorization: Bearer <token>`. Cada pieza llega con lo que el usuario puede hacer con ella (`acciones`, `me_toca`, `turno`, `puede_descargar`...), calculado con `ventolera/revision.py`, y la API lo vuelve a comprobar cuando actúa.

| Ruta | Qué hace | Requisito |
|---|---|---|
| `GET /api/salud` | Responde `{"estado": "ok"}` sin tocar AWS | |
| `POST /api/login`, `POST /api/logout`, `GET /api/yo` | Login con bcrypt y token de 8 horas | R8, R10 |
| `GET /api/config` | Estilos, formatos, modelos, precios, operaciones de Claude y permisos del rol | |
| `GET /api/inicio` | Piezas, cupo de imágenes del día y, para admin y aprobador, gasto y actividad de hoy | R9, R13 |
| `GET /api/costes?mes=AAAA-MM` | Gasto del mes por día, operación y persona; solo admin y aprobador (403 al resto) | R13 |
| `GET /api/piezas`, `GET /api/piezas/{id}` | Listas (Tablero, Galería, Textos) y ficha con comentarios y versiones. Cada imagen trae `url` (original) y `miniatura` (para listas). En una imagen rehecha, `anterior` trae la devuelta y sus comentarios | R3, R6, R9 |
| `GET /api/piezas/{id}/descarga` | Descarga para publicar, solo si está aprobada. El archivo lleva cliente, título y formato (o versión), y la descarga queda en la actividad de la pieza | R11 |
| `POST /api/imagenes` | Pasa la descripción (y la referencia) por el filtro propio y el guardrail, genera con Stability (Control Structure, o Style Guide si llega referencia), revisa la imagen con el guardrail, marca "Generado con IA" y guarda en S3. Un bloqueo es 422 con `bloqueo: true`. Con `sustituye_a` la imagen queda enlazada con la devuelta que rehace | R1, R2, R11, R12, R14 |
| `POST /api/textos` | Crea un texto con su v1 | R4 |
| `POST /api/textos/{id}/claude` | Propuesta de Claude con avisos de R5 y comparación; el guardrail revisa el texto enviado y la propuesta (422 si bloquea); no guarda nada | R4, R5, R12 |
| `POST /api/textos/{id}/aceptar` | Guarda la propuesta (llega firmada, no se puede alterar) | R6 |
| `POST /api/textos/{id}/versiones`, `.../revertir`, `.../descartar` | Edición manual, reversión y registro del descarte | R6, R7 |
| `PUT /api/textos/{id}/ajustes` {tono, marcas} | Guarda el tono y los nombres protegidos del texto (422 en revisión, 403 sin permiso) | R4, R5 |
| `GET /api/textos/{id}/comparar?antes=&despues=` | Comparación palabra a palabra de dos versiones | R6 |
| `POST /api/piezas/{id}/borrar` {estado, version} | Borra una pieza en borrador o con cambios pedidos (autor o admin); 409 si ha cambiado | R7, R9 |
| `POST /api/piezas/{id}/estado` | Al enviar un texto, antes pasa por el guardrail (422 con `bloqueo: true` si lo para, 502 si no responde). Enviar, retirar, aprobar, pedir cambios o deshacer la aprobación (`deshacer_aprobacion`, solo el aprobador) con la vista que tenía el usuario (409 si cambió) | R7, R9, R12 |
| `POST /api/piezas/{id}/comentarios`, `.../comentarios/resolver`, `PUT .../encargo` | Comentarios y encargo del cliente. El encargo solo se cambia en borrador o con cambios pedidos (422 si no, 409 si el estado cambió mientras tanto) | R9 |

Errores: 401 sin sesión, 403 sin permiso, 409 conflicto con otra sesión, 422 regla de revisión o filtro de Stability, 429 límite diario, 502 error de Bedrock.

## Desplegar desde AWS CloudShell (Oregón)

```bash
cd ventolera-studio && git pull
bash api/desplegar.sh <bucket-de-la-galeria>
```

El script descarga las dependencias compiladas para Lambda (Python 3.14),
copia `api/` y `ventolera/` y lanza AWS SAM, que crea la función
`ventolera-api`, su URL y su rol con la política `ventolera-app-politica`.
La clave que firma los tokens se genera la primera vez en `~/.ventolera_jwt`
y nunca va al repositorio. Todo queda en la pila de CloudFormation
`ventolera-api`, que se borra entera con `sam delete --stack-name ventolera-api`.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest tests/test_api.py
```

## Frontal (carpeta `web/`)

React + Vite, publicado en AWS Amplify Hosting con `amplify.yml`. La URL de la API va en la variable `VITE_API_URL` de Amplify. En local: copiar `web/.env.example` como `web/.env.local`, `npm install` y `npm run dev`.
