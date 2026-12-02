"""
Punto de entrada principal de la aplicación FastAPI.

Inicializa la instancia `app`, registra los routers de autenticación, usuarios
y llamadas, define el manejador global de errores de validación y expone el
endpoint `/health` para comprobaciones de estado.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.routers.auth import router as auth_router
from app.routers.users import router as users_router
from app.routers.calls import router as calls_router


app = FastAPI(
    title="Private Communication API",
    description="Private communication system for residential buildings.",
    version="1.0.0"
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):
    """Sanitiza los errores de validación de Pydantic antes de responder al cliente.

    Devuelve únicamente la ubicación (`loc`) y el tipo de error (`type`),
    evitando reflejar valores de entrada sensibles (como contraseñas) o detalles
    internos de esquema.

    Args:
        request: Petición HTTP que provocó el error de validación.
        exc: Excepción con la lista de errores detectados por FastAPI/Pydantic.

    Returns:
        JSONResponse: Respuesta HTTP 422 con la lista sanitizada de errores.
    """

    errors = [
        {
            "loc": error["loc"],
            "type": error["type"]
        }
        for error in exc.errors()
    ]

    return JSONResponse(
        status_code=422,
        content={"detail": errors}
    )


app.include_router(auth_router)
app.include_router(users_router)
app.include_router(calls_router)

@app.get("/health")
def health_check():
    """Endpoint ligero para verificar que el servidor ASGI está operativo."""
    return {"status": "ok"}