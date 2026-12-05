# Plan de Fase 4 — API, consultas y pruebas de integración

**Estado:** Primer bloque de Fase 4 implementado y validado en ejecucion. Fases 0-3 cerradas; evidencia en `Implementacion/evidencia/`. Los dos incrementos solicitados estan implementados y pasaron smoke integrado; revision final de API pendiente.

## Objetivo

Implementar un backend/API que coordine PostgreSQL, MongoDB y Neo4j para los cuatro flujos priorizados. La interfaz solo hablará con la API; credenciales y conexiones de base permanecerán en el servidor.

## Stack seleccionado y decisiones de ejecución

- Framework: FastAPI (Python), con modelos Pydantic y OpenAPI/Swagger UI.
- Driver PostgreSQL: Psycopg 3 asíncrono (`AsyncConnection`/pool).
- Driver MongoDB: `pymongo` con `AsyncMongoClient`; no usar Motor, cuya fecha de deprecación fue el 14 de mayo de 2026.
- Driver Neo4j: paquete oficial `neo4j` con `AsyncGraphDatabase.driver`.
- Contrato API: REST/JSON.
- Sesion: JWT Bearer HS256 con expiracion de 120 minutos. Recuperacion de cuenta queda pendiente.
- Entorno local confirmado: Docker Compose; PostgreSQL 16.16, MongoDB 8.0.38 y Neo4j 5.26.32 Community.
- La nota mínima aprobatoria oficial es 7.00 y se carga desde `NOTA_MINIMA_APROBATORIA` en configuración externa.
- Confirmar estrategia para archivos persistentes según nube/entorno de demostración.

FastAPI genera `/docs` (Swagger UI) y OpenAPI a partir de los endpoints y modelos. La documentación interactiva permite revisar los flujos durante la demostración.

## Servicios de backend

| Servicio | Responsabilidad principal | Fuente de datos |
|---|---|---|
| Identidad y autorización | Registro público de estudiantes, login, validación de rol/permisos | PostgreSQL |
| Cursos y temas | Gestión docente/admin, catálogo público de cursos publicados, asociación curso-tema | PostgreSQL; proyección `TRATA_SOBRE` en Neo4j |
| Inscripciones | Validar publicación/duplicados y registrar baja/completado | PostgreSQL; proyección `INSCRITO_EN` a Neo4j |
| Materiales | Validar permisos y archivo/link, metadatos y descarga segura | MongoDB + almacenamiento `/uploads` |
| Actividades | Crear fila académica y detalle flexible, validar ponderaciones | PostgreSQL + MongoDB |
| Entregas | Validar actividad, inscripción, autores, archivos y coautoría | PostgreSQL para validaciones; MongoDB maestro del documento |
| Calificaciones | Calificar equipo con nota común dentro de una transacción y permitir ajuste individual | PostgreSQL |
| Recomendaciones y colaboración | Consultar temas/cursos compartidos y coautorías | Neo4j |
| Sincronización | Procesar outbox SQL y entregas Mongo pendientes, reintentar/reconciliar | PostgreSQL/MongoDB → Neo4j |

## Contrato inicial de endpoints propuesto

Los nombres son una propuesta para discutir; no son contrato final.

| Método/ruta | Actor | Operación y resultado |
|---|---|---|
| `POST /auth/registro` | Publico | Crear unicamente cuenta de estudiante y perfil en PostgreSQL. |
| `POST /auth/login` | Publico | Validar credenciales/estado activo y devolver JWT Bearer de 120 minutos. |
| `GET /cursos` | Publico/estudiante | Lista cursos publicados con sus temas. |
| `POST /temas`, `GET /temas` | Administrador | Alta y consulta administrativa de temas. |
| `POST /cursos` | Profesor | Crear curso borrador, asignarlo y asociar temas; evento Outbox proyecta `TRATA_SOBRE`. |
| `POST /cursos/{id}/publicar` | Profesor asignado | Publicar el curso para habilitar catalogo e inscripcion. |
| `POST /cursos/{id}/inscribir` | Estudiante | Inscribirse en curso publicado; Outbox proyecta `INSCRITO_EN`. |
| `POST /courses/{courseId}/materials` | Profesor asignado | Guardar binario/link, metadatos y permisos de lectura. |
| `POST /courses/{courseId}/activities` | Profesor asignado | Crear actividad SQL, detalle Mongo y evento durable para completar ambos lados. |
| `POST /activities/{activityId}/submissions` | Estudiante inscrito | Guardar entrega Mongo con uno o más coautores validados; proyectar colaboración. |
| `POST /submissions/{submissionId}/grade` | Profesor asignado | Aplicar nota común a cada coautor con una transacción PostgreSQL. |
| `PATCH /activities/{activityId}/grades/{studentId}` | Profesor asignado | Ajustar nota individual manteniendo unicidad estudiante/actividad. |
| `GET /recommendations/courses` | Estudiante | Recomendar cursos mediante intereses `Tema` y temas del curso. |
| `GET /collaborations` | Profesor asignado/admin | Consultar red y evidencia agregada desde Neo4j. |
| `GET /sync/status` | Admin | Consultar conteo/estado de eventos pendientes y fallidos; no exponer payloads sensibles. |

