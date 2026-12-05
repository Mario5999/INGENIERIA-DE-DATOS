# Validación y plan de trabajo — MiraiAcademy

## Alcance de esta revisión

Se contrastaron el brief de MiraiAcademy, la respuesta preliminar para MIRA y los requisitos de la [guía del proyecto](../Guia_Proyecto_Final_Bases_Datos.pdf). La revisión valida la **propuesta y los borradores descritos**, no una implementación: todavía no se ha compartido código de la aplicación.

## Resultado ejecutivo

MiraiAcademy es una propuesta adecuada para el proyecto integrador: presenta un problema y perfiles de usuario, e identifica casos posibles para persistencia relacional, documental y de grafo. La respuesta preliminar está alineada con la guía cuando distingue recomendaciones de decisiones.

**Hallazgo de la revisión inicial:** en ese momento aún no estaba lista para modelado físico ni programación. Las Fases 0, 1 y 2 se completaron después con decisiones del profesor; el estado vigente se registra en “Próximo paso inmediato”. La inscripción se mantiene maestra en SQL y `INSCRITO_EN` se usa en Neo4j como proyección para recomendaciones.

El usuario añadió dos indicaciones del profesor: **Tema debe ser un nodo de Neo4j** y **el login debe ir en la base relacional**. Se incorporan como requisitos informados; sus relaciones y detalles de autenticación aún deben definirse.

## Validación de la propuesta y de la respuesta preliminar

| Criterio | Resultado | Observación y acción necesaria |
|---|---|---|
| Problema, objetivo y usuarios | Cumple a nivel de propuesta | El brief describe el problema general y los perfiles estudiante, profesor y administrador. Conviene convertir sus capacidades en casos de uso verificables. |
| Alcance y exclusiones | Parcial | Hay una lista amplia de funciones y exclusiones, pero no una prioridad para la primera versión. Tareas, comentarios, portafolios y estadísticas necesitan aclarar si entran al MVP o quedan para después. |
| Justificación de los tres modelos | Parcialmente cumple | Transacciones académicas, documentos educativos y análisis de conexiones son responsabilidades razonables. Falta demostrar con operaciones concretas que quitar cualquiera de los tres reduce una capacidad importante. |
| Responsabilidades y fuentes oficiales | Pendiente crítico | La propiedad de inscripciones, impartición y colaboración debe quedar sin ambigüedad. Si una relación se copia a Neo4j, debe indicarse su fuente oficial y cómo se actualiza/reconcilia. |
| Integración en una aplicación | Cumple como diseño propuesto | El brief plantea API/backend; todavía no hay arquitectura detallada, contrato ni flujo integrado implementado. |
| Modelos de datos | Borradores incompletos | Ahora se incluye Tema en el grafo y login en la relacional, según la indicación del profesor; aún faltan claves, relaciones de Tema, cardinalidades, validaciones, permisos y reglas. |
| Selección tecnológica | Parcial | PostgreSQL 15 o 16 está seleccionado; versiones de MongoDB/Neo4j y stack de aplicación/despliegue aún deben precisarse. Next.js es un framework de React, no una alternativa equivalente. |
| Pruebas, despliegue y documentación | Pendiente | La guía requiere construcción reproducible, pruebas por base e integradas, errores/consistencia, instrucciones de instalación y demostración. No hay evidencia de estos elementos todavía. |

### Evaluación de la respuesta preliminar para MIRA

- **Acierto:** recomienda un MVP manejable y separa los hechos del brief de las propuestas aún no confirmadas.
- **Acierto:** identifica el choque entre la autoridad relacional sobre inscripciones y la propuesta de hacer al grafo fuente oficial de todas las relaciones.
- **Acierto con condición:** guardar binarios en almacenamiento de archivos y metadatos en MongoDB es una alternativa razonable, pero debe acordarse con el entorno de despliegue.
- **Decisión posterior:** PostgreSQL 15 o 16 fue seleccionado oficialmente por el profesor.
- **Pendiente de precisar:** una actividad grupal puede ser el evento que origine colaboración, pero se debe decidir cómo se registra la pertenencia y cómo se evita confundir colaboración con inscripción al curso.
- **Corrección necesaria antes del modelo:** `INSCRITO_EN` debe tener el mismo significado y propietario en todos los componentes. `PARTICIPA_EN` necesita un objeto distinto —por ejemplo, actividad o equipo— si se refiere a participar en una actividad. No se debe crear ambas relaciones con semántica duplicada.
- **Requisito nuevo:** modelar `Tema` como nodo en Neo4j. Falta definir si se conecta con cursos, áreas de interés de estudiantes, especialidades docentes u otras entidades; no asumir todas estas conexiones.
- **Requisito nuevo:** gestionar el login en la base relacional. Falta precisar cuentas, vinculación con roles y permisos; las contraseñas deberán almacenarse con hash seguro, nunca en texto plano.

## Qué hace falta definir

