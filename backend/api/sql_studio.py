from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from typing import Optional, Dict, Any
from backend.data.duckdb_engine import duckdb_engine
from backend.data.store import dataset_store
from backend.api.security_deps import get_optional_identity

router = APIRouter(prefix="/api/sql", tags=["sql"])

class SQLQueryRequest(BaseModel):
    sql: str
    limit: int = 100
    dataset_id: Optional[str] = None

@router.post("/execute")
def execute_sql(
    req: SQLQueryRequest,
    share_token: Optional[str] = None,
    identity: Optional[Dict[str, Any]] = Depends(get_optional_identity)
):
    owner_email = identity.get("email") if identity else None
    token = share_token or (identity.get("share_token") if identity else None)
    ds = dataset_store.get_dataset(req.dataset_id, owner_email=owner_email, share_token=token)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found or access denied.")
    try:
        res = duckdb_engine.query_isolated(req.sql, ds["df"], dataset_id=ds["id"], limit=req.limit)
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/schema")
def get_schema(
    dataset_id: Optional[str] = Query(None),
    share_token: Optional[str] = None,
    identity: Optional[Dict[str, Any]] = Depends(get_optional_identity)
):
    owner_email = identity.get("email") if identity else None
    token = share_token or (identity.get("share_token") if identity else None)
    ds = dataset_store.get_dataset(dataset_id, owner_email=owner_email, share_token=token)
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found or access denied.")
    schema = [{"column_name": str(col), "column_type": str(dtype)} for col, dtype in ds["df"].dtypes.items()]
    return {"schema": schema}
