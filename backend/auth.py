"""
Auth — JWT dependency for FastAPI routes.

In production: pass Supabase JWT in Authorization: Bearer <token> header.
In dev/demo mode (APP_SECRET_KEY = "changeme"): falls back to DEMO_USER_ID
so the app works without real auth configured.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from config import settings

# ===== CONSTANTS =====
DEMO_USER_ID = "00000000-0000-0000-0000-000000000001"
DEV_MODE_SECRET = "changeme"
ALGORITHM = "HS256"

# Optional bearer — won't raise 403 if header is missing (allows demo mode)
bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """
    Extract user_id from a Supabase JWT token.

    - If no token provided AND running in dev mode → returns DEMO_USER_ID
    - If no token provided AND in production → raises 401
    - If token is invalid → raises 401
    - If token is valid → returns the user's UUID (sub claim)
    """
    is_dev_mode = settings.APP_SECRET_KEY == DEV_MODE_SECRET

    # No token provided
    if credentials is None:
        if is_dev_mode:
            return DEMO_USER_ID
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials

    # Dev mode: accept any token or no token
    if is_dev_mode:
        try:
            payload = jwt.decode(
                token,
                settings.APP_SECRET_KEY,
                algorithms=[ALGORITHM],
                options={"verify_exp": False},
            )
            return payload.get("sub", DEMO_USER_ID)
        except JWTError:
            # In dev mode, bad token still falls back to demo user
            return DEMO_USER_ID

    # Production: strict JWT validation
    try:
        payload = jwt.decode(
            token,
            settings.APP_SECRET_KEY,
            algorithms=[ALGORITHM],
        )
        user_id: str = payload.get("sub")
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token: missing user ID",
            )
        return user_id
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )
