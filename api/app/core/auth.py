# api/app/core/auth.py

import jwt
from jwt import PyJWKClient
from fastapi import Header, HTTPException

SUPABASE_PROJECT_URL = "https://fnwefsjbfrbzetobcfyp.supabase.co"
JWKS_URL = f"{SUPABASE_PROJECT_URL}/auth/v1/.well-known/jwks.json"

# Fetches and caches Supabase's public signing keys.
# PyJWKClient handles caching internally so we don't refetch on every request.
_jwks_client = PyJWKClient(JWKS_URL)


# api/app/core/auth.py — update get_current_user

from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.user import User
import uuid as uuid_lib

async def get_current_user(authorization: str = Header(...)) -> str:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or malformed Authorization header.")

    token = authorization.removeprefix("Bearer ").strip()

    try:
        signing_key = _jwks_client.get_signing_key_from_jwt(token)
        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["ES256"],
            audience="authenticated",
        )
    except jwt.PyJWTError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")

    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Token missing user identifier.")

    email = payload.get("email", "")

    # Auto-create users row if it doesn't exist yet
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.id == uuid_lib.UUID(user_id))
        )
        existing = result.scalar_one_or_none()
        if not existing:
            new_user = User(id=uuid_lib.UUID(user_id), email=email)
            session.add(new_user)
            await session.commit()

    return user_id

