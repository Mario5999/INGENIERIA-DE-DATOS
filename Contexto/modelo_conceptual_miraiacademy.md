# Modelo conceptual y matriz de responsabilidades — MiraiAcademy

**Estado:** base conceptual de Fase 1 aprobada por el usuario y su profesor. No es un esquema lógico/físico ni autoriza todavía implementación.

## 1. Flujos priorizados

1. **Autenticación y gestión básica de cursos:** registrar/iniciar sesión según rol; profesor crea curso y lo asocia con temas.
2. **Inscripciones:** estudiante se inscribe a un curso.
3. **Materiales y entregas:** profesor publica material o enlaces/metadatos; estudiante presenta entrega asociada a una actividad.
4. **Colaboración y recomendaciones:** sugerir cursos/compañeros usando temas e intereses y consultar conexiones basadas en coautorías.

## 2. Modelo conceptual común

### Cuentas y operación académica

- **Cuenta:** identidad de acceso, credenciales protegidas y un rol (`Estudiante`, `Profesor` o `Administrador`). Estudiante puede autorregistrarse; cuentas de profesor/administrador son creadas por administrador o precargadas para la demostración.
- **Estudiante, Profesor, Administrador:** perfiles del dominio asociados con una cuenta. Los atributos específicos y si Administrador requiere perfil separado además del rol siguen pendientes.
- **Curso:** curso creado/administrado por profesor(es), asociado a uno o más Temas. SQL conserva el curso y `Curso_Tema`; Neo4j proyecta `TRATA_SOBRE`.
- **Inscripción:** relación transaccional entre estudiante y curso, administrada por la base relacional.
- **Calificación:** resultado académico asociado con estudiante y actividad/entrega; la base relacional es maestra para calificaciones.
- **Tema:** etiqueta de conocimiento o área académica, como Grafos, vinculada a cursos, intereses de estudiantes y especialidades de profesores.
- **Actividad:** tarea o proyecto entregable asociado a un curso. Está incluido en el MVP con alcance acotado; exámenes autocalificables y bancos de preguntas quedan fuera.
- **Material:** recurso publicado por profesor y asociado a curso; puede ser archivo o enlace.
- **Entrega:** respuesta de uno o más estudiantes asociada a una actividad. La coautoría de dos o más estudiantes constituye evidencia de colaboración explícita.

### Relaciones del grafo previstas

- `(Curso)-[:TRATA_SOBRE]->(Tema)`
- `(Estudiante)-[:INTERESADO_EN]->(Tema)`
- `(Profesor)-[:DOMINA_TEMA]->(Tema)`
- `(Estudiante)-[:COLABORO_CON]-(Estudiante)`, derivada de coautoría comprobada en una entrega/proyecto.
- `(Tema)-[:PRERREQUISITO_DE]->(Tema)`, dirigido y sin ciclos.
- Nodos `Estudiante`, `Profesor` y `Curso` se proyectan en Neo4j para consultas de red; el identificador debe corresponder al identificador estable de la fuente maestra.

La afinidad por cursos compartidos se consulta mediante la proyección `INSCRITO_EN` de inscripciones SQL; SQL sigue siendo la fuente maestra y Neo4j no permite modificar esta relación de forma independiente.

## 3. Matriz inicial de responsabilidades

| Dato/operación | Relacional | MongoDB | Neo4j | Autoridad / observaciones |
|---|---|---|---|---|
| Cuenta, credencial, rol y acceso | Maestro | — | — | Relacional; credencial con hash seguro, nunca texto plano. |
| Perfiles de estudiante/profesor/administrador | Maestro propuesto | — | Nodos proyectados para Estudiante/Profesor | Falta concretar entidad de perfil Administrador. |
| Curso y asignación docente | Maestro | — | Nodo Curso proyectado | Relacional es fuente oficial del curso y asignaciones. |
| Inscripción | Maestra | — | Puede proyectarse para análisis de cursos compartidos | Sincronización y necesidad de relación en Neo4j por definir. |
| Calificación | Maestra | — | — | Relacional, por lineamiento del profesor. |
| Tema | Maestro | — | Nodo Tema proyectado | SQL maestra; IDs SQL replicados. |
| `TRATA_SOBRE` curso-tema | Maestro en asociación Curso_Tema | — | Relación proyectada | SQL maestra; Neo4j usa IDs `curso_id`, `tema_id`. |
| Intereses y dominio por tema | Neo4j autoridad | — | `INTERESADO_EN`, `DOMINA_TEMA` | Usar únicamente estos nombres de relación. |
| Identidad y datos académicos de actividad | Maestro ligero: curso, título, fecha límite, ponderación | — | — | Actividad SQL ancla entregas y calificaciones. |
| Instrucciones, recursos y rúbrica de actividad | — | Detalle flexible | — | Documento Mongo enlazado por `actividad_id` SQL. |
| Materiales | — | Metadatos y referencias maestros | — | Binario local en servidor API; metadatos/referencia en MongoDB. |
| Entregas y coautoría | IDs de usuarios/cursos/actividades SQL | Documento de entrega con arreglo `coautores` | `COLABORO_CON` oficial como relación de red, derivada de evidencia | MongoDB contiene evidencia y coautores; Neo4j recibe proyección idempotente. |
| Recomendaciones | — | — | Consultas de afinidad en temas y red | Resultado calculado; definir reglas y criterios de aceptación. |
| Prerrequisitos entre temas | — | — | `PRERREQUISITO_DE` oficial | `Tema-[:PRERREQUISITO_DE]->Tema`; la API evita ciclos. |

