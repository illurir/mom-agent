from fastapi import APIRouter, HTTPException
from app.auth.google import is_authenticated, run_oauth_flow

router = APIRouter()


@router.get("/status")
async def auth_status():
    return {"authenticated": is_authenticated()}


@router.get("/login")
async def auth_login():
    try:
        run_oauth_flow()
        return {"status": "authenticated"}
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))
