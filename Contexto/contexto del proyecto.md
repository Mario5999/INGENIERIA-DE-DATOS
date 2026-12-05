# Contexto del proyecto

## Fuente y estado

- Guía revisada: `Guia_Proyecto_Final_Bases_Datos.pdf` (15 páginas), de la Universidad Politécnica de Chiapas, proyecto final 2026.
- Brief recibido: **MiraiAcademy**, plataforma de gestión académica y aprendizaje colaborativo.
- La aplicación, problema, perfiles de usuario, alcance inicial y responsabilidades tentativas de las tres bases ya están descritos.
- El usuario confirma que el desarrollo empezará desde cero; las tecnologías y decisiones de diseño aún no están seleccionadas.
- El brief se toma como propuesta inicial, no como especificación aprobada ni como modelo definitivo.
- Nueva indicación del profesor comunicada por el usuario: Neo4j debe incluir también un nodo **Tema** relacionado con el dominio; el login debe gestionarse en la base relacional. La definición de las relaciones de Tema y los detalles de cuentas/autenticación siguen pendientes.
- No se ha compartido código fuente de una aplicación existente.
- Se creó [MIRA.agent.md](../Agente/MIRA.agent.md), perfil de agente llamado MIRA (Moderadora e Investigadora de Requisitos Académicos), para que el otro agente adopte el papel de levantadora de requisitos. Esperar sus respuestas antes de volver a preguntar o cerrar decisiones.
- Se preparó [respuesta_preliminar_para_MIRA.md](../Agente/respuesta_preliminar_para_MIRA.md) con análisis y recomendaciones del asistente basados en el brief. Son propuestas no confirmadas; no deben registrarse como decisiones del usuario.
- Se creó [plan_trabajo_miraiacademy.md](./plan_trabajo_miraiacademy.md) con validación frente a la guía, brechas y plan por fases. Valida la propuesta, no código ni una implementación existente.

## Brief recibido: MiraiAcademy

**Eslogan:** “Donde el conocimiento crea conexiones”. El nombre combina *Mirai* (futuro) y *Academy*.

**Problema:** la información académica está dispersa entre sistemas y formatos, lo que dificulta administrar cursos, materiales, actividades y colaboración.

**Objetivo:** centralizar la gestión de cursos, estudiantes, recursos y relaciones de colaboración en una plataforma que integre tres modelos de datos.

**Usuarios y funciones:**

- **Estudiante:** registrarse, inscribirse, consultar materiales, entregar actividades, colaborar y consultar su progreso.
- **Profesor:** crear cursos, administrar materiales y actividades, revisar entregas, evaluar y analizar colaboración.
- **Administrador:** gestionar usuarios y cursos, supervisar la plataforma y consultar estadísticas.

**Alcance incluido:** estudiantes, profesores, cursos, inscripciones, calificaciones, materiales, entregas y análisis de colaboración mediante una API.

**Exclusiones:** videollamadas, chat en tiempo real, facturación, pagos y LMS empresariales complejos.

## Responsabilidades propuestas para las bases

- **Relacional (PostgreSQL 15 o 16, seleccionado):** estudiantes, profesores, cursos, inscripciones, calificaciones, actividades y login; fuente oficial para datos académicos transaccionales.
- **Documental (MongoDB):** tareas, evidencias, materiales, comentarios y portafolios; fuente oficial de esos documentos.
- **Grafo (Neo4j):** relaciones académicas y redes de colaboración; nodos Estudiante, Profesor, Curso y Tema; el profesor indicó que Tema debe estar conectado al dominio. Relaciones propuestas en el brief: `COLABORA_CON`, `INSCRITO_EN`, `IMPARTE` y `PARTICIPA_EN`. Aún falta precisar las relaciones de Tema.
- El brief propone React/Next.js, Node.js/Express, Git/GitHub y Docker. La selección final aún no está confirmada.
- El modelo relacional inicial contiene ESTUDIANTE, PROFESOR, CURSO, INSCRIPCION y CALIFICACION. El modelo documental propone Portafolios y Materiales. Ambos son borradores, no esquemas finales.
- Al inicio quedaron sin decidir el motor relacional, las relaciones de Tema, autenticación detallada, fuentes de verdad y almacenamiento de archivos. Las decisiones posteriores registradas abajo resuelven el motor, responsabilidades y relaciones principales; siguen pendientes detalles de permisos y despliegue.

