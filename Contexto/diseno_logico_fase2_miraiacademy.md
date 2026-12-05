# Diseño lógico y arquitectura — Fase 2

**Estado:** diseño lógico de Fase 2 aprobado según la confirmación compartida por el usuario. Es la base para los artefactos físicos de Fase 3; los parámetros operativos aún abiertos están señalados. Este documento no contiene los scripts de despliegue.

## 1. Base conceptual aprobada

Este diseño parte de las decisiones aprobadas en la Fase 1:

- SQL es fuente maestra de usuarios, roles, cursos, asignaciones docentes, inscripciones, calificaciones, catálogo Tema y asociación Curso_Tema.
- Neo4j contiene proyecciones de cursos, usuarios y Tema; `TRATA_SOBRE` refleja SQL. Neo4j es autoridad de `INTERESADO_EN`, `DOMINA_TEMA`, `COLABORO_CON` y `PRERREQUISITO_DE`.
- MongoDB guarda metadatos de materiales y documentos de entregas con `coautores` referenciados por IDs de usuarios SQL. Los archivos binarios se guardan en almacenamiento local del servidor API como propuesta académica.
- `COLABORO_CON` se deriva de coautoría registrada; las calificaciones oficiales permanecen en SQL, con una fila por estudiante/actividad. La nota común es el comportamiento base y el diseño permite ajustes individuales.
- Las proyecciones en Neo4j deben ser idempotentes con `MERGE` e IDs maestros; fallos dejan un evento/estado durable pendiente para reintento y reconciliación.
- PostgreSQL 15 o 16 es el motor relacional seleccionado oficialmente.
- Actividades de tipo tarea/proyecto entregable sí entran en el MVP; exámenes autocalificables y bancos de preguntas quedan fuera.
- `PRERREQUISITO_DE` conecta exclusivamente nodos Tema y debe evitar ciclos.

## 2. Modelo lógico relacional propuesto

Los nombres y restricciones son conceptuales; PostgreSQL 15/16 ya está seleccionado. Los detalles físicos se definirán en la siguiente fase.

### Tablas

| Tabla | Clave y campos principales | Restricciones/reglas candidatas |
|---|---|---|
| `Rol` | `rol_id`, `nombre` | `nombre` único; valores iniciales Estudiante, Profesor, Administrador. |
| `Usuario` | `usuario_id`, `rol_id`, `correo`, `password_hash`, `estado`, `creado_en` | Correo único; FK a Rol; contraseña solo como hash seguro. |
| `Estudiante` | `usuario_id`, atributos de perfil por definir | PK/FK a Usuario; solo para rol Estudiante, validado por servicio o mecanismo elegido. |
| `Profesor` | `usuario_id`, atributos de perfil por definir | PK/FK a Usuario; solo para rol Profesor. |
| `Tema` | `tema_id`, `nombre`, `slug`, descripción opcional | Nombre/slug normalizados y únicos; IDs referenciados en Neo4j. |
| `Curso` | `curso_id`, datos descriptivos, estado, `creado_por` | FK a Usuario Profesor; campos finales por definir. |
| `Profesor_Curso` | `profesor_id`, `curso_id`, rol/fecha opcionales | Asociación para permitir asignaciones; cardinalidad exacta pendiente (un profesor o varios por curso). |
| `Curso_Tema` | `curso_id`, `tema_id` | PK compuesta o clave surrogate con unicidad compuesta; ambas FKs; fuente maestra de `TRATA_SOBRE`. |
| `Inscripcion` | `inscripcion_id`, `estudiante_id`, `curso_id`, estado, fechas | FKs; unicidad candidato estudiante-curso para evitar duplicados; estados permitidos por acordar. |
| `Actividad` | `actividad_id`, `curso_id`, `titulo`, `fecha_limite`, `ponderacion`, `estado_detalle` | FK a Curso; identidad, pertenencia y campos académicos mínimos oficiales en SQL. MongoDB guarda detalle flexible con el mismo ID. |
| `Calificacion` | `calificacion_id`, `estudiante_id`, `actividad_id`, `entrega_id` externa opcional, valor, evaluador, fecha | FKs a estudiante/actividad/evaluador; `UNIQUE(estudiante_id, actividad_id)`; `entrega_id` referencia Mongo (`VARCHAR`/`TEXT`) sin FK distribuida. |
| `Outbox_Evento` | `evento_id`, tipo, entidad/ID, payload, estado, intentos, próximo intento, timestamps | Evento insertado en la misma transacción SQL que su cambio maestro; consumidor idempotente. |

### Relaciones y cardinalidades candidatas

- Rol 1:N Usuario; cada usuario tiene exactamente un rol.
- Curso N:M Tema mediante `Curso_Tema`.
- Estudiante N:M Curso mediante `Inscripcion`.
- Profesor y Curso: cardinalidad por confirmar; `Profesor_Curso` permite 1:N o N:M sin duplicar el curso.
- Curso y Actividad: 1:N; cada actividad pertenece a exactamente un curso en SQL.
- Estudiante y Calificación: 1:N; cada calificación pertenece a un estudiante y una actividad SQL. Hay una fila por estudiante/actividad; la API aplica el puntaje común a todos los coautores como comportamiento base y permite editar una fila individual.
- La cuenta Administrador no requiere tabla de perfil si no tiene atributos propios; el rol controla permisos. Confirmar si necesita datos personales separados.

