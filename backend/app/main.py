from fastapi import FastAPI

app = FastAPI(
    title="Private Communication API",
    description="Private communication system for residential buildings.",
    version="1.0.0"
)


@app.get("/health")
def health_check():
    return {"status": "ok"} 