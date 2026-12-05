// MiraiAcademy — colecciones y validadores MongoDB.
// Ejecutar con mongosh seleccionando previamente la base miraiacademy.
// Los IDs UUID se intercambian como cadenas canónicas minúsculas.

const uuidPattern = "^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
const safeUploadPathPattern = "^/uploads/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/(materiales|entregas)/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}_[A-Za-z0-9][A-Za-z0-9._-]{0,119}\\.(pdf|docx|pptx|txt|md|zip|png|jpg)$";
const allowedMimeTypes = [
  "application/pdf",
  "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  "text/plain",
  "text/markdown",
  "application/zip",
  "image/png",
  "image/jpeg"
];

function ensureCollectionValidator(name, validator) {
  if (!db.getCollectionNames().includes(name)) {
    db.createCollection(name, {
      validator: { $jsonSchema: validator },
      validationLevel: "strict",
      validationAction: "error"
    });
  } else {
    const result = db.runCommand({
      collMod: name,
      validator: { $jsonSchema: validator },
      validationLevel: "strict",
      validationAction: "error"
    });
    if (result.ok !== 1) {
      throw new Error(`Could not update validator for ${name}: ${JSON.stringify(result)}`);
    }
  }
}

ensureCollectionValidator("materiales", {
  bsonType: "object",
  required: ["curso_id", "creado_por_usuario_id", "titulo", "tipo", "creado_en", "estado"],
  properties: {
    _id: { bsonType: "objectId" },
    curso_id: { bsonType: "string", pattern: uuidPattern },
    creado_por_usuario_id: { bsonType: "string", pattern: uuidPattern },
    titulo: { bsonType: "string", minLength: 1, maxLength: 200 },
    descripcion: { bsonType: ["string", "null"] },
    tipo: { enum: ["archivo", "enlace"] },
    archivo: {
      bsonType: ["object", "null"],
      required: ["nombre_original", "ruta_relativa", "mime_type", "peso_bytes"],
      properties: {
        nombre_original: { bsonType: "string" },
        ruta_relativa: { bsonType: "string", pattern: safeUploadPathPattern },
        mime_type: { enum: allowedMimeTypes },
        peso_bytes: { bsonType: ["int", "long"], minimum: 0, maximum: 10000000 }
      }
    },
    url: { bsonType: ["string", "null"] },
    creado_en: { bsonType: "date" },
    estado: { enum: ["activo", "archivado"] }
  },
  oneOf: [
    {
      required: ["archivo", "url"],
      properties: { tipo: { enum: ["archivo"] }, archivo: { bsonType: "object" }, url: { bsonType: "null" } }
    },
    {
      required: ["archivo", "url"],
      properties: { tipo: { enum: ["enlace"] }, archivo: { bsonType: "null" }, url: { bsonType: "string", minLength: 1 } }
    }
  ]
});

ensureCollectionValidator("actividades", {
  bsonType: "object",
  required: ["_id", "instrucciones", "recursos", "rubrica", "actualizado_en", "version"],
  properties: {
    _id: { bsonType: "string", pattern: uuidPattern }, // actividad_id maestro de PostgreSQL
    instrucciones: { bsonType: "string" },
    recursos: {
      bsonType: "array",
      items: {
        bsonType: "object",
        required: ["titulo", "tipo", "referencia"],
        properties: {
          titulo: { bsonType: "string" },
          tipo: { enum: ["archivo", "enlace"] },
          referencia: { bsonType: "string" }
        }
      }
    },
    rubrica: {
      bsonType: "array",
      items: {
        bsonType: "object",
        required: ["criterio", "maximo"],
        properties: {
          criterio: { bsonType: "string" },
          descripcion: { bsonType: ["string", "null"] },
          maximo: { bsonType: ["int", "long", "double", "decimal"], minimum: 0 }
        }
      }
    },
    actualizado_en: { bsonType: "date" },
    version: { bsonType: ["int", "long"], minimum: 1 }
  }
});

ensureCollectionValidator("entregas", {
  bsonType: "object",
  required: ["actividad_id", "curso_id", "coautores", "entregado_en", "archivos", "estado_grafo", "version"],
  properties: {
    _id: { bsonType: "objectId" },
    actividad_id: { bsonType: "string", pattern: uuidPattern },
    curso_id: { bsonType: "string", pattern: uuidPattern },
    coautores: {
      bsonType: "array",
      minItems: 1,
      uniqueItems: true,
      items: { bsonType: "string", pattern: uuidPattern }
    },
    entregado_en: { bsonType: "date" },
    contenido: { bsonType: ["string", "object", "null"] },
    archivos: {
      bsonType: "array",
      items: {
        bsonType: "object",
        required: ["nombre_original", "ruta_relativa", "mime_type", "peso_bytes"],
        properties: {
          nombre_original: { bsonType: "string" },
          ruta_relativa: { bsonType: "string", pattern: safeUploadPathPattern },
          mime_type: { enum: allowedMimeTypes },
          peso_bytes: { bsonType: ["int", "long"], minimum: 0, maximum: 10000000 }
        }
      }
    },
    retroalimentacion: {
      bsonType: "array",
      items: {
        bsonType: "object",
        required: ["autor_usuario_id", "comentario", "fecha"],
        properties: {
          autor_usuario_id: { bsonType: "string", pattern: uuidPattern },
          comentario: { bsonType: "string" },
          fecha: { bsonType: "date" }
        }
      }
    },
    estado_grafo: {
      bsonType: "object",
      required: ["estado", "intentos", "actualizado_en"],
      properties: {
        estado: { enum: ["pendiente", "sincronizado", "error"] },
        intentos: { bsonType: ["int", "long"], minimum: 0 },
        actualizado_en: { bsonType: "date" },
        ultimo_error: { bsonType: ["string", "null"] },
        version_proyectada: { bsonType: ["int", "long", "null"] }
      }
    },
    calificaciones: {
      bsonType: ["object", "null"],
      properties: {
        actividad_id: { bsonType: "string", pattern: uuidPattern },
        notas: {
          bsonType: "array",
          items: {
            bsonType: "object",
            required: ["estudiante_id", "nota", "evaluado_en"],
            properties: {
              estudiante_id: { bsonType: "string", pattern: uuidPattern },
              nota: { bsonType: ["int", "long", "double", "decimal"], minimum: 0, maximum: 10 },
              observaciones: { bsonType: ["string", "null"] },
              evaluado_en: { bsonType: "string" }
            }
          }
        },
        actualizado_en: { bsonType: "string" }
      }
    },
    version: { bsonType: ["int", "long"], minimum: 1 }
  }
});

db.materiales.createIndex({ curso_id: 1, estado: 1, creado_en: -1 });
db.actividades.createIndex({ actualizado_en: -1 });
db.entregas.createIndex({ actividad_id: 1, entregado_en: -1 });
db.entregas.createIndex({ coautores: 1 });
db.entregas.createIndex({ "estado_grafo.estado": 1, "estado_grafo.actualizado_en": 1 });

// La API valida extensión y MIME (incluida inspección del contenido), máximo 10 MB (10,000,000 bytes),
// saneamiento del nombre y autorización antes de guardar el archivo en /uploads.
// La API valida contra PostgreSQL curso_id, actividad_id, inscripción y coautores.
// MongoDB no aplica claves foráneas hacia SQL. Calificaciones oficiales viven en SQL.