## Revisión inicial frente a la guía

La propuesta sí delimita un dominio y usuarios, identifica operaciones útiles para cada modelo y describe un flujo de aplicación única. El análisis de colaboraciones aporta una razón concreta para el grafo. Antes de implementar o congelar los modelos conviene precisar:

1. Qué acción de la aplicación crea una relación `COLABORA_CON` (por ejemplo, una participación verificable en una actividad); el chat está expresamente excluido.
2. Si inscripciones e impartición se mantienen oficialmente en el modelo relacional y se proyectan al grafo para análisis; definir cómo se sincronizan y cómo se detectan fallos parciales.
3. Qué representa `PARTICIPA_EN` y cómo se diferencia de `INSCRITO_EN`, para evitar relaciones duplicadas con el mismo significado.
4. Si tareas, comentarios y evidencias son funcionalidades del primer alcance y qué estructura/documentación requieren.
5. Si los archivos se almacenarán como archivos binarios o en un servicio de almacenamiento, y qué metadatos/URL quedarán en MongoDB.
6. Elegir PostgreSQL o MySQL y concretar las operaciones prioritarias de la primera versión.
7. Definir qué significa **Tema** en el dominio y cómo se relaciona con cursos, estudiantes o profesores.
8. Definir los detalles de login en la base relacional: cuentas/roles y permisos; nunca almacenar contraseñas en texto plano.

## Respuesta preliminar para MIRA

El asistente preparó una respuesta de apoyo basada en el brief, guardada en [respuesta_preliminar_para_MIRA.md](../Agente/respuesta_preliminar_para_MIRA.md). En resumen, propone —sin aprobación del usuario— cuatro flujos iniciales: gestión de cursos y usuarios; inscripción y consulta de materiales; actividades, entregas y calificaciones; colaboración grupal con análisis en el grafo.

La respuesta recomienda colaboración derivada de una actividad grupal verificable; base relacional como fuente oficial de hechos académicos transaccionales, MongoDB para contenido y evidencias, y Neo4j para análisis/proyecciones; almacenamiento externo de archivos con metadatos en MongoDB; y PostgreSQL como opción inicial. Todo sigue pendiente de confirmación, en especial porque la asignación del grafo como fuente de verdad en el brief puede entrar en conflicto con la autoridad relacional sobre inscripciones.

## Requisitos nuevos indicados por el profesor

- **Neo4j:** además de Estudiante, Profesor y Curso, debe existir un nodo **Tema** conectado con el dominio. Que Tema forme parte del grafo es un requisito informado; los tipos de relación, dirección, propiedades y casos de consulta aún no están definidos.
- **Base relacional:** el login debe estar en la base relacional. Falta precisar si se gestionarán cuentas para los tres roles, cómo se vinculan con Estudiante/Profesor/Administrador y los permisos. Por seguridad, cualquier contraseña debe almacenarse con hash seguro, nunca en texto plano; esto es una condición técnica recomendada para la implementación.

## Objetivo que establece la guía

Diseñar, implementar y validar **una sola aplicación funcional e integrada** que resuelva un problema concreto usando, con responsabilidades justificadas:

- **Base relacional:** registros estructurados, transacciones, restricciones e integridad referencial.
- **Base documental:** documentos, información anidada o atributos de estructura flexible.
- **Base de grafos:** entidades conectadas, relaciones explícitas, recorridos o patrones.

Las tres bases no deben ser ejercicios aislados ni almacenar los mismos datos sin una razón. La interfaz se comunica con el backend/API; no accede directamente a las bases.

## Requisitos para definir la aplicación

La propuesta debe precisar:

1. Nombre y problema concreto.
2. Usuarios y necesidades.
3. Objetivo general y alcance (incluyendo exclusiones).
4. Operaciones principales.
5. Datos, entidades, documentos y relaciones necesarios.
6. Justificación funcional de cada modelo, con operaciones o consultas de ejemplo.

Prueba clave: si se elimina uno de los modelos, debe perderse una capacidad importante o resultar claramente menos adecuada.

