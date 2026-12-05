# Evidencia de Fase 3

Ejecuta `capturar_fase3.ps1` después de levantar los servicios con Docker Compose. El archivo `mongodb_check.js` emite la información del validador aplicado. El capturador crea/actualiza las constraints Neo4j y guarda:

- `postgresql.txt`: tablas del schema y descripción de `calificacion`, incluyendo rango y unicidad.
- `mongodb.txt`: colecciones con validador `$jsonSchema` aplicado.
- `neo4j_constraints.txt`: constraints de identidad.
- `neo4j_indexes.txt`: estado de índices asociados a constraints; deben aparecer `ONLINE`.
- `compose_status.txt`: estado de los contenedores.

Los archivos se generan al ejecutar el script y no se inventan como capturas de ejemplo.


## Validacion inicial de Fase 4

- `fase4_smoke.txt`: resultados del flujo API/Outbox y recuperacion ante fallo parcial de Neo4j.
- `validar_fase4.py`: script reproducible; requiere API en `127.0.0.1:8000`, Compose y dependencias de `backend/.venv`. Genera datos smoke locales y detiene/reinicia Neo4j.


## Verificacion del segundo incremento

- `validar_incremento2.py`: prueba integrada de materiales (whitelist, MIME y tamano), actividades y suma de ponderaciones, entrega grupal, Outbox/Neo4j, calificaciones, intereses, DOMINA_TEMA, prerrequisitos, recomendaciones y consultas de colaboracion.
- `incremento2_smoke.txt`: resultado aprobado de esa ejecucion. La prueba genera cuentas, cursos, archivos y calificaciones locales que permanecen en los motores y en `uploads/`.