### Bloqueantes antes de modelar

1. **MVP:** elegir de dos a cuatro flujos completos y postergar explícitamente el resto.
2. **Login, cuentas y permisos:** ya se indicó que el login estará en la relacional; decidir cómo se crean las cuentas, cómo se vinculan a estudiantes/profesores/administradores y quién puede ver/modificar entregas y calificaciones.
3. **Reglas académicas:** definir curso/sección/periodo, asignación de profesores, estados de inscripción y escala/reglas de calificación que realmente necesita el proyecto.
4. **Actividades y colaboración:** distinguir curso, actividad, equipo, participante, entrega y calificación; definir qué evento genera la relación de colaboración y qué evidencia la respalda.
5. **Tema en el grafo:** definir qué significa Tema y qué conexiones del dominio deben representarse en Neo4j.
6. **Fuente oficial e identificadores:** indicar quién es propietario de cada dato y cómo se comparten identificadores estables entre SQL, MongoDB y Neo4j.
7. **Consistencia:** especificar qué ocurre cuando una operación afecta más de una base y falla parcialmente: reintento, compensación o reconciliación, con una evidencia de prueba.

### Decisiones necesarias antes de implementar

8. **Archivos:** ubicación de binarios, referencias/metadatos, límites/tipos y permisos de acceso.
9. **Entorno y nube:** qué significa “en la nube” para la entrega: motores locales en contenedores, servicios administrados o una combinación; regiones, presupuesto o restricciones institucionales si existen.
10. **Stack y API:** elegir PostgreSQL o MySQL, framework frontend (por ejemplo Next.js si se confirma React), REST o GraphQL, y opciones de despliegue.
11. **Aceptación y prueba:** definir datos de demostración, resultado esperado por flujo, casos de error y condiciones para considerar aceptable el rendimiento.

## Plan de trabajo propuesto

Las fases siguen las dependencias de la guía. No se asignan duraciones porque no se conocen la fecha de entrega, tamaño del equipo ni disponibilidad.

### Fase 0 — Levantamiento y aprobación del MVP

**Trabajo**

- Usar MIRA para confirmar los flujos prioritarios, actores y resultados esperados.
- Resolver los bloqueantes anteriores, especialmente el significado de `COLABORA_CON`, `INSCRITO_EN`, `PARTICIPA_EN`, las relaciones de Tema y los detalles de las cuentas de login.
- Acordar alcance incluido/postergado, permisos básicos y criterio de éxito de cada flujo.

**Entregables:** propuesta aprobada, alcance, casos de uso con criterios de aceptación y lista de pendientes explícitos.

**Criterio de salida:** cada caso de uso identifica actor, pasos principales, datos involucrados y resultado observable; no quedan contradicciones sobre propiedad de datos.

### Fase 1 — Modelo conceptual y matriz de responsabilidades

**Trabajo**

- Crear modelo conceptual común del dominio y diccionario inicial.
- Incluir Tema en el modelo conceptual y reflejar que las cuentas/login pertenecen al modelo relacional.
- Asignar entidades, documentos, eventos y operaciones a cada base.
- Registrar fuente oficial, datos replicados, motivo, identificadores y mecanismo de sincronización.
- Verificar que cada modelo justifique una capacidad real de la aplicación.

**Entregables:** modelo conceptual, diccionario y matriz de propiedad/replicación.

**Criterio de salida:** los tres modelos describen el mismo dominio sin atribuir fuentes oficiales incompatibles.

### Fase 2 — Diseño lógico y arquitectura

**Trabajo**

- Diseñar modelo relacional (tablas, claves, restricciones y cardinalidades).
- Diseñar cuentas/login y su vínculo con los perfiles/roles en el modelo relacional, con almacenamiento seguro de credenciales.
- Diseñar documentos/colecciones y validaciones para materiales, actividades y entregas que queden en el alcance.
- Diseñar nodos, relaciones, direcciones y consultas de grafo, incluyendo Tema; definir sus vínculos con otras entidades y añadir actividad/equipo solo si lo exige el caso de uso aprobado.
- Elegir tecnologías y tipo de despliegue considerando requisitos académicos, costos y experiencia del equipo.
- Definir API, servicios, repositorios, manejo de fallos parciales y almacenamiento de archivos.

**Entregables:** diagramas lógico/arquitectónico, decisiones tecnológicas justificadas, contrato inicial de API y estrategia de consistencia.

**Criterio de salida:** existe un flujo integrado trazable desde interfaz/API hasta las bases, y cada decisión técnica tiene justificación.

### Fase 3 — Esquemas físicos y carga reproducible

**Trabajo**

- Crear scripts SQL, definiciones/validaciones de MongoDB y scripts Cypher.
- Añadir índices y restricciones solo donde respondan a consultas/reglas definidas.
- Preparar datos semilla coherentes y configuración de ejemplo sin credenciales reales.
- Automatizar inicio y carga con el mecanismo de contenedores/despliegue elegido.