## 4. Identificadores e integración

- Cada cuenta, perfil, curso, tema, actividad y entrega que aparezca en más de una base necesitará un identificador estable compartido o una referencia inequívoca.
- SQL debe conservar los identificadores maestros de usuarios, cursos, inscripciones, asignaciones y calificaciones.
- Neo4j debe conservar los IDs de origen para los nodos proyectados y para poder reconciliar relaciones derivadas.
- MongoDB debe guardar referencias a curso/actividad/autoría mediante esos IDs; evitar duplicar datos maestros sin motivo.
- Los lineamientos no especifican tecnología de sincronización. En el diseño lógico se definirá una estrategia de reintento/reconciliación y se probará el caso de escritura parcial.

## 5. Flujo integrado conceptual para la demostración

1. Profesor se autentica contra la base relacional.
2. Crea un curso y lo relaciona con el tema Grafos. SQL registra curso y `Curso_Tema`; Neo4j proyecta el curso y `TRATA_SOBRE`.
3. Publica una guía PDF: el binario queda en almacenamiento local del servidor API y MongoDB guarda metadatos y referencia.
4. Estudiantes con interés en Grafos reciben una recomendación de curso mediante Neo4j; formalizan inscripción en SQL.
5. Consultan/descargan la guía mediante API y MongoDB (la API resuelve el archivo local).
6. Presentan una entrega conjunta para una actividad; el documento de entrega MongoDB incluye los IDs SQL en `coautores` y genera `COLABORO_CON` en Neo4j.
7. Profesor consulta la red de colaboración en Neo4j.

## 6. Pendientes que continúan a Fase 2

1. Definir escala y regla de calificación, incluyendo si los coautores reciben calificaciones iguales o individuales.
2. Definir estados de actividades/entregas y los criterios de publicación/cierre.
3. Elegir cardinalidad de profesor-curso y permisos detallados.
4. Confirmar la política de archivos local para el entorno de despliegue.

## 7. Criterio de salida de Fase 1

La fase podrá cerrarse cuando se aprueben el modelo conceptual, el diccionario inicial y la matriz de propiedad/replicación; cuando cada relación repetida entre motores tenga una autoridad y sincronización claras; y cuando los pendientes anteriores se resuelvan o se excluyan explícitamente del MVP. Después se podrá diseñar el modelo lógico y la arquitectura, todavía antes de scripts y código.

## 8. Diccionario inicial del dominio

