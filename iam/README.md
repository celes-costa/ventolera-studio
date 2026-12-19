# Permisos del usuario `ventolera-app`

`politica_ventolera_app.json` tiene todos los permisos que necesita la app y nada más: leer y escribir en el bucket de la galería, las tablas de DynamoDB que empiezan por `ventolera_` y los modelos de Bedrock que usamos (perfiles `us.` de Stability, de Claude Haiku 4.5 y de Claude Sonnet 4.6, y Claude Haiku 5.5 en Londres por si AWS lo activa).

Se crea como **política administrada por el cliente** llamada `ventolera-app-politica` y se asigna al usuario. No como política en línea: IAM limita a 2.048 caracteres (sin espacios) todas las políticas en línea de un usuario juntas y esta ronda los 2.500, mientras que una administrada admite 6.144 (I11). Los pasos están en el README principal, apartado "Permisos del usuario de la app".

Antes de pegarla hay que cambiar `<ID_CUENTA>` y `<BUCKET>` por los valores reales. La copia rellena no se sube al repositorio.