## Orden de implementación

1. **Completado:** entorno Python instalado en 3.14; se usa SelectorEventLoop en Windows para Psycopg y health checks comprobaron los tres motores.
2. **Completado:** rutas, seguridad, servicios de integracion y repositorios iniciales estan organizados por modulos.
3. **Completado en caminos validos:** registro, login, tema y guardias de rol ejercidos en smoke; pruebas negativas siguen pendientes.
4. **Completado en caminos validos:** creacion/publicacion de curso, inscripcion y proyeccion Outbox idempotente ejercidas en smoke.
5. Implementar materiales/archivos y actividad SQL + detalle Mongo, con compensación/reintento si el segundo almacén falla.
6. Implementar entrega Mongo, estado `estado_grafo`, creación idempotente de `COLABORO_CON` y reconciliación.
7. Implementar calificación común por equipo en una transacción y ajuste individual; comprobar `UNIQUE(estudiante_id, actividad_id)`.
8. Implementar recomendaciones y consulta de colaboración en Neo4j.
9. Contrato OpenAPI esta disponible mediante `/docs`; documentar errores/casos restantes durante el siguiente incremento.

## Estrategia de eventos y consistencia

- El evento SQL se inserta en la misma transacción que el cambio maestro.
- Tras el commit, la API intenta proyectar inmediatamente con `MERGE`; si falla, el evento permanece `pendiente`.
- El driver Neo4j usa `max_transaction_retry_time=2.0` para que una falla de proyeccion no retenga la respuesta durante el reintento predeterminado de 30 segundos; el Outbox continua la recuperacion.
- El worker ligero consulta pendientes cada 30 segundos, reclama lotes en transacción corta, aplica el cambio idempotente y marca `procesado` solo después de confirmar Neo4j.
- En fallos, incrementa intentos, conserva último error y programa próximo intento; eventos `procesando` vencidos deben volver a `pendiente`.
- Para entregas, el worker relee el documento Mongo vigente, verifica `version` y coautores actuales, y evita aplicar eventos desactualizados.
- No responder como éxito completo si la proyección quedó pendiente; indicar que el dato maestro se guardó y la sincronización continúa.
- Una tarea de reconciliación compara inscripciones/curso-tema SQL y coautores Mongo con las relaciones de Neo4j.

## Estado de pruebas de integracion

| Caso | Resultado esperado / estado |
|---|---|
| Registro/login validos, tema, curso, publicacion, inscripcion y recuperacion de Neo4j | Caminos validos ejecutados y aprobados; login invalido y permisos negativos pendientes. Evidencia: `Implementacion/evidencia/fase4_smoke.txt`. |
| Estudiante intenta crear curso | `403`; no se escribe en ninguna base. |
| Curso en borrador aparece en catálogo | No debe aparecer ni permitir inscripción. |
| Curso publicado con tema e inscripcion | `TRATA_SOBRE` e `INSCRITO_EN` verificados en Neo4j; ambos Outbox procesados. |
| Inscripción duplicada | Rechazo controlado por validación y `UNIQUE`; proyección `INSCRITO_EN` idempotente. |
| Profesor no asignado carga material o califica | `403`; sin escrituras. |
| Archivo aceptado y rechazado | Lista blanca y 10 MB (10,000,000 bytes) aplicados; nombre/ruta segura; Mongo guarda metadatos correctos. |
| Actividad creada con fallo temporal Mongo | Fila SQL queda maestra y evento pendiente; reintento crea un único detalle Mongo. |
| Entrega con autor inválido/no inscrito | Rechazo sin proyectar colaboración. |
| Entrega grupal válida | Documento Mongo conserva coautores; Neo4j registra colaboración con evidencia de entrega. |
| Caída de Neo4j después de escritura maestra | Operación maestra persiste; estado queda pendiente y worker converge al recuperarse Neo4j. |
| Evento entregado más de una vez o fuera de orden | `MERGE` no duplica nodos/aristas; grafo converge con versión vigente. |
| Calificación de equipo | Una fila por integrante con misma nota en una transacción; ajuste individual cambia solo la fila correspondiente. |
| Ponderaciones exceden 100% | API impide publicar/cerrar evaluación y explica el error. |
| Prerrequisito que cierra un ciclo | API rechaza la relación y no escribe en Neo4j. |

## Salida de Fase 4

- API integrada con contrato documentado y permisos aplicados.
- Consultas representativas en los tres motores.
- Evidencia ejecutada para casos válidos, inválidos, reintentos y fallos parciales.
- Registro de defectos/resoluciones y limitaciones antes de iniciar interfaz.