| Concepto | Definición de trabajo | Datos/relaciones esenciales | Persistencia conceptual |
|---|---|---|---|
| Cuenta | Identidad que puede autenticarse en la aplicación | identificador, correo/login, hash de contraseña, rol, estado | Relacional; nunca guardar contraseña en texto plano. |
| Rol | Tipo de permisos asignado a una cuenta | Estudiante, Profesor o Administrador; una cuenta tiene un rol | Relacional. |
| Estudiante | Perfil académico de una persona con rol estudiante | ID estable, datos de perfil; intereses en temas | Relacional para perfil; intereses en Neo4j según autoridad indicada. |
| Profesor | Perfil académico de una persona con rol profesor | ID estable, datos de perfil; cursos asignados y temas de especialidad | Relacional para perfil/asignaciones; relaciones de tema en grafo. |
| Administrador | Perfil o permiso de gestión de plataforma | ID de cuenta y permisos administrativos | Relacional; decidir si necesita perfil con atributos propios. |
| Curso | Unidad académica creada por profesor | ID, datos descriptivos, profesor(es), tema(s), inscripciones | Relacional maestro; nodo proyectado en Neo4j. |
| Tema | Área o etiqueta de conocimiento | ID, nombre, descripción opcional; enlaces con cursos, intereses y especialidades | Nodo Neo4j obligatorio; autoridad de catálogo por decidir. |
| Inscripción | Registro transaccional de estudiante en curso | estudiante, curso, estado y fechas que se definan | Relacional maestro; se proyecta solo si se necesita analizar cursos compartidos. |
| Actividad | Trabajo evaluable dentro de un curso | curso, profesor, instrucciones, fechas y rúbrica | Propuesta: documento MongoDB por estructura flexible; confirmar inclusión en MVP. |
| Material | Recurso que el profesor publica para un curso | título, descripción, tipo, fecha, referencia al archivo o URL | Metadatos en MongoDB; binario en almacenamiento local del servidor API, según propuesta recibida. |
| Entrega | Respuesta de estudiante(s) a una actividad | actividad, autores, fecha, archivos/evidencia, comentarios | Propuesta: documento MongoDB; IDs de autores y actividad referencian fuentes maestras. |
| Coautoría | Participación conjunta de estudiantes en una entrega/proyecto | entrega, estudiantes coautores | Evidencia persistida junto con entrega; motor fuente requiere decisión explícita. |
| Colaboración | Relación derivada entre estudiantes con evidencia de coautoría | par de estudiantes, fuente de evidencia, posiblemente fecha/actividad | Relación `COLABORO_CON` oficial en Neo4j, derivada de evidencia persistida. |
| Calificación | Evaluación académica oficial de una entrega | estudiante, actividad/entrega, valor, observaciones y evaluador | Relacional maestro; definir escala y momento de registro. |
| Recomendación | Resultado de consulta que sugiere curso o compañero | intereses/temas/cursos compartidos que justifican la sugerencia | Cálculo de consulta desde Neo4j; no es necesariamente dato persistido. |
| Prerrequisito | Dependencia académica entre temas | tema origen, tema requerido | Relación dirigida `PRERREQUISITO_DE` en Neo4j; no debe formar ciclos. |

## 9. Propuesta de propiedad y sincronización para revisión

Esta propuesta hace explícitas las fuentes y réplicas para que se pueda aprobar o corregir. No es una decisión confirmada donde el texto académico no la determina.

| Elemento | Fuente maestra propuesta | Copia/proyección | Sincronización y recuperación propuestas |
|---|---|---|---|
| Cuentas, roles y perfiles | Relacional | Nodos de Estudiante/Profesor en Neo4j con ID de origen | Escritura SQL confirmada; actualización idempotente de grafo con reintento. |
| Curso y asignación de profesor | Relacional | Nodo Curso y relaciones de asignación necesarias en Neo4j | Actualización de grafo tras commit SQL; registrar/reintentar fallos. |
| Inscripciones | Relacional | Proyección opcional en Neo4j para consultas de cursos compartidos | Cambios en SQL disparan actualización idempotente; reconciliar comparando IDs/estados. |
| Catálogo Tema | **Pendiente**; recomendación: relacional como catálogo estable | Nodo Tema en Neo4j | Sincronizar upsert por ID estable. |
| Curso–Tema (`TRATA_SOBRE`) | **Pendiente**; recomendación: relación mantenida en SQL como atributo académico del curso | Arista en Neo4j para navegación/recomendación | SQL como fuente y proyección idempotente en Neo4j. Si el profesor exige Neo4j como autoridad de esta arista, invertir flujo y definir validación. |
| Interés de estudiante / dominio de profesor | Neo4j, según lineamiento de relaciones oficiales del grafo | No requiere réplica de relación en SQL salvo que la interfaz la necesite para perfil | Escritura directa por API en Neo4j; exportación/reporte solo si se aprueba. |
| Materiales | MongoDB para metadatos | Archivo binario en carpeta administrada por API | Guardar archivo y documento con control de compensación; retirar archivo huérfano si falla la escritura de metadatos. |
| Actividades y entregas | SQL conserva identidad mínima de Actividad; calificaciones oficiales | Mongo guarda detalle flexible de Actividad y documento de Entrega | `actividad_id` UUID SQL enlaza documentos; validar curso/actividad/estudiantes en API. |
| Calificación | Relacional | Ninguna por ahora | Escritura transaccional SQL; Mongo puede recibir comentarios no oficiales separados si se requieren. |
| `COLABORO_CON` | Neo4j es autoridad de la relación según lineamiento; entrega/coautoría es evidencia | Referencia a ID de entrega de origen en la arista | Al persistir entrega, emitir evento idempotente hacia Neo4j; reintentar y reconciliar contra las coautorías registradas. Confirmar fuente de la coautoría. |
| `PRERREQUISITO_DE` | Neo4j, según lineamiento | Ninguna por ahora | Administrar relación en Neo4j; definir entidades y permisos. |

