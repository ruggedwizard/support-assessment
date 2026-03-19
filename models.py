from datetime import datetime
from typing import List, Dict, Any, Optional
from enum import Enum
from pydantic import BaseModel

class FieldType(str, Enum):
    TEXT = "text"
    NUMBER = "number"
    DROPDOWN = "dropdown"
    EMAIL = "email"
    CHECKBOX = "checkbox"
    TABLE = "table"
    COMPUTED = "computed"

class Condition(BaseModel):
    field: str
    operator: str  # e.g., "equals", "not_equals", "greater_than", "less_than"
    value: Any

class FieldSchema(BaseModel):
    name: str
    label: str
    type: FieldType
    required: bool = False
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    options: Optional[List[str]] = None # For dropdown
    expression: Optional[str] = None # For computed
    visible_if: Optional[Condition] = None

class Schema(BaseModel):
    fields: List[FieldSchema]

class FormVersion(BaseModel):
    version_id: int
    schema: Schema
    created_at: datetime
    changelog: Optional[List[Dict[str, Any]]] = None

class Form(BaseModel):
    id: Optional[str] = None
    name: str
    versions: List[FormVersion]
    current_version: int

class SubmissionData(BaseModel):
    data: Dict[str, Any]
    version_id: Optional[int] = None

class Submission(BaseModel):
    id: Optional[str] = None
    form_id: str
    version_id: int
    data: Dict[str, Any]
    submitted_at: datetime
