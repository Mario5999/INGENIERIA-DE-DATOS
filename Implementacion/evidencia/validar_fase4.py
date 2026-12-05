"""Prueba manual reproducible del flujo JWT, Outbox y recuperación de Neo4j."""

from __future__ import annotations

import json
import secrets
import subprocess
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

from neo4j import GraphDatabase
from psycopg import connect
from psycopg.rows import dict_row
from pwdlib import PasswordHash

from app.core.config import get_settings

ROOT = Path(__file__).resolve().parents[2]
BASE_URL = "http://127.0.0.1:8000"
COMPOSE = ["docker", "compose", "--env-file", "Implementacion/.env.example"]
password_hasher = PasswordHash.recommended()
evidence: list[str] = []


def record(message: str) -> None:
    print(message, flush=True)
    evidence.append(message)


def api(method: str, path: str, data: dict | None = None, token: str | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = json.dumps(data).encode("utf-8") if data is not None else None
    request = Request(f"{BASE_URL}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=20) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except HTTPError as exc:
        raw = exc.read()
        if not raw:
            return exc.code, {}
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"detail": raw.decode("utf-8", errors="replace")[:500]}
    except URLError as exc:
        raise RuntimeError(f"No se pudo contactar la API en {path}: {exc.reason}") from exc


def expect(status_code: int, expected: int, result: dict, label: str) -> dict:
    if status_code != expected:
        raise RuntimeError(f"{label}: se esperaba HTTP {expected}, se recibió {status_code}; {result.get('detail', 'sin detalle')}")
    return result


def login(email: str, password: str) -> str:
    code, result = api("POST", "/auth/login", {"correo": email, "password": password})
    expect(code, 200, result, "login")
    if result.get("token_type") != "bearer" or not result.get("access_token"):
        raise RuntimeError("La respuesta de login no contiene un token Bearer válido.")
    return result["access_token"]


def seed_staff(settings, run_id: str) -> tuple[str, str, str, str]:
    admin_email = f"smoke-admin-{run_id}@example.com"
    teacher_email = f"smoke-profesor-{run_id}@example.com"
    admin_password = secrets.token_urlsafe(24)
    teacher_password = secrets.token_urlsafe(24)
    admin_id, teacher_id = uuid4(), uuid4()

    with connect(settings.postgres_dsn.get_secret_value(), row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT rol_id, nombre FROM miraiacademy.rol WHERE nombre IN ('Administrador', 'Profesor')")
            roles = {row["nombre"]: row["rol_id"] for row in cursor.fetchall()}
            for email, password, user_id, role_name in (
                (admin_email, admin_password, admin_id, "Administrador"),
                (teacher_email, teacher_password, teacher_id, "Profesor"),
            ):
                cursor.execute(
                    "INSERT INTO miraiacademy.usuario (usuario_id, rol_id, correo, password_hash) VALUES (%s, %s, %s, %s)",
                    (user_id, roles[role_name], email, password_hasher.hash(password)),
                )
                profile = "administrador" if role_name == "Administrador" else "profesor"
                if profile == "profesor":
                    cursor.execute(
                        "INSERT INTO miraiacademy.profesor (usuario_id, nombre, apellido) VALUES (%s, %s, %s)",
                        (user_id, "Smoke", run_id[:12]),
                    )
    return admin_email, admin_password, teacher_email, teacher_password


def db_event(settings, event_type: str, json_key: str, value: str) -> dict:
    if json_key not in {"curso_id", "estudiante_id"}:
        raise ValueError("Clave Outbox no permitida en el script de verificaci?n.")
    with connect(settings.postgres_dsn.get_secret_value(), row_factory=dict_row) as connection:
        row = connection.execute(
            f"""
            SELECT evento_id, estado, intentos
            FROM miraiacademy.outbox_evento
            WHERE tipo_evento = %s AND payload->>'{json_key}' = %s
            ORDER BY creado_en DESC LIMIT 1
            """,
            (event_type, value),
        ).fetchone()
    if row is None:
        raise RuntimeError(f"No se encontr? evento Outbox {event_type} para {json_key}={value}.")
    return row


def graph_count(settings, query: str, **params) -> int:
    with GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_username, settings.neo4j_password.get_secret_value()),
    ) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            return session.run(query, **params).single()["n"]


def docker(*args: str) -> None:
    subprocess.run(COMPOSE + list(args), cwd=ROOT, check=True, capture_output=True, text=True)


