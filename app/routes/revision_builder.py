from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,StrictBool
from app.routes.local_operations import perform
from app.services.desktop.revision_app_builder import RevisionAppBuilder

router=APIRouter(prefix="/revision-builder")
class Card(BaseModel):
    model_config=ConfigDict(extra="forbid")
    subject:str=Field(min_length=1,max_length=60)
    question:str=Field(min_length=1,max_length=300)
    answer:str=Field(min_length=1,max_length=1000)
class Request(BaseModel):
    model_config=ConfigDict(extra="forbid")
    title:str=Field(min_length=1,max_length=100)
    cards:list[Card]=Field(min_length=1,max_length=30)
    grouped:StrictBool=True
    confirmed:StrictBool
@router.post("/develop")
def develop(body:Request):
    if body.confirmed is not True:raise HTTPException(409,"Confirm the local app generation")
    return perform(lambda:RevisionAppBuilder().develop(body.title,[c.model_dump() for c in body.cards],body.grouped))


@router.get("/{identifier}/preview")
def preview(identifier:str):
    from fastapi.responses import HTMLResponse
    markup=perform(lambda:RevisionAppBuilder().preview(identifier))
    return HTMLResponse(markup,headers={
        "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; sandbox; frame-ancestors 'self'; base-uri 'none'; form-action 'none'",
        "X-Content-Type-Options":"nosniff",
        "Referrer-Policy":"no-referrer",
        "Permissions-Policy":"camera=(), microphone=(), geolocation=()",
        "Cache-Control":"no-store"
    })
