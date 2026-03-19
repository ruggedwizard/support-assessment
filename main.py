import os
from fastapi import FastAPI, status, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from motor.motor_asyncio import AsyncIOMotorClient

from models import Form, Schema, Submission, SubmissionData
from exceptions import FormNotFoundError, SchemaValidationError, SubmissionValidationError
from engine import FormEngine

app = FastAPI(title="David Isaac Form Engine API")

"""
    Custom Error Handlers
"""
@app.exception_handler(FormNotFoundError)
async def form_not_found_handler(request: Request, exc: FormNotFoundError):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"error": "Not Found", "message": exc.message},
    )

@app.exception_handler(SchemaValidationError)
async def schema_validation_handler(request: Request, exc: SchemaValidationError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"error": "Schema Validation Error", "message": exc.message},
    )

@app.exception_handler(SubmissionValidationError)
async def submission_validation_handler(request: Request, exc: SubmissionValidationError):
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Submission Validation Error", 
            "message": exc.message,
            "field_errors": exc.errors,
            "schema_version_used": exc.version_used
        },
    )

"""
    Setup Motor and Engine
    To Make Connection to the Mongo DB 
"""
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
client = AsyncIOMotorClient(MONGO_URI)
form_engine = FormEngine(client)

class CreateFormReq(BaseModel):
    name: str
    schema_def: Schema

@app.post("/forms", response_model=Form, status_code=status.HTTP_201_CREATED)
async def api_create_form(req: CreateFormReq):
    return await form_engine.create_form(name=req.name, schema=req.schema_def)

@app.put("/forms/{form_id}", response_model=Form)
async def api_update_form(form_id: str, schema_def: Schema):
    return await form_engine.update_form(form_id=form_id, schema=schema_def)

@app.post("/forms/{form_id}/validate")
async def api_validate_submission(form_id: str, sub: SubmissionData):
    """Dry-run validation without saving"""
    form = await form_engine.get_form(form_id)
    try:
        return form_engine.validate_submission(sub.data, form, sub.version_id)
    except SubmissionValidationError as exc:
        return {
            "valid": False,
            "field_errors": exc.errors,
            "schema_version_used": exc.version_used
        }

@app.post("/forms/{form_id}/submit", response_model=Submission, status_code=status.HTTP_201_CREATED)
async def api_submit(form_id: str, sub: SubmissionData):
    return await form_engine.submit(form_id, sub)

@app.get("/forms/{form_id}/submissions")
async def api_get_submissions(form_id: str):
    return await form_engine.all_submissions(form_id)