def main() -> None:
    settings = get_settings()
    started = datetime.now().astimezone().isoformat(timespec="seconds")
    run_id = uuid4().hex[:12]

    code, health = api("GET", "/health")
    expect(code, 200, health, "health inicial")
    if health.get("status") != "ready" or set(health.get("dependencies", {}).values()) != {"ok"}:
        raise RuntimeError(f"Health no reporta las tres dependencias listas: {health}")
    record("PASS /health: PostgreSQL, MongoDB y Neo4j saludables.")

    admin_email, admin_password, teacher_email, teacher_password = seed_staff(settings, run_id)
    admin_token = login(admin_email, admin_password)
    code, theme = api(
        "POST", "/temas", {"nombre": f"Smoke Tema {run_id}"}, token=admin_token
    )
    expect(code, 201, theme, "crear tema")
    record("PASS seed SQL de administrador/profesor, login JWT y alta de tema.")

    teacher_token = login(teacher_email, teacher_password)
    code, course = api(
        "POST",
        "/cursos",
        {"nombre": f"Smoke Curso {run_id}", "tema_ids": [theme["tema_id"]]},
        token=teacher_token,
    )
    expect(code, 201, course, "crear curso")
    course_id = course["curso_id"]
    if course["sincronizacion_grafo"] != "procesado":
        raise RuntimeError(f"El evento de Curso-Tema no se procesó: {course['sincronizacion_grafo']}")
    code, published = api("POST", f"/cursos/{course_id}/publicar", token=teacher_token)
    expect(code, 200, published, "publicar curso")

    student_email = f"smoke-estudiante-{run_id}@example.com"
    student_password = secrets.token_urlsafe(24)
    code, student = api(
        "POST",
        "/auth/registro",
        {"correo": student_email, "password": student_password, "nombre": "Smoke", "apellido": run_id[:12]},
    )
    expect(code, 201, student, "registro estudiante")
    student_token = login(student_email, student_password)
    code, enrollment = api("POST", f"/cursos/{course_id}/inscribir", token=student_token)
    expect(code, 200, enrollment, "inscribir estudiante")
    if enrollment["sincronizacion_grafo"] != "procesado":
        raise RuntimeError(f"El evento de inscripción no se procesó: {enrollment['sincronizacion_grafo']}")

    theme_rel = graph_count(
        settings,
        "MATCH (c:Curso {curso_id: $course_id})-[:TRATA_SOBRE]->(t:Tema {tema_id: $tema_id}) RETURN count(*) AS n",
        course_id=course_id,
        tema_id=theme["tema_id"],
    )
    enrollment_rel = graph_count(
        settings,
        "MATCH (s:Estudiante {usuario_id: $student_id})-[:INSCRITO_EN {estado: 'activa'}]->(c:Curso {curso_id: $course_id}) RETURN count(*) AS n",
        student_id=student["usuario_id"],
        course_id=course_id,
    )
    course_event = db_event(settings, "curso.temas.proyectar", "curso_id", course_id)
    enrollment_event = db_event(settings, "inscripcion.proyectar", "estudiante_id", student["usuario_id"])
    if (theme_rel, enrollment_rel, course_event["estado"], enrollment_event["estado"]) != (1, 1, "procesado", "procesado"):
        raise RuntimeError("La proyección inicial no coincide en Neo4j/Outbox.")
    record("PASS curso-tema e inscripción aparecen en Neo4j; ambos eventos Outbox están procesados.")

    second_email = f"smoke-estudiante-fallo-{run_id}@example.com"
    second_password = secrets.token_urlsafe(24)
    code, second_student = api(
        "POST",
        "/auth/registro",
        {"correo": second_email, "password": second_password, "nombre": "Smoke", "apellido": "Recuperación"},
    )
    expect(code, 201, second_student, "registro segundo estudiante")
    second_token = login(second_email, second_password)

    docker("stop", "neo4j")
    record("INFO Neo4j detenido para simular el fallo parcial.")
    try:
        code, failed_projection = api("POST", f"/cursos/{course_id}/inscribir", token=second_token)
        expect(code, 200, failed_projection, "inscripción con Neo4j detenido")
        if failed_projection["sincronizacion_grafo"] not in {"pendiente", "procesando"}:
            raise RuntimeError(f"Se esperaba sincronización pendiente: {failed_projection}")

        failure_event = db_event(settings, "inscripcion.proyectar", "estudiante_id", second_student["usuario_id"])
        deadline = time.monotonic() + 15
        while failure_event["estado"] == "procesando" and time.monotonic() < deadline:
            time.sleep(1)
            failure_event = db_event(settings, "inscripcion.proyectar", "estudiante_id", second_student["usuario_id"])
        if failure_event["estado"] != "pendiente":
            raise RuntimeError(f"El Outbox no quedó pendiente durante la caída: {failure_event['estado']}")
        record("PASS con Neo4j detenido: API devolvió HTTP 200 y el evento maestro quedó pendiente.")
    finally:
        docker("up", "-d", "--wait", "--wait-timeout", "180", "neo4j")

    recovery_deadline = time.monotonic() + 110
    recovered = False
    while time.monotonic() < recovery_deadline:
        event = db_event(settings, "inscripcion.proyectar", "estudiante_id", second_student["usuario_id"])
        if event["estado"] == "procesado":
            recovered = graph_count(
                settings,
                "MATCH (s:Estudiante {usuario_id: $student_id})-[:INSCRITO_EN {estado: 'activa'}]->(c:Curso {curso_id: $course_id}) RETURN count(*) AS n",
                student_id=second_student["usuario_id"],
                course_id=course_id,
            ) == 1
            if recovered:
                break
        time.sleep(5)
    if not recovered:
        raise RuntimeError("El worker no recuperó/proyectó la inscripción dentro de 110 segundos.")
    record("PASS tras reiniciar Neo4j: worker recuperó el evento y creó INSCRITO_EN.")

    evidence.insert(0, f"Verificación Fase 4 — {started} — run {run_id}")
    output = ROOT / "Implementacion" / "evidencia" / "fase4_smoke.txt"
    output.write_text("\n".join(evidence) + "\n", encoding="utf-8")
    print(f"Evidencia guardada en {output.relative_to(ROOT)}", flush=True)


if __name__ == "__main__":
    main()
