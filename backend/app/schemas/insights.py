from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class TopicSet(BaseModel):
    tema_ids: list[UUID] = Field(max_length=100)

    @field_validator("tema_ids")
    @classmethod
    def unique_topics(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("No repitas temas.")
        return value


class PrerequisiteSet(BaseModel):
    prerrequisito_ids: list[UUID] = Field(max_length=100)

    @field_validator("prerrequisito_ids")
    @classmethod
    def unique_prerequisites(cls, value: list[UUID]) -> list[UUID]:
        if len(set(value)) != len(value):
            raise ValueError("No repitas prerrequisitos.")
        return value
