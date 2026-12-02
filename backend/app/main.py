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
    return {"status": "ok"}