## Decisiones de datos e integración

- Elaborar una matriz que asigne datos y operaciones a cada base.
- Definir la fuente de verdad de cada dato replicado, por qué se replica, cómo se sincroniza y cómo se resuelven fallos parciales o inconsistencias.
- Diseñar backend/API con servicios y repositorios separados para las tres bases.
- Documentar consultas, entradas, validaciones, salidas, errores y resultados esperados.
- Probar las bases por separado y también flujos integrados de extremo a extremo.

## Etapas sugeridas por la guía

1. Definición de la aplicación.
2. Modelado conceptual y lógico de los tres modelos.
3. Arquitectura y selección tecnológica.
4. Diseño físico (esquemas, índices y restricciones).
5. Implementación reproducible y carga de datos.
6. Consultas y pruebas por base.
7. Backend e integración.
8. Interfaz de usuario.
9. Validación integral (incluye conectividad, integridad, consistencia, errores y rendimiento básico).
10. Documentación, instalación y demostración.

## Entregables finales

1. Propuesta de aplicación.
2. Modelado de datos y diccionario.
3. Arquitectura, tecnologías, fuente de verdad y sincronización.
4. Implementación reproducible de las tres bases.
5. Catálogo de operaciones y consultas con evidencia.
6. Backend/API y contrato.
7. Aplicación integrada con flujos de los tres modelos.
8. Pruebas, documentación, configuración de ejemplo sin credenciales reales y despliegue/demostración.

## Forma de trabajo acordada

Avanzar paso a paso: revisar el material disponible, proponer la etapa inmediata, confirmar datos o decisiones necesarias con el usuario, y registrar los requisitos y acuerdos aquí. No asumir detalles todavía pendientes ni empezar a implementar antes de completar la definición y el modelado acordados.

El usuario pidió que se mantengan actualizados tanto la memoria del agente (`Agente/memoria_agente.json`) como este contexto durante el trabajo. Registrar las decisiones confirmadas, pendientes, cambios de alcance y avances relevantes conforme ocurran.

## Seguimiento actual — Fase 0

- **Estado:** cerrada con lineamientos académicos recibidos del profesor en el texto compartido por el usuario. Se autoriza pasar a revisar el modelo de datos.
- **Regla de registro:** los lineamientos y el orden del MVP se registran como acordados para el diseño; las recomendaciones explícitamente opcionales siguen sin ser selección tecnológica definitiva.

### Alcance y prioridades del MVP recibidos

Orden acordado para los cuatro flujos:

1. Autenticación y gestión básica de cursos con asignación de temas.
2. Inscripciones.
3. Gestión de materiales y entregas.
4. Consulta de colaboraciones y recomendaciones.

### Lineamientos académicos para el diseño

- **Colaboración explícita:** dos o más estudiantes figuran como coautores de una entrega o proyecto; esa evidencia debe generar una relación `COLABORO_CON` en Neo4j.
- **Afinidad implícita:** estudiantes comparten cursos o intereses de Tema.
- **Fuente relacional maestra:** usuarios, roles, cursos, inscripciones, asignaciones de profesores y calificaciones.
- **Neo4j:** proyección de nodos `Estudiante`, `Profesor` y `Curso` para consultas de red; autoridad de las relaciones `INTERESADO_EN`, `DOMINA_TEMA`, `COLABORO_CON` y `PRERREQUISITO_DE`.
- **Proyección adicional:** `INSCRITO_EN` se copia de SQL a Neo4j para recomendaciones por cursos compartidos; SQL conserva la autoridad de inscripciones.
- **Tema:** SQL es fuente maestra del catálogo y `Curso_Tema`; Neo4j proyecta `Curso-[:TRATA_SOBRE]->Tema`. Neo4j conserva `Estudiante-[:INTERESADO_EN]->Tema` y `Profesor-[:DOMINA_TEMA]->Tema`.
- **Cuentas:** roles Estudiante, Profesor y Administrador; estudiantes pueden autorregistrarse; las cuentas de profesor y administrador las crea un administrador o se precargan para la demostración; cada cuenta tiene un rol.
- **Archivos:** propuesta académica de guardar binarios localmente en el servidor API y metadatos/referencias en MongoDB. GridFS no se recomienda salvo que el equipo ya lo domine.
- **Motor relacional:** PostgreSQL versión 15 o 16 seleccionado oficialmente por el profesor.
- **Actualización de Fase 2:** las actividades de tipo tarea/proyecto entregable entran al MVP y `PRERREQUISITO_DE` conecta Tema con Tema sin ciclos.
- **Calificación grupal:** una fila por estudiante/actividad; nota común por defecto y posibilidad de ajuste individual.
- **Demostración sugerida:** profesor inicia sesión, crea un curso sobre Grafos y publica una guía; estudiantes interesados reciben recomendación, se inscriben y consultan la guía; dos presentan una entrega conjunta que crea `COLABORO_CON`; el profesor consulta la red.

