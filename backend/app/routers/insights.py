from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request

from app.dependencies.auth import get_current_user, require_admin, require_estudiante, require_profesor
from app.schemas.insights import PrerequisiteSet, TopicSet
from app.schemas.resources import CollaborationResponse, CourseRecommendation
from app.services.authorization import ensure_professor_assigned

router = APIRouter(tags=["inteligencia-de-grafo"])


async def _load_topics(request: Request, topic_ids: list[UUID]) -> list[dict]:
    if not topic_ids:
        return []
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            "SELECT tema_id, nombre, slug FROM miraiacademy.tema WHERE tema_id = ANY(%s)",
            (topic_ids,),
        )
        topics = await cursor.fetchall()
    if len(topics) != len(topic_ids):
        raise HTTPException(status_code=422, detail="Uno o más temas no existen.")
    return topics


@router.put("/estudiantes/me/intereses")
async def set_student_interests(
    payload: TopicSet,
    request: Request,
    student: Annotated[dict, Depends(require_estudiante)],
):
    topics = await _load_topics(request, payload.tema_ids)
    driver = request.app.state.neo4j

    async def update(tx, data):
        result = await tx.run(
            "MERGE (s:Estudiante {usuario_id:$student_id}) RETURN s.usuario_id AS id",
            student_id=str(student["usuario_id"]),
        )
        await result.consume()
        result = await tx.run(
            """
            MATCH (s:Estudiante {usuario_id:$student_id})-[r:INTERESADO_EN]->(t:Tema)
            WHERE NOT t.tema_id IN $topic_ids
            DELETE r
            """,
            student_id=str(student["usuario_id"]),
            topic_ids=[str(value) for value in data["topic_ids"]],
        )
        await result.consume()
        for topic in data["topics"]:
            result = await tx.run(
                """
                MATCH (s:Estudiante {usuario_id:$student_id})
                MERGE (t:Tema {tema_id:$tema_id})
                SET t.nombre=$nombre, t.slug=$slug
                MERGE (s)-[:INTERESADO_EN]->(t)
                """,
                student_id=str(student["usuario_id"]), tema_id=str(topic["tema_id"]),
                nombre=topic["nombre"], slug=topic["slug"],
            )
            await result.consume()

    async with driver.session() as session:
        await session.execute_write(update, {
            "topic_ids": payload.tema_ids,
            "topics": topics,
        })
    return {"estudiante_id": str(student["usuario_id"]), "tema_ids": [str(t["tema_id"]) for t in topics]}


@router.put("/profesores/me/temas")
async def set_professor_topics(
    payload: TopicSet,
    request: Request,
    professor: Annotated[dict, Depends(require_profesor)],
):
    topics = await _load_topics(request, payload.tema_ids)

    async def update(tx, data):
        result = await tx.run(
            "MERGE (p:Profesor {usuario_id:$professor_id}) RETURN p.usuario_id AS id",
            professor_id=str(professor["usuario_id"]),
        )
        await result.consume()
        result = await tx.run(
            """
            MATCH (p:Profesor {usuario_id:$professor_id})-[r:DOMINA_TEMA]->(t:Tema)
            WHERE NOT t.tema_id IN $topic_ids
            DELETE r
            """,
            professor_id=str(professor["usuario_id"]),
            topic_ids=[str(value) for value in payload.tema_ids],
        )
        await result.consume()
        for topic in topics:
            result = await tx.run(
                """
                MATCH (p:Profesor {usuario_id:$professor_id})
                MERGE (t:Tema {tema_id:$tema_id})
                SET t.nombre=$nombre, t.slug=$slug
                MERGE (p)-[:DOMINA_TEMA]->(t)
                """,
                professor_id=str(professor["usuario_id"]), tema_id=str(topic["tema_id"]),
                nombre=topic["nombre"], slug=topic["slug"],
            )
            await result.consume()

    async with request.app.state.neo4j.session() as session:
        await session.execute_write(update, {})
    return {"profesor_id": str(professor["usuario_id"]), "tema_ids": [str(t["tema_id"]) for t in topics]}