## 10. Propuesta de reglas conceptuales

- Cada cuenta tiene exactamente un rol en el MVP.
- Una inscripción conecta a un estudiante con un curso y se conserva en el modelo relacional.
- Una entrega pertenece a una actividad y tiene uno o más autores; la colaboración explícita requiere al menos dos autores distintos.
- `COLABORO_CON` solo se crea cuando existe evidencia persistida de coautoría; afinidad por temas/cursos puede sustentar recomendaciones, pero no debe crear por sí misma colaboración explícita.
- Los nodos duplicados en Neo4j usan el ID estable de la fuente maestra para evitar representar a la misma persona o curso con identidades distintas.
- La API coordina las bases; el cliente no se conecta directamente a SQL, MongoDB ni Neo4j.
- Toda actualización entre motores debe ser idempotente y observable; un fallo parcial no se presenta al usuario como operación totalmente exitosa.

## 11. Propuesta de mecanismo de consistencia

Para escrituras SQL que requieren actualizar una proyección en Neo4j, evaluar un registro de eventos pendiente de procesar en la misma transacción SQL (patrón outbox). Un proceso de la API aplicaría los eventos al grafo de forma idempotente, marcaría el resultado y permitiría reintentar/reconciliar. Para entregas originadas en MongoDB, evaluar un evento durable que incluya el ID de entrega y la lista de autores; Neo4j guardaría ese ID como evidencia de origen y evitaría duplicar la relación al recibir reintentos. El mecanismo concreto queda para la Fase 2 según el stack y el entorno elegidos.

## 12. Decisiones restantes para el diseño lógico

1. Definir regla/escala de calificación y si los coautores reciben calificaciones iguales o individuales.
2. Confirmar si una entrega puede ser individual además de grupal y los estados de entrega.
3. Definir permisos, cardinalidad docente-curso y política de archivos para despliegue.

## 13. Resoluciones y cierre de Fase 1

El usuario compartió la confirmación del profesor y dio por aprobada la Fase 1:

- SQL es fuente maestra del catálogo Tema y de la asociación `Curso_Tema`; Neo4j proyecta `(:Curso)-[:TRATA_SOBRE]->(:Tema)` con IDs SQL.
- La relación profesor-tema se estandariza en `DOMINA_TEMA` en Neo4j.
- MongoDB conserva el documento de entrega y el arreglo `coautores` con `usuario_id` de SQL. Esa evidencia origina `COLABORO_CON` en Neo4j.
- La calificación oficial permanece en SQL vinculada por estudiante/actividad o entrega.
- La recuperación usa escrituras idempotentes (`MERGE` en Neo4j apoyado en IDs maestros) y estado/cola durable de eventos pendientes: si la escritura maestra funciona y la proyección falla, se reintenta y reconcilia sin perder el dato principal.

La Fase 1 queda cerrada. Los pendientes restantes pasan a la Fase 2 y no contradicen la aprobación del modelo conceptual.

## 14. Decisiones posteriores de Fase 2

- PostgreSQL 15 o 16 queda seleccionado como motor relacional del proyecto.
- Actividades de tipo tarea/proyecto entregable forman parte del MVP. PostgreSQL guarda `actividad_id`, `curso_id`, título, fecha límite y ponderación; MongoDB guarda instrucciones, recursos y rúbrica flexible vinculados por `actividad_id`.
- `PRERREQUISITO_DE` conecta Tema con Tema: `(Tema)-[:PRERREQUISITO_DE]->(Tema)`. La API debe prevenir ciclos.
- Las calificaciones oficiales se guardan en SQL por estudiante y actividad; la relación opcional a `entrega_id` de MongoDB es referencia externa, sin FK entre bases.
- Cada calificación tiene unicidad `(estudiante_id, actividad_id)`. La API aplica una nota común a todos los coautores dentro de una transacción PostgreSQL; el profesor puede ajustar una fila individual después.
- Los exámenes autocalificables y bancos de preguntas quedan fuera del alcance actual.