## Referencias de stack

- [FastAPI — First Steps](https://fastapi.tiangolo.com/tutorial/first-steps/) documenta Swagger UI/OpenAPI automáticos.
- [Psycopg 3 — Async support](https://www.psycopg.org/psycopg3/docs/advanced/async.html).
- [MongoDB — PyMongo Async y migración desde Motor](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/reference/migration/).
- [Neo4j Python Driver — Async API](https://neo4j.com/docs/api/python-driver/current/async_api.html).

## Avance y validacion del primer bloque

- `backend/pyproject.toml`: dependencias del servicio y requisito Python 3.12 o posterior.
- `backend/app/core/config.py`: configuracion externa, incluida `NOTA_MINIMA_APROBATORIA`.
- `backend/app/main.py`: conexiones async y endpoints `GET /health/live`, `/health/ready` y `/health`.
- `backend/README.md`: instrucciones locales de instalacion y arranque.
- Login, roles, Outbox y catalogo estan implementados; el smoke cubrio los caminos validos. Los flujos MongoDB, notas y recomendaciones quedan pendientes.

## Incremento implementado: identidad, catalogo e inscripciones

- JWT Bearer aprobado; token HS256, expiracion `JWT_EXPIRATION_MINUTES=120` y hash de contrasena Argon2.
- Contrasena protegida con Argon2 via `pwdlib`; registro publico crea solo estudiantes. Roles de JWT se validan contra PostgreSQL en cada peticion para reconocer cuentas inactivadas.
- Guardias reutilizables: `require_estudiante`, `require_profesor`, `require_admin`.
- Rutas implementadas: `/auth/registro`, `/auth/login`, `GET/POST /temas`, `POST /cursos`, `POST /cursos/{id}/publicar`, `GET /cursos`, `POST /cursos/{id}/inscribir`.
- Curso y evento `curso.temas.proyectar` se confirman en una transaccion PostgreSQL; inscripcion y evento `inscripcion.proyectar` tambien. La proyeccion usa `MERGE` en Neo4j. Worker Outbox revisa cada 30 segundos y reintenta con espera exponencial.
- El contrato completo de la API aun no se ha validado; el primer bloque si paso la prueba smoke documentada en esta seccion.

### Ejecuci?n de verificaci?n (2026-12-04)

- `GET /health` devolvio `ready` con PostgreSQL, MongoDB y Neo4j en `ok`.
- Registro/login JWT, alta administrativa de Tema, alta/publicacion docente de Curso y proyeccion `TRATA_SOBRE` pasaron. La inscripcion y `INSCRITO_EN` tambien pasaron; Outbox quedo `procesado`.
- Con Neo4j detenido, la API respondio HTTP 200, la inscripcion permanecio en PostgreSQL y su Outbox quedo `pendiente`. Al recuperarlo, el worker proceso el evento y creo la relacion.
- Hallazgos corregidos: SelectorEventLoop requerido por Psycopg en Windows; descripcion opcional en el modelo de Tema; reintento de transacciones Neo4j limitado a 2 s.
- Evidencia: `Implementacion/evidencia/fase4_smoke.txt`. El script reproducible `Implementacion/evidencia/validar_fase4.py` genera cuentas y datos locales de smoke y detiene/reinicia Neo4j; las cuentas de prueba permanecen en el volumen local.
- Materiales, entregas grupales, calificaciones, recomendaciones y red de colaboraci?n est?n validados seg?n el smoke del segundo incremento. Los casos adicionales de permisos negativos, fechas l?mite y fallo Mongo durante escritura quedan pendientes de revisi?n final.


## Segundo incremento ejecutado (2026-12-04)

- Validado material PDF con metadata/ruta y descarga autenticada; rechazos de extension, contenido MIME discordante y tamano >10 MB.
- Validada actividad con detalle Mongo sincronizado por Outbox; el intento de exceder 100.00% se rechazo.
- Validadas entrega con dos coautores, verificacion de inscripcion, `COLABORO_CON` con `entrega_ids`, nota comun de 9.50 y ajuste individual a 8.25; SQL conserva filas individuales y el espejo Mongo coincide.
- Validadas consulta de red del curso/estudiante, intereses `INTERESADO_EN`, especialidad `DOMINA_TEMA`, ciclo de prerrequisito rechazado y recomendaciones por interes y tema prerrequisito cubierto.
- Resultado aprobado: `Implementacion/evidencia/incremento2_smoke.txt`; script: `Implementacion/evidencia/validar_incremento2.py`.
- Casos borde adicionales ejecutados: estudiante sin rol de profesor y profesor no asignado reciben 403; entrega fuera de fecha recibe 422; fallo simulado al insertar metadata Mongo elimina el archivo local recien escrito. Evidencia: `Implementacion/evidencia/borde_fase4_smoke.txt`.
