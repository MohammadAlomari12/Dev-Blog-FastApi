from fastapi import APIRouter, Depends
from httpx import Auth

from app.api.dependencies import get_auth_controller
from app.controllers.auth_controller import AuthController
from app.schemas import AuthorRead, TokenRead, loginRequest
from app.infrastructure.database.models import Author, User

router = APIRouter(prefix="/auth")

@router.post("/login", response_model=TokenRead)
def login(
    request: loginRequest,
    auth_controller: AuthController = Depends(get_auth_controller),
) -> TokenRead:
    token = auth_controller.login(
        username=request.username,
        password=request.password,
    )
    return TokenRead(access_token=token)