### Pendientes operativos y de despliegue

- Definir cardinalidad docente-curso y campos obligatorios de perfiles.
- Elegir nota mínima aprobatoria entre 6.00 y 7.00.
- Confirmar despliegue persistente y backups del almacenamiento local `/uploads`.
- Establecer límites de reintentos, alertas y secretos externos.
- La Fase 1 quedó aprobada: SQL es maestro de Tema y Curso_Tema; la relación profesor-tema se llama `DOMINA_TEMA`; MongoDB guarda entregas/coautores y su evidencia genera `COLABORO_CON`; las calificaciones oficiales siguen en SQL.
- La sincronización debe ser idempotente, con `MERGE` en Neo4j y evento/estado durable pendiente que permita reintento y reconciliación si falla una proyección.
- El modelo conceptual y sus decisiones posteriores están en [modelo_conceptual_miraiacademy.md](./modelo_conceptual_miraiacademy.md).
- El borrador de Fase 2 está en [diseno_logico_fase2_miraiacademy.md](./diseno_logico_fase2_miraiacademy.md): incluye el enlace SQL–Mongo para actividades, referencias de calificaciones, el modelo de grafo y recuperación ante fallos.
- Nota grupal resuelta: nota común como comportamiento base; cada estudiante conserva su fila única por actividad y el profesor puede modificar una individualmente. La API aplica la nota común a todos los coautores en una transacción PostgreSQL.
- La Fase 2 se considera aprobada según la confirmación del profesor. Los scripts de Fase 3 reflejan estados/permisos, escala, límites y eventos; se aplicaron en Compose y la evidencia reproducible está en `Implementacion/evidencia/`.
- FastAPI queda seleccionado para el backend REST; el umbral aprobatorio oficial es 7.00 y se configura como `NOTA_MINIMA_APROBATORIA`.
- Fase 4 iniciada con backend FastAPI; el primer bloque fue validado en ejecucion. Evidencia: `Implementacion/evidencia/fase4_smoke.txt`.

## Próximo paso

Los dos incrementos de Fase 4 pasaron pruebas smoke con los motores reales: fallo parcial Outbox, archivos, actividades, entregas grupales, calificaciones, colaboracion y recomendaciones. Evidencia en `Implementacion/evidencia/fase4_smoke.txt` e `incremento2_smoke.txt`.


### Avance Fase 4 (2026-12-04)

- JWT Bearer aprobado con `JWT_EXPIRATION_MINUTES=120`; secreto externo `JWT_SECRET_KEY` y hash de contrasena Argon2.
- `backend/` implementa registro/login, verificacion de cuenta activa y guards por rol estudiante/profesor/administrador.
- Catalogo inicial: alta/listado administrativo de temas, creacion de curso por profesor, publicacion por docente asignado y lista publica de publicados.
- Inscripcion estudiantil solo a curso publicado; la escritura SQL y el evento Outbox son atomicos.
- Outbox inmediato y worker cada 30 s proyectan `TRATA_SOBRE` e `INSCRITO_EN` con `MERGE`; ante falla, la API deja la sincronizacion pendiente.
- Los dos incrementos priorizados de la API fueron implementados y pasaron smoke integrado: archivos/actividades, entregas grupales/calificaciones, colaboracion y recomendaciones. Evidencia en `Implementacion/evidencia/incremento2_smoke.txt`.

