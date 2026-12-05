from datetime import datetime
from decimal import Decimal
from typing import Any
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class ResourceReference(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    tipo: Literal["archivo", "enlace"]
    referencia: str = Field(min_length=1, max_length=1000)


class RubricItem(BaseModel):
    criterio: str = Field(min_length=1, max_length=200)
    descripcion: str | None = None
    maximo: Decimal = Field(ge=Decimal("0"), le=Decimal("10"))


class ActivityCreate(BaseModel):
    titulo: str = Field(min_length=1, max_length=200)
    fecha_limite: datetime | None = None
    ponderacion: Decimal = Field(ge=Decimal("0"), le=Decimal("100"))
    instrucciones: str = ""
    recursos: list[ResourceReference] = Field(default_factory=list)
    rubrica: list[RubricItem] = Field(default_factory=list)

    @field_validator("titulo")
    @classmethod
    def strip_title(cls, value: str) -> str:
        result = value.strip()
        if not result:
            raise ValueError("El título no puede estar vacío.")
        return result


class ActivityResponse(BaseModel):
    actividad_id: UUID
    curso_id: UUID
    titulo: str
    fecha_limite: datetime | None
    ponderacion: float
    estado: str
    estado_detalle_mongo: str


class GradeRequest(BaseModel):
    nota: Decimal = Field(ge=Decimal("0"), le=Decimal("10"))
    observaciones: str | None = None


class IndividualGradeRequest(GradeRequest):
    estudiante_id: UUID


class SubmissionResponse(BaseModel):
    entrega_id: str
    actividad_id: UUID
    curso_id: UUID
    coautores: list[UUID]
    estado_grafo: str
    version: int


class SubmissionForm(BaseModel):
    coautores: list[UUID] = Field(min_length=1, max_length=20)
    contenido: Any = None

    @field_validator("coautores")
    @classmethod
    def unique_coauthors(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("No repitas coautores.")
        return value


class CollaborationResponse(BaseModel):
    estudiante_id: UUID
    colaborador_id: UUID
    veces_colaborado: int
    entregas_compartidas: list[str]


class CourseRecommendation(BaseModel):
    curso_id: UUID
    nombre: str
    slug: str
    temas_coincidentes: list[str]
    motivo: str
