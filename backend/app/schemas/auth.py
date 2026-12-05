from pydantic import BaseModel, EmailStr, Field, field_validator


class StudentRegistration(BaseModel):
    correo: EmailStr
    password: str = Field(min_length=8, max_length=128)
    nombre: str = Field(min_length=1, max_length=120)
    apellido: str = Field(min_length=1, max_length=120)

    @field_validator("nombre", "apellido")
    @classmethod
    def strip_names(cls, value: str) -> str:
        result = value.strip()
        if not result:
            raise ValueError("El campo no puede estar vacío.")
        return result


class LoginRequest(BaseModel):
    correo: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    rol: str


class StudentRegistrationResponse(BaseModel):
    usuario_id: str
    correo: EmailStr
    rol: str = "estudiante"