### Fase 4: segundo incremento implementado y probado (2026-12-04)

- Materiales con whitelist, deteccion MIME, maximo 10 MB, almacenamiento local y metadata Mongo; descarga autorizada.
- Actividades maestras en PostgreSQL con ponderaciones totales <=100%; detalle en Mongo entregado mediante Outbox durable y estados de sincronizacion.
- Entregas Mongo con coautores verificados en SQL; proyeccion idempotente de `COLABORO_CON` por pares, evidencia ObjectId y contador sin doble incremento al reintentar.
- Calificacion comun SQL por estudiante y ajuste individual; Outbox actualiza espejo de calificaciones en Mongo.
- Intereses, especialidades, prerrequisitos sin ciclos, recomendaciones y consulta de red implementados en Neo4j.
- Pruebas smoke ampliadas pasaron; evidencia en `Implementacion/evidencia/incremento2_smoke.txt`. Revision final de API pendiente.


### Cierre de casos borde y arranque de Fase 5 (2026-12-04)

- `Implementacion/evidencia/validar_borde_fase4.py` pasó contra la API local: acceso indebido por estudiante (crear curso/calificar) y profesor no asignado (calificar) devuelven 403; entrega fuera de fecha devuelve 422; fallo Mongo simulado tras persistir archivo deja cero archivos huérfanos. Resultado: `Implementacion/evidencia/borde_fase4_smoke.txt`.
- El contrato de fecha límite vencida se ajustó a HTTP 422 para coincidir con el rango de respuesta aprobado.
- Fase 4 aprobada en su núcleo funcional y con los casos borde ejecutados.
- Fase 5 comenzó con interfaz HTML/CSS/JavaScript estática servida por FastAPI, separada en paneles por rol. Endpoints auxiliares: `/auth/me`, `/profesores/me/cursos`, `/cursos/{id}/estudiantes`, `/cursos/{id}/entregas`, `/admin/usuarios` y `/admin/usuarios/{id}/estado`; el administrador asigna especialidades en `/profesores/{id}/temas`.
- Seed `Implementacion/evidencia/seed_demo.py` ejecutado con éxito: creó 2 profesores, 4 estudiantes, 3 temas, 2 cursos, intereses, prerrequisito, materiales y entrega grupal. Es aditivo y no borra ni reinicia volúmenes. Credenciales locales se guardan en archivo ignorado por Git.
- Plan: `Contexto/plan_fase5_interfaz_demo.md`. Pendiente: revisión manual de los paneles en navegador por rol y recorrido final de demostración.

### Validación de interfaz Fase 5 (2026-12-04)

- Se ejecutó `Implementacion/evidencia/validar_ui_browser.mjs` en Edge contra la API local. El recorrido completo terminó en 26.8 s automatizados e incluyó los tres roles, creación de Tema/prerrequisito/especialidad, publicación de curso, subida y descarga de PDF (HTTP 200), actividad, calificación grupal y ajuste individual, recomendación explicada, inscripción y entrega con coautor.
- La entrega recién creada fue visible en el panel de colaboración del profesor como relación `COLABORO_CON`, con nombres de estudiantes y contador.
- Responsive medido a 1440 px y 390 px. No hubo desbordamiento horizontal en las vistas móviles de los tres roles (`scrollWidth=390`). Insignias de fuente PostgreSQL, MongoDB y Neo4j están visibles en las secciones correspondientes.
- Evidencia reproducible: `Implementacion/evidencia/fase5_browser_smoke.txt`; capturas en `Implementacion/evidencia/fase5_capturas/`; guion actualizado en `Contexto/plan_fase5_interfaz_demo.md`.
- Fase 5 queda funcionalmente validada. El tiempo automatizado no equivale al tiempo de presentación hablada; el equipo aún debe cronometrar su exposición para comprobar el objetivo de 6–8 minutos. También queda confirmar persistencia/backups de `/uploads` para despliegue.
- Precaución de repetición: el smoke browser agrega registros de prueba, actividades, entregas y archivos; no borra ni reinicia datos. No ejecutarlo repetidamente sobre el entorno final de presentación.

## Estado de cierre