@router.put("/profesores/{professor_id}/temas")
async def admin_set_professor_topics(
    professor_id: UUID,
    payload: TopicSet,
    request: Request,
    admin: Annotated[dict, Depends(require_admin)],
):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute("SELECT 1 FROM miraiacademy.profesor WHERE usuario_id=%s", (professor_id,))
        if await cursor.fetchone() is None:
            raise HTTPException(status_code=404, detail="Profesor no encontrado.")
    topics = await _load_topics(request, payload.tema_ids)

    async def update(tx):
        result = await tx.run("MERGE (p:Profesor {usuario_id:$id}) RETURN p.usuario_id", id=str(professor_id))
        await result.consume()
        result = await tx.run(
            "MATCH (p:Profesor {usuario_id:$id})-[r:DOMINA_TEMA]->(t:Tema) WHERE NOT t.tema_id IN $ids DELETE r",
            id=str(professor_id), ids=[str(topic["tema_id"]) for topic in topics],
        )
        await result.consume()
        for topic in topics:
            result = await tx.run(
                "MERGE (p:Profesor {usuario_id:$pid}) WITH p MERGE (t:Tema {tema_id:$tid}) SET t.nombre=$nombre, t.slug=$slug MERGE (p)-[:DOMINA_TEMA]->(t)",
                pid=str(professor_id), tid=str(topic["tema_id"]), nombre=topic["nombre"], slug=topic["slug"],
            )
            await result.consume()

    async with request.app.state.neo4j.session() as session:
        await session.execute_write(update)
    return {"profesor_id": str(professor_id), "tema_ids": [str(topic["tema_id"]) for topic in topics]}


@router.put("/temas/{topic_id}/prerrequisitos")
async def set_topic_prerequisites(
    topic_id: UUID,
    payload: PrerequisiteSet,
    request: Request,
    admin: Annotated[dict, Depends(require_admin)],
):
    if topic_id in payload.prerrequisito_ids:
        raise HTTPException(status_code=409, detail="Un tema no puede ser prerrequisito de sí mismo.")
    topics = await _load_topics(request, [topic_id, *payload.prerrequisito_ids])
    by_id = {str(topic["tema_id"]): topic for topic in topics}

    async def update(tx, data):
        for topic in data["topics"]:
            result = await tx.run(
                "MERGE (t:Tema {tema_id:$id}) SET t.nombre=$nombre, t.slug=$slug",
                id=str(topic["tema_id"]), nombre=topic["nombre"], slug=topic["slug"],
            )
            await result.consume()
        result = await tx.run(
            "MATCH (p:Tema)-[r:PRERREQUISITO_DE]->(a:Tema {tema_id:$advanced_id}) DELETE r",
            advanced_id=str(topic_id),
        )
        await result.consume()
        for prerequisite_id in data["prerequisite_ids"]:
            result = await tx.run(
                """
                MATCH (advanced:Tema {tema_id:$advanced_id}), (prerequisite:Tema {tema_id:$prerequisite_id})
                OPTIONAL MATCH path=(advanced)-[:PRERREQUISITO_DE*1..]->(prerequisite)
                RETURN count(path) > 0 AS would_cycle
                """,
                advanced_id=str(topic_id), prerequisite_id=str(prerequisite_id),
            )
            cycle = (await result.single())["would_cycle"]
            if cycle:
                raise ValueError("La relación crearía un ciclo de prerrequisitos.")
            result = await tx.run(
                """
                MATCH (prerequisite:Tema {tema_id:$prerequisite_id}), (advanced:Tema {tema_id:$advanced_id})
                MERGE (prerequisite)-[:PRERREQUISITO_DE]->(advanced)
                """,
                advanced_id=str(topic_id), prerequisite_id=str(prerequisite_id),
            )
            await result.consume()

    try:
        async with request.app.state.neo4j.session() as session:
            await session.execute_write(update, {
                "topics": topics,
                "prerequisite_ids": [str(value) for value in payload.prerrequisito_ids],
            })
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from None
    return {"tema_id": str(topic_id), "prerrequisito_ids": [str(value) for value in payload.prerrequisito_ids]}