**Entregables:** scripts de creación/carga, configuración reproducible y datos de prueba.

**Criterio de salida:** otra persona puede crear las tres bases desde cero siguiendo instrucciones verificadas; validadores y constraints fueron aplicados a versiones seleccionadas y la carga inicial queda documentada.

### Fase 4 — API, consultas y pruebas de integración

**Trabajo**

- Implementar API y separar controladores, servicios y repositorios por motor.
- Validar entradas, aplicar permisos y mantener secretos en configuración externa.
- Implementar consultas representativas por base y coordinar operaciones políglotas.
- Incorporar outbox SQL, sincronización desde MongoDB, reintentos idempotentes y reconciliación.
- Probar autenticación/permisos, validadores y restricciones, flujos integrados y fallos parciales.
- Registrar entradas, resultados esperados, errores y evidencia reproducible.

**Entregables:** backend funcional, contrato de API, catálogo de consultas y pruebas unitarias/de componente/integración.

**Criterio de salida:** las operaciones aceptadas recorren la API hacia sus fuentes maestras; se reportan fallos parciales con estado recuperable y evidencia.

### Fase 5 — Interfaz para los flujos del MVP

**Trabajo**

- Construir las pantallas necesarias para los actores y casos aprobados.
- Mostrar materiales/entregas de forma segura y resultados del análisis de relaciones.
- Mantener la interacción exclusivamente a través de la API.

**Entregable:** interfaz funcional que completa los casos de uso acordados.

**Criterio de salida:** un usuario puede ejecutar cada flujo prioritario de principio a fin.

### Fase 6 — Validación integral y consistencia

**Trabajo**

- Probar conectividad a los tres motores, flujos funcionales, integración de varias bases y errores.
- Simular escrituras parciales y comprobar la estrategia de recuperación/reconciliación.
- Medir rendimiento básico de los flujos prioritarios con entorno y datos documentados.

**Entregables:** matriz de pruebas, resultados y defectos/resoluciones.

**Criterio de salida:** cada requisito prioritario tiene evidencia; fallos e inconsistencias no se reportan como éxito.

### Fase 7 — Documentación, despliegue y demostración

**Trabajo**

- Documentar arquitectura, instalación, configuración, carga, ejecución y limitaciones.
- Revisar variables de entorno de ejemplo y retirar credenciales reales del material entregable.
- Preparar demostración de un flujo que haga visible la participación justificada de los tres modelos.

**Entregables:** README/manual, configuración de despliegue, evidencias y guion de demostración.

**Criterio de salida:** una persona externa puede seguir los pasos y ejecutar la solución en un entorno compatible.

## Estado final — Fases 6 y 7

### Fase 6 — Validación integral y consistencia: completada

- Matriz y resultados consolidados en `Implementacion/evidencia/fase6_integral.txt`.
- Se reúnen evidencias de readiness de los tres motores, flujos de API, Outbox con caída y recuperación de Neo4j, idempotencia de colaboración, casos negativos de permisos/fecha límite/compensación, y recorrido de los tres roles en UI.
- Se midieron 20 solicitudes secuenciales por endpoint para `/health/ready`, `/cursos` y `/catalogo/temas`. Los resultados son exploratorios en máquina local con datos/cachés calientes; no representan carga concurrente ni SLA.
- Limitación registrada: en esta sesión Docker Engine negó acceso al comando `docker compose ps`; `/health/ready` confirmó PostgreSQL, MongoDB y Neo4j en estado `ok`. No se detuvieron ni limpiaron volúmenes.

### Fase 7 — Documentación, despliegue y demostración: completada para entorno local de evaluación

- [README raíz](../README.md) sirve como entrada de la entrega; [manual de Implementación](../Implementacion/README.md) documenta pasos exactos de instalación, variables, puertos, seed, validadores, recuperación y detención segura.
- Se ajustó `capturar_fase3.ps1` para preferir `Implementacion/.env` y usar `.env.example` como respaldo, evitando que la captura use credenciales distintas de Compose.
- Se enlazaron evidencias, capturas y guion de defensa. El seed y los smoke scripts declaran que son aditivos y pueden generar datos; el seed debe ejecutarse una sola vez por entorno limpio.
- Alcance documentado: bases en Docker Compose, API FastAPI ejecutada en loopback del host y archivos en `uploads/` local. No se presenta como despliegue público de producción; TLS, secretos administrados, alertas y respaldo/restauración de `uploads/` quedan como requisitos si se publica externamente.
- La preparación de demo limpia puede usar `docker compose down -v` solo cuando se acepte descartar los datos actuales; no se ejecutó en este cierre.

**Estado global:** Fases 0–7 completadas; Fase 5 fue aprobada y cerrada formalmente por el profesor. Para la defensa quedan tareas operativas: cronometrar dos ensayos hablados y preparar deliberadamente el entorno/demo limpio.