## 3. Modelo lógico documental propuesto

Colecciones sugeridas: `materiales`, `actividades`, `entregas`. La creación de actividades entra al MVP con alcance limitado a tareas/proyectos entregables.

### Documento de material

```json
{
  "_id": "ObjectId",
  "curso_id": "id SQL",
  "creado_por_usuario_id": "id SQL",
  "titulo": "Guía de grafos",
  "descripcion": "Introducción y ejercicios",
  "tipo": "archivo | enlace",
  "archivo": {
    "nombre_original": "guia.pdf",
    "ruta_relativa": "materiales/<id>/guia.pdf",
    "mime_type": "application/pdf",
    "peso_bytes": 12345
  },
  "url": null,
  "creado_en": "ISODate",
  "estado": "activo"
}
```

Reglas: un documento representa archivo o enlace; el binario no se guarda en MongoDB; validar propietario/curso con backend y SQL; no exponer la ruta local directamente al cliente.

### Documento de detalle de actividad

La identidad, curso, título, fecha límite y ponderación son maestros en PostgreSQL. MongoDB contiene el detalle variable, referenciado por el mismo `actividad_id` (UUID):

```json
{
  "_id": "actividad_id UUID de PostgreSQL",
  "instrucciones": "...",
  "recursos": [{"titulo": "...", "tipo": "archivo | enlace", "referencia": "..."}],
  "rubrica": [{"criterio": "...", "descripcion": "...", "maximo": 10}],
  "actualizado_en": "ISODate",
  "version": 1
}
```

No duplicar en MongoDB los campos académicos maestros salvo como copia explícita para lectura; si se guardan copias, deben tratarse como proyección y no editarse independientemente.

### Documento de entrega

```json
{
  "_id": "ObjectId",
  "actividad_id": "UUID de Actividad en PostgreSQL",
  "curso_id": "id SQL",
  "coautores": ["usuario_id SQL 1", "usuario_id SQL 2"],
  "entregado_en": "ISODate",
  "contenido": "texto o metadatos flexibles",
  "archivos": [{"nombre_original": "solucion.zip", "ruta_relativa": "entregas/<id>/solucion.zip", "mime_type": "application/zip"}],
  "retroalimentacion": [{"autor_usuario_id": "id SQL", "comentario": "...", "fecha": "ISODate"}],
  "estado_grafo": {"estado": "pendiente | sincronizado | error", "intentos": 0, "actualizado_en": "ISODate"},
  "version": 1
}
```

Reglas: `coautores` requiere IDs sin duplicados; para generar `COLABORO_CON` debe haber al menos dos estudiantes válidos y autorizados para entregar en esa actividad; las calificaciones no son oficiales en este documento. `actividad_id` se valida con PostgreSQL en la API. El estado de proyección puede implementarse como campos del documento o una cola durable aparte; elección pendiente de arquitectura.

### Enlace de actividades, entregas y calificaciones entre motores

- `Actividad.actividad_id` en PostgreSQL es el ID maestro. MongoDB almacena el documento flexible de actividad con ese mismo UUID como clave de búsqueda/identificación.
- Cada documento de entrega conserva `actividad_id` y `coautores` con IDs de Usuario SQL. MongoDB no puede declarar una FK real hacia PostgreSQL; la API valida la existencia de la actividad, la inscripción y la identidad/rol de cada autor antes de aceptar la entrega.
- `Calificacion.actividad_id` tiene FK real a `Actividad` en PostgreSQL. `Calificacion.entrega_id` puede guardar el ID externo del documento Mongo como referencia informativa, sin FK distribuida.
- Para una entrega grupal, la calificación sigue asociada a cada estudiante y actividad. La API recibe una nota común y la aplica a cada coautor dentro de una transacción SQL; posteriormente el profesor puede ajustar una fila individual sin cambiar el esquema.
- Si una calificación no exige referencia a un envío concreto, `entrega_id` puede quedar nulo; si siempre califica una entrega, debe hacerse obligatorio en el servicio y conservar su referencia externa.

## 4. Modelo lógico de grafo

### Nodos

- `Estudiante {usuario_id}` — `usuario_id` único y proveniente de SQL.
- `Profesor {usuario_id}` — `usuario_id` único y proveniente de SQL.
- `Curso {curso_id}` — `curso_id` único y proveniente de SQL.
- `Tema {tema_id, nombre, slug}` — ID y atributos maestros proyectados desde SQL.

### Relaciones

