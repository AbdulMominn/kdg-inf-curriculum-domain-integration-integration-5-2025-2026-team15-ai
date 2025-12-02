from fastapi import APIRouter, HTTPException
from backend.api.schemas import AIMoveRequest, AIMoveResponse
from backend.core.mcts import mcts_search

router = APIRouter()
_SKILL_TO_SIMS = {"easy": 200, "medium": 1000, "hard": 4000}

@router.post("/v1/move", response_model=AIMoveResponse)
def move(req: AIMoveRequest):
    if req.mark not in ("X", "O"):
        raise HTTPException(status_code=400, detail="Invalid mark")
    sims = _SKILL_TO_SIMS.get(req.skill.lower(), 1000)
    (r, c), stats = mcts_search(req.board, req.mark, simulations=sims)
    return AIMoveResponse(row=r, col=c, stats=stats)
