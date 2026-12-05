# Fase 5 — Interfaz de Usuario y Demostración Final

## Objetivo

Mostrar en una interfaz breve los tres almacenes y sus responsabilidades: PostgreSQL como maestro académico, MongoDB para materiales/entregas y Neo4j para intereses/recomendaciones y colaboraciones.

## Tecnología y alcance MVP

- **HTML + CSS + JavaScript sin framework**, servido desde FastAPI (`/` y `/ui/`). Se eligió para este MVP porque evita otra cadena de compilación y permite concentrar la demostración en los flujos de integración. Si el alcance visual crece, React/Vite puede ser una evolución posterior.
- Autenticación JWT Bearer con sesión local del navegador y paneles diferenciados por rol.
- Vista estudiante: catálogo, recomendaciones, inscripción, descarga de recursos, entrega con selección de coautores inscritos, intereses y red personal.
- Vista profesor: cursos asignados, publicación, creación de actividades/materiales, calificación del equipo, ajuste individual y panel de entregas/red.
- Vista administrador: temas oficiales, asignación de `DOMINA_TEMA` y activación/desactivación de cuentas.
- FastAPI expone lecturas auxiliares con autorización para roster, entregas, cursos del profesor y usuarios. PostgreSQL sigue verificando permisos y estado.

## Secuencia de demostración

1. Entrar como estudiante y explorar catálogo/recomendaciones; inscribirse.
2. Abrir el curso, consultar un recurso guardado en MongoDB y enviar una entrega con coautor.
3. Entrar como profesor, revisar la entrega, aplicar nota común y mostrar la red `COLABORO_CON` de Neo4j.
4. Mostrar al administrador los temas y cambiar el estado de una cuenta de prueba.
5. Abrir `/health` para evidenciar PostgreSQL, MongoDB y Neo4j listos.

## Datos de demostración

`Implementacion/evidencia/seed_demo.py` crea dos profesores, cuatro estudiantes, tres temas, dos cursos, prerrequisito, intereses, materiales web y una entrega grupal. Es **aditivo** y genera nuevas cuentas/datos por ejecución. Guarda credenciales aleatorias en `Implementacion/evidencia/demo_access.local.txt`, excluido por `.gitignore`.

No elimina ni reinicia volúmenes. Una limpieza completa requiere decidir qué registros locales se pueden descartar y respaldarlos previamente; por eso no se incluye una operación de borrado implícita en el seed.

## Recorrido de demostración sugerido (6–8 minutos)

1. **0:00–0:45 — Arquitectura y estado:** abrir `/health`; explicar PostgreSQL como fuente académica, MongoDB para documentos/entregas y Neo4j para recomendaciones y relaciones.
2. **0:45–2:00 — Estudiante:** mostrar interés por un tema, la recomendación con el motivo, inscribirse y descargar el material.
3. **2:00–3:00 — Entrega grupal:** seleccionar coautor y enviar; mencionar que MongoDB conserva contenido y coautores y que el Outbox proyecta la colaboración.
4. **3:00–5:00 — Profesor:** revisar la entrega, aplicar nota común, hacer ajuste individual y mostrar en la tabla Neo4j los nombres y el contador `veces_colaborado`.
5. **5:00–6:15 — Administrador:** mostrar temas, prerrequisitos, especialidades y estado de una cuenta.
6. **6:15–7:00 — Cierre técnico:** resumir permisos, reintento del Outbox y salud de los motores; reservar el minuto restante para preguntas o una demostración breve del fallo parcial.

El recorrido automatizado se completó en **26.8 segundos**, pero ese dato mide la ejecución del script del navegador y no el tiempo de exposición oral. El tiempo hablado debe cronometrarse durante el ensayo del equipo.

## Validación visual realizada (2026-12-04, hora local)

- Recorrido integrado en Edge con las credenciales locales de demo: administración de Tema, `PRERREQUISITO_DE`, `DOMINA_TEMA` y cambio de estado; creación/publicación de curso, PDF, actividad, nota grupal y ajuste individual; interés, explicación de recomendación, inscripción, descarga HTTP 200 y entrega grupal.
- La entrega recién enviada apareció en la red del profesor como `COLABORO_CON`; la tabla mostró nombres de estudiantes y el contador de entregas compartidas.
- Vistas medidas a **1440 px** y **390 px**. En las vistas móviles de estudiante, profesor y administrador, `scrollWidth` fue 390 px y no hubo desbordamiento horizontal. Se revisó también el panel del profesor en escritorio.
- Insignias de origen visibles en secciones de la interfaz: PostgreSQL, MongoDB/archivos y Neo4j; las recomendaciones indican si se basan en interés o prerrequisito.
- Evidencia: `Implementacion/evidencia/fase5_browser_smoke.txt` y capturas en `Implementacion/evidencia/fase5_capturas/`.

Capturas representativas:

- [Administrador en móvil](../Implementacion/evidencia/fase5_capturas/administrador-temas-390.png)
- [Recomendaciones en móvil](../Implementacion/evidencia/fase5_capturas/estudiante-recomendaciones-390.png)
- [Red de colaboración del profesor](../Implementacion/evidencia/fase5_capturas/profesor-red-detalle-1440.png)

## Cierre formal

- **Fase 5 aprobada y cerrada por el profesor.** Con ella queda cerrado el desarrollo técnico de Mirai Academy.
- El recorrido completo fue validado con los tres roles y la evidencia automatizada y visual quedó guardada. Los casos borde están en `Implementacion/evidencia/borde_fase4_smoke.txt`.
- Pendientes de puesta en escena, no bloqueantes para el cierre técnico: ensayar el guion hablado dos veces con cronómetro y confirmar persistencia/backups de `/uploads` en el entorno de presentación.
- El seed y el smoke agregan datos. Para el día de defensa, el profesor recomienda empezar con volúmenes locales limpios y ejecutar `seed_demo.py` una sola vez. `docker compose down -v` elimina los volúmenes: hacerlo solo antes de la presentación y cuando se acepte descartar los datos locales actuales; esta acción no se ejecutó durante el cierre.

## Respuestas breves para la defensa

1. **Fuentes maestras:** PostgreSQL conserva identidad, estructura académica, inscripciones, actividades y notas; MongoDB conserva materiales y entregas variables con coautores; Neo4j proyecta entidades transaccionales y es la autoridad de intereses, especialidades, prerrequisitos y colaboraciones.
2. **Fallo de Neo4j:** la escritura maestra se conserva; un evento/estado durable queda pendiente y el worker reintenta la proyección.
3. **Idempotencia:** `MERGE` por IDs estables y evidencia de `entrega_id` impiden duplicar relaciones o incrementar otra vez el contador.
4. **Notas grupales:** PostgreSQL mantiene una fila única por estudiante y actividad; una transacción aplica la nota común al equipo y permite sobrescribir la de un integrante sin modificar las demás.

Durante la defensa, describir el Outbox con precisión: los eventos de cambios en PostgreSQL se guardan transaccionalmente en `Eventos_Outbox`; las entregas Mongo mantienen su propio estado durable de sincronización. No afirmar que una escritura Mongo y una fila Outbox PostgreSQL forman una transacción atómica conjunta.