| Relación | Dirección semántica | Propiedades sugeridas | Fuente/autoridad |
|---|---|---|---|
| `TRATA_SOBRE` | Curso → Tema | IDs de origen, fecha de sincronización opcional | Proyección de `Curso_Tema` SQL. |
| `INSCRITO_EN` | Estudiante → Curso | ID/estado de inscripción y versión de origen | Proyección de Inscripción SQL para afinidad por cursos; SQL sigue siendo la fuente maestra. |
| `INTERESADO_EN` | Estudiante → Tema | intensidad opcional, fecha | Neo4j. |
| `DOMINA_TEMA` | Profesor → Tema | nivel opcional, fecha | Neo4j. |
| `COLABORO_CON` | Estudiante ↔ Estudiante, no dirigido en semántica | `veces_colaborado`; IDs de entrega/evidencias; actualizado_en | Neo4j; derivada de documentos de entrega MongoDB. |
| `PRERREQUISITO_DE` | Tema → Tema | IDs de Tema | Neo4j; dirigido; API debe rechazar aristas que creen ciclos. |

Para que reintentos no creen relaciones paralelas, cada par de estudiantes se normaliza por ID estable y se aplica `MERGE` sobre una orientación canónica. Las evidencias deben agregarse de manera idempotente por `entrega_id`; contador no debe incrementarse ciegamente en cada reintento. Si cambian o se elimina una entrega, la reconciliación vuelve a calcular las evidencias vigentes antes de retirar/actualizar la relación. Antes de crear `A-[:PRERREQUISITO_DE]->B`, la API comprueba que no exista un camino de B a A; también debe evitar carreras entre escrituras concurrentes.

Las inscripciones se proyectan como `INSCRITO_EN` para que Neo4j pueda consultar estudiantes que comparten cursos; SQL conserva la autoridad y la arista se reconstruye desde inscripciones vigentes.

## 5. Arquitectura lógica

```text
Cliente web
   │ HTTPS / API
   ▼
Backend/API
   ├── servicio de identidad y permisos ── repositorio SQL
   ├── servicio académico ──────────────── repositorio SQL
   ├── servicio de materiales/entregas ─── repositorio MongoDB + almacenamiento de archivos
   ├── servicio de recomendaciones ────── repositorio Neo4j
   └── procesador de eventos/reintentos ── SQL Outbox / estado durable Mongo → Neo4j
```

La interfaz no se conecta directamente con ningún motor. La API autentica, autoriza y valida IDs entre bases. Las credenciales viven en configuración segura del backend y nunca en frontend o documentos de datos.

## 6. Flujo de consistencia ante fallos

### PostgreSQL Actividad → MongoDB detalle

1. La API crea/actualiza la fila maestra de Actividad y un evento outbox en la misma transacción PostgreSQL.
2. Un worker crea/actualiza idempotentemente el documento de detalle Mongo identificado por `actividad_id`.
3. Si MongoDB no está disponible, el evento queda pendiente; la actividad maestra no se pierde y la API informa que el detalle está pendiente, no publicado completamente.
4. Al reintentar, el worker usa el ID maestro para hacer upsert sin duplicar; reconciliación busca actividades sin documento asociado.

### SQL maestro → Neo4j proyección

1. En una transacción SQL se guarda el cambio maestro y un evento outbox asociado.
2. Tras commit, la API intenta inmediatamente aplicar el evento en Neo4j con operaciones `MERGE` y IDs SQL.
3. Si Neo4j confirma, el evento queda `procesado`. Si falla, permanece `pendiente` con intentos/último error y siguiente intento.
4. Un worker ligero en la misma API revisa eventos pendientes cada 30 segundos; reconciliación compara versiones/IDs del maestro y proyección y repara diferencias.

### MongoDB entrega → Neo4j colaboración

1. MongoDB persiste la entrega, `coautores` y el estado de sincronización inicial `pendiente`.
2. Un worker recibe el evento y vuelve a leer la versión vigente de la entrega por `entrega_id`; procesa los pares de coautores actuales, crea/actualiza `COLABORO_CON` con `MERGE`, registra evidencia por `entrega_id`/versión y evita aplicar eventos viejos o duplicar conteos.
3. La API intenta inmediatamente escribir el grafo. Al éxito actualiza el estado a `sincronizado`; ante error conserva `pendiente`, número de intentos y permite reintento.
4. Reconciliación vuelve a leer coautores vigentes en MongoDB y compara las evidencias existentes en Neo4j; los eventos duplicados o fuera de orden convergen al estado actual.

El endpoint puede informar que la entrega quedó guardada y que el análisis de red está pendiente de sincronización; no debe reportar como completa la proyección si falló. La entrega maestra no se pierde ni se bloquea por una caída temporal de Neo4j.

## 7. Parámetros operativos por validar durante Fase 3

1. Completar estados de materiales, actividades y entregas; usuario/curso/inscripción ya tienen estados acordados.
2. Definir cardinalidad docente-curso. La escala 0–10 y unicidad por estudiante/actividad están decididas.
3. Definir permisos exactos por rol y recuperación de cuenta; validar detalles de login seguro.
4. Elegir política de archivo local, límites/tipos y compatibilidad con el despliegue/nube.
5. Implementar Outbox PostgreSQL para proyecciones SQL y estado durable en el documento Mongo para sincronización de entregas; el worker integrado reintenta cada 30 segundos.

Estos puntos no impiden la aprobación del diseño lógico; sí deben resolverse antes de adoptar la configuración para un despliegue final.
