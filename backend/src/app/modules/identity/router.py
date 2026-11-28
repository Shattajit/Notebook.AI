from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from app.core.config import Settings
from app.modules.identity import service
from app.modules.identity.dependencies import CurrentUser, auth_rate_limit
from app.modules.identity.schemas import LoginRequest, RegisterRequest, UserOut
from app.modules.identity.security import csrf_token_for
from app.shared.infrastructure.deps import SessionDep, SettingsDep

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookies(request: Request, response: Response, settings: Settings, token: str) -> None:
    common = {
        "max_age": settings.session_ttl_hours * 3600,
        "path": "/",
        "secure": settings.cookie_secure,
        "samesite": settings.cookie_samesite,
    }
    response.set_cookie(settings.session_cookie_name, token, httponly=True, **common)
    secret = request.app.state.secrets.session_secret.get_secret_value()
    # Readable by the frontend so it can echo it back in the CSRF header.
    response.set_cookie(
        settings.csrf_cookie_name, csrf_token_for(secret, token), httponly=False, **common
    )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    _: None = Depends(auth_rate_limit),
):
    user = await service.register_user(
        session, settings, body.email, body.password, body.display_name
    )
    token = await service.start_session(session, settings, user)
    _set_cookies(request, response, settings, token)
    return user


@router.post("/login", response_model=UserOut)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    session: SessionDep,
    settings: SettingsDep,
    _: None = Depends(auth_rate_limit),
):
    user = await service.authenticate(session, body.email, body.password)
    token = await service.start_session(session, settings, user)
    _set_cookies(request, response, settings, token)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    session: SessionDep,
    settings: SettingsDep,
    _user: CurrentUser,
) -> Response:
    await service.revoke_session(session, request.cookies.get(settings.session_cookie_name, ""))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return response


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser):
    return user
