# Implementación — Mirai Academy

Guía técnica de motores, datos, API local, validación y restricciones operativas. La configuración de Compose corresponde al entorno local académico; no publica servicios a Internet.

## Requisitos

- Windows 10/11, PowerShell y Docker Desktop en ejecución.
- Python 3.12 o posterior para la API.
- Node.js 24 o posterior solo para la evidencia de navegador.

Versiones probadas: PostgreSQL 16.16, MongoDB 8.0.38 y Neo4j 5.26.32 Community, según `docker-compose.yml`.

## Arranque limpio y seguro

Desde la raíz del proyecto:

```powershell
Copy-Item Implementacion/.env.example Implementacion/.env
# En otra máquina, sustituye secretos de desarrollo por valores locales seguros.
docker compose --env-file Implementacion/.env up -d --wait --wait-timeout 240
./Implementacion/evidencia/capturar_fase3.ps1
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -e ./backend
backend/.venv/Scripts/python.exe backend/run.py
```

Con la API en ejecución, abre una tercera terminal y carga los datos demo una sola vez:

```powershell
backend/.venv/Scripts/python.exe Implementacion/evidencia/seed_demo.py
```

La semilla es aditiva y no limpia ni reinicia bases. Las credenciales aleatorias se escriben en `Implementacion/evidencia/demo_access.local.txt`, ignorado por Git. No copies `.env` ni `demo_access.local.txt` a la entrega.

- UI: `http://127.0.0.1:8000/`
- OpenAPI: `http://127.0.0.1:8000/docs`
- Readiness: `http://127.0.0.1:8000/health/ready` (PostgreSQL, MongoDB y Neo4j)
- Liveness: `http://127.0.0.1:8000/health/live`

En Windows, `backend/run.py` usa `SelectorEventLoop` para Psycopg. La API escucha solo en loopback, puerto 8000.

## Motores y artefactos

- `postgresql/001_schema.sql`: tablas, constraints, roles y Outbox.
- `mongodb/001_collections.js`: colecciones, validadores JSON Schema e índices.
- `neo4j/001_constraints.cypher`: unicidad de IDs y slug.
- `../docker-compose.yml`: versiones fijadas, healthchecks, puertos enlazados a loopback y volúmenes para los motores.
- `evidencia/capturar_fase3.ps1`: ejecuta constraints de Neo4j y vuelve a capturar estado/validadores; requiere que Docker Desktop esté accesible.

La tabla de notas se llama `miraiacademy.calificacion`. `SHOW CONSTRAINTS` lista constraints; `SHOW INDEXES` confirma índices `ONLINE`.

## Contrato funcional resumido

La API implementa JWT Bearer con expiración configurable (`JWT_EXPIRATION_MINUTES=120`) y Argon2 para hashes. El estado y el rol se comprueban desde PostgreSQL en las peticiones protegidas.

- Temas, cursos, asignaciones y publicación; inscripción solo a cursos publicados.
- Materiales y entregas con whitelist `.pdf`, `.docx`, `.pptx`, `.txt`, `.md`, `.zip`, `.png`, `.jpg`; máximo 10,000,000 bytes; MIME/contenido validados.
- Archivos en `uploads/{curso_id}/{tipo_recurso}/{uuid}_{nombre_sanitizado}` y metadatos en MongoDB. Descarga autorizada por inscripción o asignación docente.
- Actividades y calificaciones maestras en PostgreSQL; detalle variable de actividades y entregas en MongoDB.
- Una fila de nota por estudiante/actividad; transacción aplica nota común y permite un ajuste individual.
- Neo4j almacena afinidades y redes. `MERGE` con identificadores estables hace idempotentes las proyecciones.

## Recuperación de fallos

Los eventos derivados de transacciones SQL se guardan en `outbox_evento` en la misma transacción PostgreSQL. La API intenta la proyección enseguida; el worker procesa pendientes cada 30 s. Para entregas cuyo dato maestro está en MongoDB, el documento mantiene `estado_grafo` durable y el worker reintenta desde esa evidencia. MongoDB y PostgreSQL no participan en una transacción distribuida conjunta.

La evidencia de fallo parcial apagó Neo4j, confirmó HTTP 200 y evento pendiente, y verificó recuperación posterior: `evidencia/fase4_smoke.txt`.

## Validadores ejecutables

Con motores y API en ejecución:

```powershell
backend/.venv/Scripts/python.exe Implementacion/evidencia/validar_fase4.py
backend/.venv/Scripts/python.exe Implementacion/evidencia/validar_incremento2.py
backend/.venv/Scripts/python.exe Implementacion/evidencia/validar_borde_fase4.py
node Implementacion/evidencia/validar_ui_browser.mjs
```

Los validadores escriben datos y archivos locales. `validar_fase4.py` detiene y reinicia el contenedor Neo4j. La prueba de navegador requiere Edge con depuración remota en puerto 9225 y las credenciales locales; para repetirla, prepara primero un entorno desechable. Resultados existentes: `fase4_smoke.txt`, `incremento2_smoke.txt`, `borde_fase4_smoke.txt`, `fase5_browser_smoke.txt` y `fase6_integral.txt`.

## Datos y almacenamiento

Estados: usuario `activo/inactivo`, curso `borrador/publicado/archivado`, inscripción `activa/completada/baja`. Nota entre 0 y 10; aprobación mínima 7.00. Las ponderaciones activas de un curso no superan 100%.

`uploads/` actualmente está en el disco local del host y fuera de los volúmenes de la base. La entrega académica no define todavía un servicio de archivos/backup de producción. Para despliegue externo, configurar almacenamiento persistente y política probada de backup/restauración.

## Detener servicios

```powershell
docker compose --env-file Implementacion/.env down
```

Esto conserva los volúmenes. `docker compose --env-file Implementacion/.env down -v` los elimina irreversiblemente; usar solo en preparación deliberada de una demostración limpia y cuando los datos sean descartables. Después, levantar los servicios y correr el seed una vez.

## Alcance de despliegue

La configuración entregada permite ejecutar las tres bases en Compose y la API en el host local. No constituye despliegue público endurecido: faltan terminación TLS, gestión de secretos, backup/restore probado de `uploads/`, alertas de Outbox, políticas institucionales de privacidad y prueba de carga concurrente. La evidencia de tiempos de Fase 6 es exploratoria, no un SLA.

## Evidencia de la entrega

- Esquemas y constraints: `evidencia/postgresql.txt`, `mongodb.txt`, `neo4j_constraints.txt`, `neo4j_indexes.txt`.
- API e integración: `evidencia/fase4_smoke.txt`, `incremento2_smoke.txt`, `borde_fase4_smoke.txt`.
- UI: `evidencia/fase5_browser_smoke.txt` y `evidencia/fase5_capturas/`.
- Validación integral/latencia: `evidencia/fase6_integral.txt`.
- Guion y preguntas de defensa: `../Contexto/plan_fase5_interfaz_demo.md`.
