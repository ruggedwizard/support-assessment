import re
from typing import List, Dict, Any

from models import Schema, FieldType
from exceptions import SchemaValidationError

def evaluate_expression(expr: str, data: Dict[str, Any]):
    """Safely evaluates a basic math expression using data."""
    safe_globals = {"__builtins__": {}, "abs": abs, "min": min, "max": max, "round": round}
    try:
        return eval(expr, safe_globals, data)
    except Exception as e:
        raise ValueError(f"Could not evaluate expression '{expr}' with data '{data}': {e}")

def validate_schema_internals(schema: Schema):
    """Validates schema for duplicate fields and valid expressions/conditions."""
    field_names = [f.name for f in schema.fields]
    if len(set(field_names)) != len(field_names):
        raise SchemaValidationError("The schema provided contains duplicate field names. Each field name must be unique.")

    field_set = set(field_names)
    for f in schema.fields:
        if f.visible_if and f.visible_if.field not in field_set:
            raise SchemaValidationError(f"Visibility condition for field '{f.name}' references an unknown field '{f.visible_if.field}'.")
        
        if f.type == FieldType.COMPUTED:
            if not f.expression:
                raise SchemaValidationError(f"Computed field '{f.name}' is missing a valid mathematical 'expression' attribute.")
            words = set(re.findall(r'\b[a-zA-Z_][a-zA-Z0-9_]*\b', f.expression))
            allowed = {"abs", "min", "max", "round"}
            for w in words:
                if not w.isdigit() and w not in field_set and w not in allowed:
                    raise SchemaValidationError(f"Computed field '{f.name}' references an unknown variable '{w}' in its expression. Make sure the variable exists in the schema.")

def generate_changelog(old_schema: Schema, new_schema: Schema) -> List[Dict[str, Any]]:
    """Diffs two schemas to create a changelog."""
    old_fields = {f.name: f for f in old_schema.fields}
    new_fields = {f.name: f for f in new_schema.fields}
    changes = []

    for name, f in new_fields.items():
        if name not in old_fields:
            changes.append({"type": "add", "field": name})
        elif old_fields[name].model_dump() != f.model_dump():
            changes.append({"type": "modify", "field": name})
            
    for name in old_fields:
        if name not in new_fields:
            changes.append({"type": "remove", "field": name})
            
    return changes
