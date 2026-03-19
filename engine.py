from datetime import datetime
from typing import List, Dict, Any, Optional
from bson import ObjectId

from models import Form, FormVersion, Schema, Submission, FieldType, Condition, SubmissionData
from exceptions import FormNotFoundError, SchemaValidationError, SubmissionValidationError
from utils import evaluate_expression, validate_schema_internals, generate_changelog

class FormEngine:
    def __init__(self, db_client):
        self.db = db_client["form_engine"]
        self.forms = self.db["forms"]
        self.submissions = self.db["submissions"]

    def _doc_to_form(self, doc: dict) -> Form:
        doc["id"] = str(doc.pop("_id"))
        return Form(**doc)

    def _check_id_format(self, form_id: str):
        if not ObjectId.is_valid(form_id):
            raise FormNotFoundError(form_id)

    async def get_form(self, form_id: str) -> Form:
        self._check_id_format(form_id)
        form_doc = await self.forms.find_one({"_id": ObjectId(form_id)})
        if not form_doc:
            raise FormNotFoundError(form_id)
        return self._doc_to_form(form_doc)

    async def create_form(self, name: str, schema: Schema) -> Form:
        validate_schema_internals(schema)
        initial_version = FormVersion(
            version_id=1,
            schema=schema,
            created_at=datetime.utcnow(),
            changelog=[{"type": "init", "message": "Initial form creation"}]
        )
        
        form_doc = {
            "name": name,
            "versions": [initial_version.model_dump()],
            "current_version": 1
        }
        
        res = await self.forms.insert_one(form_doc)
        form_doc["_id"] = res.inserted_id
        return self._doc_to_form(form_doc)

    async def update_form(self, form_id: str, schema: Schema) -> Form:
        form = await self.get_form(form_id)
        validate_schema_internals(schema)
        
        old_schema = form.versions[-1].schema
        changelog = generate_changelog(old_schema, schema)
        
        new_version_id = form.current_version + 1
        new_version = FormVersion(
            version_id=new_version_id,
            schema=schema,
            created_at=datetime.utcnow(),
            changelog=changelog
        )
        
        form.versions.append(new_version)
        form.current_version = new_version_id
        
        await self.forms.update_one(
            {"_id": ObjectId(form.id)}, 
            {"$set": {
                "versions": [v.model_dump() for v in form.versions],
                "current_version": form.current_version
            }}
        )
        return form

    def validate_submission(self, submission_data: Dict[str, Any], form: Form, version_id: Optional[int] = None) -> Dict[str, Any]:
        target_version = version_id or form.current_version
        version = next((v for v in form.versions if v.version_id == target_version), None)
        if not version:
            raise SchemaValidationError(f"Target schema version '{target_version}' does not exist on this form.")
            
        schema = version.schema
        errors = {}
        computed_values = {}
        
        def check_condition(cond: Condition):
            val = submission_data.get(cond.field)
            if cond.operator == "equals": return val == cond.value
            elif cond.operator == "not_equals": return val != cond.value
            elif cond.operator == "greater_than": return val is not None and val > cond.value
            elif cond.operator == "less_than": return val is not None and val < cond.value
            return False

        for f in schema.fields:
            if f.visible_if and not check_condition(f.visible_if):
                continue
                
            if f.type == FieldType.COMPUTED:
                try:
                    computed_values[f.name] = evaluate_expression(f.expression, dict(submission_data))
                except Exception as e:
                    errors[f.name] = str(e)
                continue
                
            val = submission_data.get(f.name)
            
            if f.required and (val is None or val == ""):
                errors[f.name] = f"Field '{f.name}' ({f.label}) is required but missing."
                continue
                
            if val is not None:
                if f.type in (FieldType.TEXT, FieldType.EMAIL):
                    if not isinstance(val, str):
                        errors[f.name] = f"Field '{f.name}' must be formatted as a string."
                    else:
                        if f.min_length and len(val) < f.min_length: 
                            errors[f.name] = f"The value for '{f.name}' must be at least {f.min_length} characters long."
                        if f.max_length and len(val) > f.max_length: 
                            errors[f.name] = f"The value for '{f.name}' cannot exceed {f.max_length} characters."
                        if f.type == FieldType.EMAIL and "@" not in val: 
                            errors[f.name] = f"The value for '{f.name}' must be a valid email format containing '@'."
                        
                elif f.type == FieldType.NUMBER:
                    if not isinstance(val, (int, float)):
                        errors[f.name] = f"Field '{f.name}' must be formatted as a number."
                    else:
                        if f.min_value is not None and val < f.min_value: 
                            errors[f.name] = f"The minimum allowed value for '{f.name}' is {f.min_value}."
                        if f.max_value is not None and val > f.max_value: 
                            errors[f.name] = f"The maximum allowed value for '{f.name}' is {f.max_value}."
                        
                elif f.type == FieldType.DROPDOWN:
                    if f.options and val not in f.options: 
                        errors[f.name] = f"The selected value for '{f.name}' must be one of the following exact options: {f.options}."
                        
                elif f.type == FieldType.CHECKBOX:
                    if not isinstance(val, bool): 
                        errors[f.name] = f"Field '{f.name}' must be a true/false boolean."
                        
                elif f.type == FieldType.TABLE:
                    if not isinstance(val, list): 
                        errors[f.name] = f"Field '{f.name}' must be structured as a data array (list)."

        if errors:
            raise SubmissionValidationError(errors=errors, version_used=target_version)

        return {
            "valid": True,
            "computed": computed_values,
            "version_used": target_version
        }

    async def submit(self, form_id: str, sub_data: SubmissionData) -> Submission:
        form = await self.get_form(form_id)
        validation_res = self.validate_submission(sub_data.data, form, sub_data.version_id)
            
        final_data = dict(sub_data.data)
        final_data.update(validation_res["computed"])
        
        submission_doc = {
            "form_id": form.id,
            "version_id": validation_res["version_used"],
            "data": final_data,
            "submitted_at": datetime.utcnow()
        }
        res = await self.submissions.insert_one(submission_doc)
        submission_doc["_id"] = res.inserted_id
        
        submission_doc["id"] = str(submission_doc.pop("_id"))
        return Submission(**submission_doc)

    async def all_submissions(self, form_id: str) -> List[Dict[str, Any]]:
        form = await self.get_form(form_id)
        latest_schema = form.versions[-1].schema
        
        cursor = self.submissions.find({"form_id": form_id})
        submissions = await cursor.to_list(length=1000)
        
        normalized_output = []
        for sub in submissions:
            norm_data = {}
            for f in latest_schema.fields:
                if f.type == FieldType.COMPUTED:
                    norm_data[f.name] = sub["data"].get(f.name) 
                    if norm_data[f.name] is None:
                        try:
                            norm_data[f.name] = evaluate_expression(f.expression, sub["data"])
                        except:
                            pass
                else:
                    norm_data[f.name] = sub["data"].get(f.name)
                    
            normalized_output.append({
                "id": str(sub["_id"]),
                "version_submitted_against": sub["version_id"],
                "submitted_at": sub["submitted_at"],
                "normalized_data": norm_data,
                "raw_data": sub["data"]
            })
            
        return normalized_output
