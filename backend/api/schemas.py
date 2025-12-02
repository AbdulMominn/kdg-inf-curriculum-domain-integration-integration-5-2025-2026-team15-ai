from pydantic import BaseModel

class AIMoveRequest(BaseModel):
    board: list[list[str]]
    mark: str
    skill: str = "medium"

class AIMoveResponse(BaseModel):
    row: int
    col: int
    stats: dict | None = None
