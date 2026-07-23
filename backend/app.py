"""FastAPI application entrypoint."""
import time
import uuid
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from backend.config import settings
from backend.exceptions import ApplicationError
from backend.logger import configure_logging, get_logger
from backend.routes import router

configure_logging()
logger = get_logger(__name__)
app = FastAPI(title="YouTube AI Backend")
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_methods=["GET", "POST", "OPTIONS"], allow_headers=["Content-Type", "X-Request-ID"])

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", uuid.uuid4().hex)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled request error request_id=%s", request_id)
            raise
        response.headers["X-Request-ID"] = request_id
        logger.info("Request completed request_id=%s method=%s path=%s status=%s duration_ms=%.1f", request_id, request.method, request.url.path, response.status_code, (time.perf_counter() - start) * 1000)
        return response

app.add_middleware(RequestLoggingMiddleware)

@app.on_event("startup")
async def startup() -> None:
    logger.info("Server startup")

@app.exception_handler(ApplicationError)
async def application_error_handler(_: Request, exc: ApplicationError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"success": False, "message": exc.message, "error": exc.error})

@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"success": False, "message": "Invalid request data.", "error": "validation_error"})

@app.exception_handler(Exception)
async def unexpected_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unexpected application error")
    return JSONResponse(status_code=500, content={"success": False, "message": "An unexpected error occurred.", "error": "internal_error"})

@app.get("/")
async def root() -> dict:
    return {"success": True, "status": "running", "data": {"status": "running"}}

@app.get("/health")
async def health() -> dict:
    return {"success": True, "status": "healthy", "data": {"status": "healthy"}}

app.include_router(router)
