from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..agent.sql_agent import execute_sql
from ..database.connection import get_db

router = APIRouter(
    prefix="/agent",
    tags=["AI Agent"],
)


class AgentQueryRequest(BaseModel):
    question: str


@router.post("/query")
def agent_query(
    body: Optional[AgentQueryRequest] = None,
    question: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = (body.question if body else question) or ""
    if not q.strip():
        raise HTTPException(status_code=422, detail="question is required")

    try:
        return execute_sql(q.strip(), db)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))