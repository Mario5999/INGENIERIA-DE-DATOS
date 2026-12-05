// MiraiAcademy — constraints de identidad para Neo4j 5.x.
// Ejecutar una vez; IF NOT EXISTS permite repetir el script.

CREATE CONSTRAINT estudiante_usuario_id_unique IF NOT EXISTS
FOR (n:Estudiante) REQUIRE n.usuario_id IS UNIQUE;

CREATE CONSTRAINT profesor_usuario_id_unique IF NOT EXISTS
FOR (n:Profesor) REQUIRE n.usuario_id IS UNIQUE;

CREATE CONSTRAINT curso_id_unique IF NOT EXISTS
FOR (n:Curso) REQUIRE n.curso_id IS UNIQUE;

CREATE CONSTRAINT tema_id_unique IF NOT EXISTS
FOR (n:Tema) REQUIRE n.tema_id IS UNIQUE;

CREATE CONSTRAINT tema_slug_unique IF NOT EXISTS
FOR (n:Tema) REQUIRE n.slug IS UNIQUE;

// COLABORO_CON se crea con MERGE sobre pares de estudiante normalizados por ID
// y evidencia única entrega_id. Las constraints de nodos hacen idempotente la proyección.
// La API debe impedir ciclos al escribir PRERREQUISITO_DE entre nodos Tema.
