# API de Ventolera Studio (versión React)

API en Python (FastAPI) para el frontal en React. Corre en AWS Lambda en
Oregón con una URL de función y usa la misma lógica que la app de Streamlit
(paquete `ventolera/`). Decisión y alternativas descartadas en `DECISIONES.md` (D29).

```
Navegador (React en Amplify) ──HTTPS + token──> URL de función de Lambda (api/main.py)
                                                  ├─ Bedrock, DynamoDB y S3 con el rol de IAM de la función
                                                  └─ sin claves de acceso
```

## Rutas de este primer hito

| Ruta | Qué hace |
|---|---|
| `GET /api/salud` | Responde `{"estado": "ok"}` sin tocar AWS |
| `POST /api/login` | Comprueba usuario y contraseña (bcrypt, tabla de usuarios) y devuelve un token de 8 horas |
| `GET /api/yo` | Devuelve el usuario del token (`Authorization: Bearer <token>`) |

## Desplegar desde AWS CloudShell (Oregón)

```bash
cd ventolera-studio && git fetch origin claude/project-thread-mq2j5f && git checkout claude/project-thread-mq2j5f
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