Fases 0–4 aprobadas según las decisiones del profesor y sus evidencias de integración. El profesor confirmó la **aprobación y cierre formal de Fase 5 y del desarrollo técnico de Mirai Academy**. Quedan preparativos de presentación: cronometrar dos ensayos orales y confirmar persistencia/backups de `/uploads`.

### Cierre formal y preparación de defensa (2026-12-04)

- El profesor aprobó y cerró formalmente Fase 5. La evidencia de UI, capturas, smoke y guion están enlazados en `Contexto/plan_fase5_interfaz_demo.md`.
- Antes de la defensa se recomienda limpiar los volúmenes locales y correr `seed_demo.py` una sola vez. `docker compose down -v` elimina datos persistidos; se debe reservar para la preparación de la presentación cuando se acepte descartar el estado actual. No se ejecutó durante este trabajo.
- Cronometrar el guion hablado al menos dos veces; los 26.8 s reportados son tiempo automatizado de navegador, no duración oral.
- Respuestas clave: PostgreSQL es fuente maestra académica/transaccional; MongoDB conserva documentos y entregas variables; Neo4j es la autoridad de relaciones de afinidad/red y recibe proyecciones de entidades. `MERGE` con IDs estables y `entrega_id` hace idempotente `COLABORO_CON`. Las notas comunes se aplican en una transacción a filas individuales por estudiante, permitiendo ajustes independientes.
- Precisión de recuperación: los eventos de cambios PostgreSQL usan `Eventos_Outbox` dentro de la transacción relacional; las entregas Mongo conservan estado durable de sincronización para su reintento. No existe transacción atómica distribuida entre MongoDB y PostgreSQL.

### Fases 6 y 7 completadas (2026-12-04)

- **Fase 6:** consolidada la matriz integral en `Implementacion/evidencia/fase6_integral.txt`. Reúne health de los tres motores, integración API, Outbox con Neo4j detenido/reanudado, idempotencia `COLABORO_CON`, permisos negativos, vencimiento, compensación de archivos y recorrido UI por rol.
- Se midieron 20 llamadas secuenciales a cada uno de `/health/ready`, `/cursos` y `/catalogo/temas`: 200 en todas; p50 aproximado de 32.83 ms, 20.72 ms y 18.89 ms, respectivamente. Son datos exploratorios locales, con caché caliente y sin concurrencia; no son SLA.
- API readiness reportó PostgreSQL, MongoDB y Neo4j `ok`. El cliente Docker de esta sesión recibió `Access is denied` al consultar el daemon, por lo que no se afirmó verificación de `docker compose ps` en esta ejecución. No se detuvo ni limpió ningún volumen.
- **Fase 7:** creado el README raíz como entrada de entrega y reescrito `Implementacion/README.md` como guía de arranque, API, datos, validación y limitaciones. `capturar_fase3.ps1` ahora prefiere `.env` local y usa `.env.example` solo si no existe.
- El despliegue documentado es el entorno local de evaluación: bases en Compose, API local y `uploads/` en el host. No está endurecido para publicación pública; TLS, gestión externa de secretos, backups/restauración probados de `uploads/`, alertas y carga concurrente quedan como requisitos si se despliega públicamente.
- El plan `Contexto/plan_trabajo_miraiacademy.md` registra Fases 6 y 7 completadas y el siguiente paso de preparación de defensa. Los únicos pendientes son operativos: ensayar oralmente dos veces y preparar deliberadamente una demo limpia; `down -v` es destructivo y no se ejecutó.

### Informe PDF final (2026-12-04)

- Generado `Entregables/Informe_Final_MiraiAcademy.pdf`, 23 páginas incluyendo portada, siguiendo los ocho entregables de la guía institucional. Integra diagramas, modelos de datos, rutas API, evidencia de pruebas, capturas, operación, límites y preguntas de defensa.
- Fuente de informe: `Entregables/informe_final_miraiacademy.html`; regeneración: `Entregables/generar_pdf_final.py` con renderer `Entregables/print_html_cdp.mjs`.
- La portada PDF indicada por el usuario no apareció en la carpeta al momento de generar, aunque se habían leído sus datos; se usó una portada equivalente con la información recuperada. El generador está preparado para priorizar el PDF original si se restaura en la ruta indicada.
