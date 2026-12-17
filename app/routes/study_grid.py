from fastapi import APIRouter
from pydantic import BaseModel,ConfigDict,Field
from app.routes.local_operations import perform
from app.services.personal.grid_puzzle_service import inspect_board,solve_board

router=APIRouter(prefix="/study-grid")
class Board(BaseModel):
    model_config=ConfigDict(extra="forbid")
    rows:list[str]=Field(min_length=2,max_length=8)

@router.post("/inspect")
def inspect(body:Board):
    return perform(lambda:inspect_board(body.rows))

@router.post("/solve")
def solve(body:Board):
    return perform(lambda:solve_board(body.rows))
