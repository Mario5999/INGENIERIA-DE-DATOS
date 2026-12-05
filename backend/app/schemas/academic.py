from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ThemeCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=160)
    slug: str | None = Field(default=None, max_length=180)
    descripcion: str | None = None

    @field_validator("nombre")
    @classmethod
    def strip_name(cls, value: str) -> str:
        result = value.strip()
        if not result:
            raise ValueError("El nombre no puede estar vacío.")
        return result


class CourseCreate(BaseModel):
    nombre: str = Field(min_length=1, max_length=180)
    descripcion: str | None = None
    tema_ids: list[UUID] = Field(min_length=1, max_length=30)

    @field_validator("nombre")
    @classmethod
    def strip_name(cls, value: str) -> str:
        result = value.strip()
        if not result:
            raise ValueError("El nombre no puede estar vacío.")
        return result


class ThemeResponse(BaseModel):
    tema_id: UUID
    nombre: str
    slug: str
    descripcion: str | None = None


class CourseResponse(BaseModel):
    curso_id: UUID
    nombre: str
    slug: str
    descripcion: str | None
    estado: str
    temas: list[ThemeResponse]
    sincronizacion_grafo: str | None = None


class EnrollmentResponse(BaseModel):
    inscripcion_id: int
    curso_id: UUID
    estudiante_id: UUID
    estado: str
    sincronizacion_grafo: str
