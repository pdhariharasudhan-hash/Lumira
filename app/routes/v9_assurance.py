from fastapi import APIRouter,File,Form,HTTPException,Query,UploadFile
from pydantic import BaseModel,ConfigDict,StrictBool
from app.routes.personal_os import perform
from app.services.personal.v9_assurance_service import backup_rehearsal,weekly_review,local_self_checks
router=APIRouter(prefix="/v9-assurance")
class Confirm(BaseModel):
    model_config=ConfigDict(extra="forbid")
    confirmed:StrictBool
@router.get("/weekly-review")
def review(offset_minutes:int=Query(330,ge=-840,le=840)):
    return perform(lambda:weekly_review(offset_minutes))
@router.post("/self-check")
def self_check(body:Confirm):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return local_self_checks()
@router.post("/backup-rehearsal")
async def backup(file:UploadFile=File(...),confirmed:bool=Form(...)):
    if confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    if not (file.filename or "").lower().endswith(".zip"):raise HTTPException(422,"Select a ZIP backup")
    data=await file.read(5*1024*1024+1)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(lambda:perform(lambda:backup_rehearsal(data)))


@router.get("/diagnostics")
def diagnostics():
    from app.services.personal.v9_health_service import diagnostic_review
    return perform(diagnostic_review)

@router.get("/resource-review")
def resource_review():
    from app.services.personal.v9_health_service import resource_review as review
    return perform(review)


@router.get("/check-suite")
def check_catalog():
    from app.services.personal.v9_check_suite import catalog
    return catalog()

@router.post("/check-suite/{identifier}")
def check_run(identifier:str,body:Confirm):
    from app.services.personal.v9_check_suite import run_check
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return perform(lambda:run_check(identifier))
