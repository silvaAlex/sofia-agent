from functools import lru_cache

from fastapi import APIRouter, Depends, FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.requests import Request

from src.api.v1.schemas import (
    API_VERSION,
    ChatRequest,
    ChatResponse,
    ErrorBody,
    ErrorDetailItem,
    ErrorResponse,
    HealthResponse,
)
from src.application.chat_service import ChatService
from src.config import settings
from src.infrastructure.session_store import SQLAlchemySessionStore, SessionOwnershipError

app = FastAPI(
    title="Sofia - Agente Financeiro",
    version="0.1.0",
    description="API HTTP versionada da agente financeira Sofia (contrato canônico v1).",
)
_session_store = SQLAlchemySessionStore(settings.database_url.get_secret_value())

ERROR_RESPONSES = {
    422: {"model": ErrorResponse, "description": "Erro de validação do payload"},
    500: {"model": ErrorResponse, "description": "Erro interno do servidor"},
}


@app.middleware("http")
async def add_api_version_header(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-API-Version"] = API_VERSION
    return response


@lru_cache
def get_chat_service() -> ChatService:
    from src.agent.core import run_agent
    from src.tools.knowledge_loader import load_core

    return ChatService(
        agent_runner=run_agent,
        context_provider=load_core,
        session_store=_session_store,
    )


def _health() -> HealthResponse:
    return HealthResponse(status="ok")


def _chat(req: ChatRequest, service: ChatService) -> dict:
    return service.chat(
        req.message,
        session_id=req.session_id,
        profile=req.profile,
        user_id=req.user_id,
    )


v1_router = APIRouter(prefix=f"/{API_VERSION}", tags=[API_VERSION])


@v1_router.get(
    "/health",
    response_model=HealthResponse,
    responses={500: ERROR_RESPONSES[500]},
)
def health_v1() -> HealthResponse:
    return _health()


@v1_router.post(
    "/chat",
    response_model=ChatResponse,
    response_model_exclude_none=True,
    responses=ERROR_RESPONSES,
)
def chat_v1(
    req: ChatRequest,
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return _chat(req, service)


@app.get(
    "/health",
    response_model=HealthResponse,
    responses={500: ERROR_RESPONSES[500]},
    tags=["compat"],
)
def health() -> HealthResponse:
    return _health()


@app.post(
    "/chat",
    response_model=ChatResponse,
    response_model_exclude_none=True,
    responses=ERROR_RESPONSES,
    tags=["compat"],
)
def chat(
    req: ChatRequest,
    service: ChatService = Depends(get_chat_service),
) -> dict:
    return _chat(req, service)


app.include_router(v1_router)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [
        ErrorDetailItem(
            field=".".join(str(part) for part in err.get("loc", ()) if part != "body") or None,
            message=err.get("msg", "Invalid value"),
            type=err.get("type"),
        )
        for err in exc.errors()
    ]
    payload = ErrorResponse(
        detail="Validation error",
        error=ErrorBody(
            code="validation_error",
            message="Invalid request payload",
            details=details,
        ),
    )
    return JSONResponse(
        status_code=422,
        content=payload.model_dump(exclude_none=True),
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    detail_text = exc.detail if isinstance(exc.detail, str) else "HTTP error"
    payload = ErrorResponse(
        detail=detail_text,
        error=ErrorBody(
            code=f"http_{exc.status_code}",
            message=detail_text,
        ),
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=payload.model_dump(exclude_none=True),
    )


@app.exception_handler(SessionOwnershipError)
async def handle_session_ownership_error(
    request: Request, exc: SessionOwnershipError
) -> JSONResponse:
    payload = ErrorResponse(
        detail="Session does not belong to this user",
        error=ErrorBody(
            code="http_403",
            message="Session does not belong to this user",
        ),
    )
    return JSONResponse(status_code=403, content=payload.model_dump(exclude_none=True))


@app.exception_handler(Exception)
async def handle_internal_error(request: Request, exc: Exception) -> JSONResponse:
    payload = ErrorResponse(
        detail="Internal server error",
        error=ErrorBody(
            code="internal_error",
            message="Internal server error",
        ),
    )
    return JSONResponse(
        status_code=500,
        content=payload.model_dump(exclude_none=True),
    )
