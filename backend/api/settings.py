from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, Optional
from backend.data.mongo_manager import mongo_manager
from backend.api.security_deps import get_authenticated_identity

router = APIRouter(prefix="/api/settings", tags=["User Settings"])


class UserSettingsRequest(BaseModel):
    theme: str = "dark"
    preferences: Optional[Dict[str, Any]] = None


@router.get("")
def get_settings(identity: Dict[str, Any] = Depends(get_authenticated_identity)):
    email = identity.get("email")
    if not email:
        raise HTTPException(status_code=401, detail="Authentication required.")
    return mongo_manager.get_user_settings(email)


@router.put("")
def update_settings(
    req: UserSettingsRequest,
    identity: Dict[str, Any] = Depends(get_authenticated_identity)
):
    email = identity.get("email")
    if not email:
        raise HTTPException(status_code=401, detail="Authentication required.")
    try:
        saved = mongo_manager.save_user_settings(email, theme=req.theme, preferences=req.preferences)
        return {"success": True, "settings": saved}
    except RuntimeError as err:
        raise HTTPException(status_code=503, detail=str(err))