@router.get("/recomendaciones/cursos", response_model=list[CourseRecommendation])
async def recommend_courses(
    request: Request,
    student: Annotated[dict, Depends(require_estudiante)],
):
    async with request.app.state.postgres.connection() as connection:
        cursor = await connection.execute(
            "SELECT curso_id, nombre, slug FROM miraiacademy.curso WHERE estado = 'publicado' ORDER BY nombre"
        )
        courses = await cursor.fetchall()
        cursor = await connection.execute(
            "SELECT curso_id FROM miraiacademy.inscripcion WHERE estudiante_id = %s AND estado IN ('activa', 'completada')",
            (student["usuario_id"],),
        )
        enrolled_ids = {str(row["curso_id"]) for row in await cursor.fetchall()}
        cursor = await connection.execute(
            """
            SELECT DISTINCT ct.tema_id
            FROM miraiacademy.inscripcion i
            JOIN miraiacademy.curso_tema ct ON ct.curso_id = i.curso_id
            WHERE i.estudiante_id = %s AND i.estado = 'completada'
            """,
            (student["usuario_id"],),
        )
        covered_topic_ids = [str(row["tema_id"]) for row in await cursor.fetchall()]

    candidate_ids = [str(course["curso_id"]) for course in courses if str(course["curso_id"]) not in enrolled_ids]
    if not candidate_ids:
        return []
    async with request.app.state.neo4j.session() as session:
        result = await session.run(
            """
            MATCH (s:Estudiante {usuario_id:$student_id})
            OPTIONAL MATCH (s)-[:INTERESADO_EN]->(interest:Tema)
            WITH s, collect(DISTINCT interest.tema_id) AS interest_ids
            UNWIND $candidate_ids AS candidate_id
            MATCH (c:Curso {curso_id:candidate_id})-[:TRATA_SOBRE]->(topic:Tema)
            WITH s, c, interest_ids, collect(DISTINCT topic) AS topics
            UNWIND topics AS topic
            OPTIONAL MATCH (prerequisite:Tema)-[:PRERREQUISITO_DE]->(topic)
            WITH c, interest_ids, topics, collect(DISTINCT prerequisite.tema_id) AS required_topics
            WITH c, interest_ids,
                 [topic IN topics WHERE topic.tema_id IN interest_ids | topic.tema_id] AS matching_interests,
                 required_topics
            WHERE size(matching_interests) > 0 OR any(topic_id IN required_topics WHERE topic_id IN $covered_topic_ids)
            RETURN c.curso_id AS curso_id, c.nombre AS nombre, c.slug AS slug,
                   matching_interests AS temas_coincidentes, required_topics,
                   CASE WHEN size(matching_interests) > 0 THEN 'intereses' ELSE 'prerrequisitos_cubiertos' END AS motivo
            ORDER BY size(matching_interests) DESC, nombre
            """,
            student_id=str(student["usuario_id"]),
            candidate_ids=candidate_ids,
            covered_topic_ids=covered_topic_ids,
        )
        graph_recommendations = await result.data()
    return [
        {
            "curso_id": item["curso_id"],
            "nombre": item["nombre"],
            "slug": item["slug"],
            "temas_coincidentes": item["temas_coincidentes"],
            "motivo": item["motivo"],
        }
        for item in graph_recommendations
    ]


@router.get("/cursos/{course_id}/colaboraciones", response_model=list[CollaborationResponse])
async def course_collaborations(
    course_id: UUID,
    request: Request,
    professor: Annotated[dict, Depends(get_current_user)],
):
    if professor["rol"] == "profesor":
        await ensure_professor_assigned(request, professor["usuario_id"], course_id)
    elif professor["rol"] != "administrador":
        raise HTTPException(status_code=403, detail="Solo profesor asignado o administrador puede ver la red.")
    cursor = request.app.state.mongo_db.entregas.find(
        {"curso_id": str(course_id), "estado_grafo.estado": "sincronizado", "coautores.1": {"$exists": True}},
        {"_id": 1},
    )
    delivery_ids = [str(doc["_id"]) for doc in await cursor.to_list(length=1000)]
    if not delivery_ids:
        return []
    return await _collaboration_query(request, delivery_ids=delivery_ids)


@router.get("/estudiantes/me/colaboraciones", response_model=list[CollaborationResponse])
async def my_collaborations(
    request: Request,
    student: Annotated[dict, Depends(require_estudiante)],
):
    return await _collaboration_query(request, student_id=str(student["usuario_id"]))


async def _collaboration_query(request: Request, delivery_ids: list[str] | None = None, student_id: str | None = None):
    where = "WHERE a.usuario_id < b.usuario_id"
    if delivery_ids is not None:
        where += " AND any(id IN $delivery_ids WHERE id IN coalesce(r.entrega_ids, []))"
    if student_id is not None:
        where += " AND (a.usuario_id = $student_id OR b.usuario_id = $student_id)"
    query = f"""
        MATCH (a:Estudiante)-[r:COLABORO_CON]-(b:Estudiante)
        {where}
        RETURN a.usuario_id AS estudiante_id, b.usuario_id AS colaborador_id,
               coalesce(r.veces_colaborado, 0) AS veces_colaborado,
               coalesce(r.entrega_ids, []) AS entrega_ids
        ORDER BY estudiante_id, colaborador_id
    """
    async with request.app.state.neo4j.session() as session:
        result = await session.run(query, delivery_ids=delivery_ids or [], student_id=student_id)
        rows = await result.data()
    if delivery_ids is not None:
        allowed = set(delivery_ids)
        output = []
        for row in rows:
            shared = [item for item in row["entrega_ids"] if item in allowed]
            output.append({
                "estudiante_id": row["estudiante_id"],
                "colaborador_id": row["colaborador_id"],
                "veces_colaborado": len(shared),
                "entregas_compartidas": shared,
            })
        return output
    return [
        {
            "estudiante_id": row["estudiante_id"],
            "colaborador_id": row["colaborador_id"],
            "veces_colaborado": row["veces_colaborado"],
            "entregas_compartidas": row["entrega_ids"],
        }
        for row in rows
    ]
