"""Smoke integrado de materiales, actividades, entregas, notas y consultas Neo4j."""

from __future__ import annotations

import asyncio
import json
import secrets
import uuid
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from neo4j import AsyncGraphDatabase, GraphDatabase
from psycopg import connect
from psycopg.rows import dict_row
from pymongo import AsyncMongoClient, MongoClient

from app.core.config import get_settings
from app.services.outbox import project_delivery
from validar_fase4 import api, expect, graph_count, login, seed_staff

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = "http://127.0.0.1:8000"
results: list[str] = []


def record(text: str) -> None:
    print(text, flush=True)
    results.append(text)


def multipart(path: str, fields: dict[str, str], token: str, files: list[tuple[str, str, str, bytes]] = ()):
    boundary = "----MiraiAcademy" + uuid.uuid4().hex
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
            value.encode("utf-8"),
            b"\r\n",
        ])
    for field, filename, mime, content in files:
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{field}"; filename="{filename}"\r\n'.encode(),
            f"Content-Type: {mime}\r\n\r\n".encode(),
            content,
            b"\r\n",
        ])
    chunks.append(f"--{boundary}--\r\n".encode())
    request = Request(
        BASE_URL + path,
        data=b"".join(chunks),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "Authorization": f"Bearer {token}"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except HTTPError as exc:
        raw = exc.read()
        try:
            return exc.code, json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return exc.code, {"detail": raw.decode("utf-8", errors="replace")[:300]}


def assert_status(code: int, expected: int, body: dict, label: str):
    if code != expected:
        raise RuntimeError(f"{label}: HTTP {code}, se esperaba {expected}: {str(body.get('detail', body))[:300]}")
    return body


def create_student(run_id: str, suffix: str) -> tuple[str, str, dict, str]:
    email = f"smoke-{suffix}-{run_id}@example.com"
    password = secrets.token_urlsafe(22)
    code, student = api("POST", "/auth/registro", {
        "correo": email, "password": password, "nombre": "Smoke", "apellido": suffix.title()
    })
    assert_status(code, 201, student, "registro estudiante")
    return email, password, student, login(email, password)


def new_course(admin_token: str, professor_token: str, run_id: str, name: str, topic_id: str) -> dict:
    code, course = api("POST", "/cursos", {
        "nombre": f"{name} {run_id}", "tema_ids": [topic_id]
    }, token=professor_token)
    assert_status(code, 201, course, f"crear curso {name}")
    code, result = api("POST", f"/cursos/{course['curso_id']}/publicar", token=professor_token)
    assert_status(code, 200, result, f"publicar curso {name}")
    return course


def db_scalar(settings, query: str, params=()):
    with connect(settings.postgres_dsn.get_secret_value()) as connection:
        return connection.execute(query, params).fetchone()[0]


def main() -> None:
    settings = get_settings()
    run_id = uuid.uuid4().hex[:12]
    admin_email, admin_password, professor_email, professor_password = seed_staff(settings, run_id)
    admin_token = login(admin_email, admin_password)
    professor_token = login(professor_email, professor_password)

    themes: dict[str, dict] = {}
    for key, label in (
        ("work", "Smoke Colaboracion"),
        ("interest", "Smoke Interes"),
        ("base", "Smoke Fundamentos"),
        ("advanced", "Smoke Avanzado"),
    ):
        code, theme = api("POST", "/temas", {"nombre": f"{label} {run_id}"}, token=admin_token)
        assert_status(code, 201, theme, "crear tema")
        themes[key] = theme

    code, professor_topics = api(
        "PUT", "/profesores/me/temas", {"tema_ids": [themes["work"]["tema_id"]]}, token=professor_token
    )
    assert_status(code, 200, professor_topics, "temas del profesor")
    mastery_query = "MATCH (p:Profesor {usuario_id:$professor_id})-[:DOMINA_TEMA]->(t:Tema {tema_id:$tema_id}) RETURN count(*) AS n"
    if graph_count(settings, mastery_query, professor_id=professor_topics["profesor_id"], tema_id=themes["work"]["tema_id"]) != 1:
        raise RuntimeError("Neo4j no guardó DOMINA_TEMA.")

    course = new_course(admin_token, professor_token, run_id, "Smoke Entregas", themes["work"]["tema_id"])
    course_id = course["curso_id"]
    interest_course = new_course(admin_token, professor_token, run_id, "Smoke Interes", themes["interest"]["tema_id"])
    base_course = new_course(admin_token, professor_token, run_id, "Smoke Fundamentos", themes["base"]["tema_id"])
    advanced_course = new_course(admin_token, professor_token, run_id, "Smoke Avanzado", themes["advanced"]["tema_id"])
    code, prereq_result = api("PUT", f"/temas/{themes['advanced']['tema_id']}/prerrequisitos", {
        "prerrequisito_ids": [themes["base"]["tema_id"]]
    }, token=admin_token)
    assert_status(code, 200, prereq_result, "crear prerrequisito")
    cycle_code, cycle_result = api("PUT", f"/temas/{themes['base']['tema_id']}/prerrequisitos", {
        "prerrequisito_ids": [themes["advanced"]["tema_id"]]
    }, token=admin_token)
    assert_status(cycle_code, 409, cycle_result, "bloquear ciclo de prerrequisitos")

    pdf = b"%PDF-1.4\nMiraiAcademy smoke PDF\n%%EOF\n"
    code, material = multipart(
        f"/cursos/{course_id}/materiales",
        {"titulo": f"Guia {run_id}", "descripcion": "archivo de smoke"},
        professor_token,
        [("archivo", "guia-prueba.pdf", "application/pdf", pdf)],
    )
    assert_status(code, 201, material, "subir material PDF")
    material_path = ROOT / "uploads" / material["archivo"]["ruta_relativa"].removeprefix("/uploads/")
    if not material_path.is_file() or material["archivo"]["peso_bytes"] != len(pdf):
        raise RuntimeError("El archivo no quedó persistido con su metadata correcta.")
    code, download_request = 0, Request(
        f"{BASE_URL}/cursos/{course_id}/materiales/{material['_id']}/descargar",
        headers={"Authorization": f"Bearer {professor_token}"},
    )
    with urlopen(download_request, timeout=15) as response:
        if response.status != 200 or response.read() != pdf:
            raise RuntimeError("La descarga segura del material no devolvió el contenido original.")
    record("PASS archivo PDF: whitelist, metadata Mongo, persistencia y descarga autorizada.")

    code, rejected = multipart(
        f"/cursos/{course_id}/materiales", {"titulo": "tipo incorrecto"}, professor_token,
        [("archivo", "evil.exe", "application/octet-stream", b"not an allowed file")],
    )
    assert_status(code, 415, rejected, "rechazar extensión")
    code, rejected = multipart(
        f"/cursos/{course_id}/materiales", {"titulo": "mime falso"}, professor_token,
        [("archivo", "falso.pdf", "application/pdf", b"texto que no es PDF")],
    )
    assert_status(code, 415, rejected, "rechazar contenido MIME falso")
    oversized = b"%PDF-1.4\n" + (b"x" * 10_000_001)
    code, rejected = multipart(
        f"/cursos/{course_id}/materiales", {"titulo": "demasiado grande"}, professor_token,
        [("archivo", "grande.pdf", "application/pdf", oversized)],
    )
    assert_status(code, 413, rejected, "rechazar archivo mayor de 10 MB")
    record("PASS rechazo de extension no permitida, MIME/contenido discordante y archivo >10 MB.")

    code, activity = api("POST", f"/cursos/{course_id}/actividades", {
        "titulo": f"Proyecto de equipo {run_id}",
        "ponderacion": "60.00",
        "instrucciones": "Entregar un documento y declarar coautores.",
        "recursos": [{"titulo": "Guia", "tipo": "archivo", "referencia": material["archivo"]["ruta_relativa"]}],
        "rubrica": [{"criterio": "Calidad", "maximo": 10}],
    }, token=professor_token)
    assert_status(code, 201, activity, "crear actividad")
    if activity["estado_detalle_mongo"] != "sincronizado":
        raise RuntimeError("El detalle de la actividad no se sincronizó a MongoDB.")
    if db_scalar(settings, "SELECT estado_detalle_mongo FROM miraiacademy.actividad WHERE actividad_id=%s", (activity["actividad_id"],)) != "sincronizado":
        raise RuntimeError("PostgreSQL no marcó el detalle de actividad como sincronizado.")
    code, rejected = api("POST", f"/cursos/{course_id}/actividades", {
        "titulo": "Exceso de ponderación", "ponderacion": "50.00"
    }, token=professor_token)
    assert_status(code, 409, rejected, "evitar ponderación activa mayor a 100")
    code, published_activity = api(
        "POST", f"/actividades/{activity['actividad_id']}/publicar", token=professor_token
    )
    assert_status(code, 200, published_activity, "publicar actividad")
    record("PASS detalle de actividad persistido en Mongo y límite de ponderación 100% aplicado en PostgreSQL.")

    email_a, pass_a, student_a, token_a = create_student(run_id, "a")
    email_b, pass_b, student_b, token_b = create_student(run_id, "b")
    for token in (token_a, token_b):
        code, enrolled = api("POST", f"/cursos/{course_id}/inscribir", token=token)
        assert_status(code, 200, enrolled, "inscribir coautor")
    _, _, outsider, outsider_token = create_student(run_id, "fuera")

    fields = {
        "coautores": json.dumps([student_a["usuario_id"], student_b["usuario_id"]]),
        "contenido": "Entrega colaborativa de validacion",
    }
    code, delivery = multipart(
        f"/actividades/{activity['actividad_id']}/entregas", fields, token_a,
        [("archivos", "entrega.pdf", "application/pdf", pdf)],
    )
    assert_status(code, 201, delivery, "crear entrega grupal")
    if delivery["estado_grafo"] != "sincronizado":
        raise RuntimeError(f"La coautoria no se proyecto: {delivery['estado_grafo']}")
    code, rejected = multipart(
        f"/actividades/{activity['actividad_id']}/entregas",
        {"coautores": json.dumps([student_a["usuario_id"], outsider["usuario_id"]]), "contenido": "invalida"},
        token_a,
    )
    assert_status(code, 422, rejected, "rechazar coautor no inscrito")

    async def retry_delivery_projection():
        mongo_client = AsyncMongoClient(settings.mongo_uri.get_secret_value())
        graph_driver = AsyncGraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_username, settings.neo4j_password.get_secret_value()),
            max_transaction_retry_time=2.0,
        )
        try:
            database = mongo_client[settings.mongo_database]
            saved = await database.entregas.find_one({"_id": __import__("bson").ObjectId(delivery["entrega_id"])})
            await project_delivery(graph_driver, database, saved)
        finally:
            await graph_driver.close()
            await mongo_client.close()

    asyncio.run(retry_delivery_projection(), loop_factory=asyncio.SelectorEventLoop)
    collaboration_query = "MATCH (a:Estudiante {usuario_id:$first})-[r:COLABORO_CON]-(b:Estudiante {usuario_id:$second}) RETURN r.veces_colaborado AS n, r.entrega_ids AS ids"
    with GraphDatabase.driver(
        settings.neo4j_uri, auth=(settings.neo4j_username, settings.neo4j_password.get_secret_value())
    ) as driver:
        with driver.session() as session:
            relation = session.run(collaboration_query, first=student_a["usuario_id"], second=student_b["usuario_id"]).single()
    if relation is None or relation["n"] != 1 or str(delivery["entrega_id"]) not in relation["ids"]:
        raise RuntimeError("Neo4j no guardó COLABORO_CON idempotente con el ID de entrega.")

    code, common_grade = api("POST", f"/entregas/{delivery['entrega_id']}/calificar", {
        "nota": "9.50", "observaciones": "Nota común del equipo"
    }, token=professor_token)
    assert_status(code, 200, common_grade, "calificar equipo")
    with connect(settings.postgres_dsn.get_secret_value(), row_factory=dict_row) as connection:
        grades = connection.execute(
            "SELECT estudiante_id, nota, entrega_id FROM miraiacademy.calificacion WHERE actividad_id=%s ORDER BY estudiante_id",
            (activity["actividad_id"],),
        ).fetchall()
    if len(grades) != 2 or any(str(row["nota"]) != "9.50" or row["entrega_id"] != delivery["entrega_id"] for row in grades):
        raise RuntimeError("La nota común no se aplicó en filas SQL independientes por estudiante.")
    code, individual = api("PATCH", f"/entregas/{delivery['entrega_id']}/calificaciones/{student_b['usuario_id']}", {
        "nota": "8.25", "observaciones": "Ajuste individual"
    }, token=professor_token)
    assert_status(code, 200, individual, "ajuste individual")
    with connect(settings.postgres_dsn.get_secret_value(), row_factory=dict_row) as connection:
        final_grades = connection.execute(
            "SELECT estudiante_id, nota FROM miraiacademy.calificacion WHERE actividad_id=%s ORDER BY estudiante_id",
            (activity["actividad_id"],),
        ).fetchall()
    note_map = {str(row["estudiante_id"]): str(row["nota"]) for row in final_grades}
    if note_map[str(student_a["usuario_id"])] != "9.50" or note_map[str(student_b["usuario_id"])] != "8.25":
        raise RuntimeError("El ajuste individual modificó estudiantes incorrectos.")
    record("PASS entrega grupal, reintento idempotente COLABORO_CON (contador=1), nota comun y ajuste individual.")

    with MongoClient(settings.mongo_uri.get_secret_value()) as client:
        mongo_delivery = client[settings.mongo_database].entregas.find_one({"_id": __import__("bson").ObjectId(delivery["entrega_id"])})
        if mongo_delivery["estado_grafo"]["estado"] != "sincronizado":
            raise RuntimeError("La entrega no conserva estado_grafo sincronizado en Mongo.")
        mirror = mongo_delivery.get("calificaciones", {}).get("notas", [])
    mirror_map = {item["estudiante_id"]: item["nota"] for item in mirror}
    if mirror_map.get(str(student_a["usuario_id"])) != 9.5 or mirror_map.get(str(student_b["usuario_id"])) != 8.25:
        raise RuntimeError("El espejo Mongo no refleja el ajuste individual registrado en PostgreSQL.")

    code, network = api("GET", f"/cursos/{course_id}/colaboraciones", token=professor_token)
    assert_status(code, 200, {"detail": network}, "consulta red de curso")
    if len(network) != 1 or network[0]["veces_colaborado"] != 1:
        raise RuntimeError(f"Consulta de red inesperada: {network}")
    code, student_network = api("GET", "/estudiantes/me/colaboraciones", token=token_a)
    assert_status(code, 200, {"detail": student_network}, "red del estudiante")
    record("PASS consulta de red del curso/estudiante en Neo4j y metadata de calificación reflejada en Mongo.")

    code, interests = api("PUT", "/estudiantes/me/intereses", {
        "tema_ids": [themes["interest"]["tema_id"]]
    }, token=token_a)
    assert_status(code, 200, interests, "asignar intereses")
    code, base_enrollment = api("POST", f"/cursos/{base_course['curso_id']}/inscribir", token=token_a)
    assert_status(code, 200, base_enrollment, "inscribir curso prerrequisito")
    with connect(settings.postgres_dsn.get_secret_value()) as connection:
        connection.execute(
            "UPDATE miraiacademy.inscripcion SET estado='completada' WHERE estudiante_id=%s AND curso_id=%s",
            (student_a["usuario_id"], base_course["curso_id"]),
        )
    code, recommendations = api("GET", "/recomendaciones/cursos", token=token_a)
    assert_status(code, 200, {"detail": recommendations}, "consultar recomendaciones")
    recommendation_map = {item["curso_id"]: item["motivo"] for item in recommendations}
    if recommendation_map.get(interest_course["curso_id"]) != "intereses":
        raise RuntimeError(f"No se recomend? el curso por intereses: {recommendations}")
    if recommendation_map.get(advanced_course["curso_id"]) != "prerrequisitos_cubiertos":
        raise RuntimeError(f"No se recomend? el curso por prerrequisito completado: {recommendations}")
    record("PASS intereses, especialidad docente, prerrequisito sin ciclos y recomendaciones por interes/prerrequisito.")

    results.insert(0, f"Validacion segundo incremento — {datetime.now().astimezone().isoformat(timespec='seconds')} — run {run_id}")
    evidence_path = ROOT / "Implementacion" / "evidencia" / "incremento2_smoke.txt"
    evidence_path.write_text("\n".join(results) + "\n", encoding="utf-8")
    print(f"Evidencia guardada en {evidence_path.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
