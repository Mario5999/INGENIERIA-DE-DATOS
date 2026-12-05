# Respuesta preliminar para MIRA

Esta respuesta se basa únicamente en el brief de MiraiAcademy. Distingue lo que el brief establece de las recomendaciones del asistente. **Ninguna recomendación está confirmada por el usuario**; MIRA debe validarla antes de tratarla como requisito.

## 1. Información confirmada por el brief

| Tema | Información del brief | Estado |
|---|---|---|
| Propósito | Plataforma para gestión académica y aprendizaje colaborativo | Confirmado en el brief |
| Usuarios | Estudiante, profesor y administrador | Confirmado en el brief |
| Alcance propuesto | Cursos, usuarios, inscripciones, calificaciones, materiales, entregas, colaboración y API | Propuesto en el brief; falta priorizar |
| Exclusiones | Videollamadas, chat en tiempo real, pagos, facturación y LMS empresarial complejo | Confirmado en el brief |
| Persistencia | Se requieren modelos relacional, documental y de grafo | Requisito de la guía |
| Tecnologías | Se mencionan PostgreSQL o MySQL, MongoDB, Neo4j, React/Next.js, Node.js/Express y Docker | Sugerencias; no seleccionadas |

## Indicaciones nuevas comunicadas por el usuario

- El profesor indicó agregar **Tema** como nodo de Neo4j, relacionado con el dominio. La entidad está requerida; los tipos exactos de relación todavía están pendientes.
- El profesor indicó que el **login debe estar en la base relacional**. La ubicación está confirmada; aún falta definir las cuentas, su relación con los perfiles y permisos.
- Recomendación de seguridad para la implementación: almacenar contraseñas con hash seguro, nunca en texto plano.

## 2. Recomendaciones no confirmadas

### Prioridad inicial del MVP

1. **Profesor/administrador:** gestionar cursos y usuarios.
2. **Estudiante:** inscribirse a un curso y consultar sus materiales.
3. **Profesor/estudiante:** publicar una actividad, entregar el trabajo y registrar la calificación.
4. **Estudiantes/profesor:** realizar una actividad grupal y consultar el análisis de colaboración.

### Definición operativa de colaboración

Recomiendo que una colaboración se origine en la participación verificable de dos o más estudiantes en una actividad o equipo. No debe inferirse de amistad ni de chat. El grafo podría representar o analizar esas conexiones; la forma de registrar la participación debe confirmarse.

### Responsabilidad y fuente de verdad

Como punto de partida coherente, recomiendo:

- Relacional como fuente oficial de usuarios, cursos, inscripciones, impartición y calificaciones.
- MongoDB como fuente oficial de actividades, materiales, entregas y metadatos de evidencias.
- Neo4j para consultar y analizar conexiones. Las relaciones de inscripción e impartición serían proyecciones de los datos oficiales, no una segunda fuente de verdad.

Esto modifica la propuesta inicial del brief, que nombra al grafo como fuente oficial de relaciones. Se debe confirmar qué relaciones serían propias del grafo y cómo se sincronizarían las proyecciones; no se debe asumir una solución de consistencia.

### Archivos

Recomiendo guardar los binarios en almacenamiento de objetos o, durante el desarrollo local, en un volumen persistente. MongoDB conservaría metadatos y una referencia al archivo. Es una recomendación, no una decisión.

### Motor relacional

PostgreSQL es una opción recomendada inicialmente. No está elegido; primero debe verificarse si el curso o el entorno exige PostgreSQL o MySQL.

## 3. Flujo integrado sugerido

Un estudiante se inscribe en un curso; el profesor publica materiales y una actividad; el estudiante consulta los recursos y entrega su trabajo; el profesor registra una calificación; si la actividad es grupal, la aplicación registra la participación y permite consultar en Neo4j las conexiones entre participantes. La API reúne la información necesaria para presentarla en una sola vista.

Es una propuesta para demostrar la integración, no un flujo aprobado por el usuario.

## 4. Pendientes que MIRA debe confirmar

- Qué 2–4 flujos integran realmente la primera versión.
- Qué evento crea y actualiza una relación de colaboración.
- Qué relaciones son oficiales en cada base y cuáles son proyecciones.
- Qué significa Tema y con qué nodos se conecta.
- Qué cuentas y roles autentica el login relacional y cómo se asocian a los perfiles.
- Cómo detectar y resolver fallos de sincronización.
- Dónde guardar los archivos.
- Si existe preferencia o requisito entre PostgreSQL y MySQL.
- Qué flujo integrado quiere demostrar el usuario.

## 5. Siguiente paso

MIRA debe presentar estas recomendaciones como opciones, entrevistar al usuario y separar claramente las respuestas confirmadas de los puntos pendientes. No debe implementar código ni cerrar modelos físicos todavía.
