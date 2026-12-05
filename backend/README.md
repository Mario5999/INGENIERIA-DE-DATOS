# API MiraiAcademy

API REST de MiraiAcademy en FastAPI. Incluye JWT Bearer, autorregistro/login de estudiantes, gestión administrativa básica de temas, creación/publicación de cursos, inscripción y proyección idempotente hacia Neo4j mediante Outbox.

## Requisitos

- Python 3.12 o posterior.
- Motores locales arriba con Docker Compose, usando `Implementacion/.env`.

## Preparación y ejecución

Desde la raíz del repositorio:

```powershell
Copy-Item Implementacion/.env.example Implementacion/.env
python -m venv backend/.venv
backend/.venv/Scripts/python -m pip install -e ./backend
backend/.venv/Scripts/python backend/run.py
```

La configuración lee `Implementacion/.env`. Swagger UI queda en `/docs`; `GET /health/live` informa que el proceso responde y `GET /health/ready` comprueba PostgreSQL, MongoDB y Neo4j, devolviendo `503` si alguna dependencia no está disponible.

En Windows, `backend/run.py` selecciona `SelectorEventLoop`, necesario para el uso asíncrono de Psycopg.

## Rutas iniciales

- `POST /auth/registro`: crea exclusivamente estudiantes y guarda el hash Argon2.
- `POST /auth/login`: valida correo, contraseña y estado activo; devuelve un JWT Bearer con expiración de 120 minutos.
- `POST/GET /temas`: crear/listar temas (solo administrador).
- `POST /cursos`: profesor crea un curso borrador asociado a temas; guarda el evento Outbox en la misma transacción y proyecta `TRATA_SOBRE` con `MERGE`.
- `POST /cursos/{id}/publicar`: profesor asignado publica el curso.
- `GET /cursos`: catálogo público de cursos publicados.
- `POST /cursos/{id}/inscribir`: estudiante activo se inscribe en cursos publicados; proyecta `INSCRITO_EN`.

Si Neo4j no está disponible luego del commit PostgreSQL, la API conserva el dato maestro, devuelve `sincronizacion_grafo: "pendiente"` en las escrituras que proyectan al grafo y el worker reintenta cada 30 segundos con retroceso exponencial.

La elección de JWT Bearer quedó confirmada. La expiración se configura mediante `JWT_EXPIRATION_MINUTES=120`; el secreto `JWT_SECRET_KEY` es local y debe reemplazarse fuera de la demo.

No se deben reutilizar las credenciales de desarrollo local fuera de este entorno.


## Validacion de flujo y recuperacion

Con la API ejecutandose, desde la raiz del proyecto: `backend/.venv/Scripts/python.exe Implementacion/evidencia/validar_fase4.py`. Comprueba `/health`, JWT, tema, curso, publicacion, inscripcion, proyecciones y recuperacion Outbox; detiene y reinicia Neo4j. Solo para la base local: genera cuentas y registros smoke que permanecen en el volumen.

Nota operativa: `max_transaction_retry_time=2.0` limita la espera s?ncrona ante una ca?da de Neo4j; el Outbox conserva reintentos asincr?nicos.


## Segundo incremento de la API

- Materiales: `POST /cursos/{id}/materiales` acepta archivo o enlace; extensiones permitidas, comprobacion de MIME/contenido y maximo 10,000,000 bytes. Archivos van a `uploads/`; MongoDB conserva metadata y ruta relativa. Listado y descarga requieren acceso al curso.
- Actividades: `POST /cursos/{id}/actividades` valida la suma de ponderaciones dentro de una transaccion PostgreSQL y guarda instrucciones, recursos y rubrica en Mongo por evento Outbox; publicar exige que el detalle este sincronizado.
- Entregas: `POST /actividades/{id}/entregas` usa multipart y `coautores` como JSON; todos deben estar activos e inscritos. Mongo conserva entrega y archivos; `estado_grafo` funciona como outbox para el worker.
- Calificaciones: `POST /entregas/{id}/calificar` aplica nota comun a todos en una transaccion SQL; `PATCH /entregas/{id}/calificaciones/{estudiante_id}` permite ajuste individual. PostgreSQL es maestro y Outbox actualiza el espejo Mongo.
- Grafo: `PUT /estudiantes/me/intereses`, `PUT /profesores/me/temas`, `PUT /temas/{id}/prerrequisitos`, `GET /recomendaciones/cursos`, `GET /cursos/{id}/colaboraciones` y `GET /estudiantes/me/colaboraciones`. Reintentos de entrega usan evidencia `entrega_ids` para que `veces_colaborado` no incremente dos veces por el mismo ObjectId.

Para reproducir la verificacion ampliada, ejecutar `backend/.venv/Scripts/python.exe Implementacion/evidencia/validar_incremento2.py` con la API levantada. Genera datos de smoke locales y guarda los resultados en `Implementacion/evidencia/incremento2_smoke.txt`.


## Interfaz MVP

La aplicación sirve el frontend desde `/` (recursos est?ticos bajo `/ui/`). Usa HTML, CSS y JavaScript sin compilación externa. Los paneles requieren login y se adaptan al rol; las solicitudes siguen protegidas por guards y consultas de autorización en la API.

Lecturas auxiliares para la interfaz: `GET /auth/me`, `GET /profesores/me/cursos`, `GET /estudiantes/me/cursos`, `GET /cursos/{id}/estudiantes`, `GET /cursos/{id}/entregas` y `GET /admin/usuarios`; gesti?n de estado por `PATCH /admin/usuarios/{id}/estado`; el administrador asigna especialidades con `PUT /profesores/{id}/temas`.
