from typing import Dict

class FormNotFoundError(Exception):
    def __init__(self, form_id: str):
        self.message = f"Form with ID '{form_id}' could not be found."
        super().__init__(self.message)

class SchemaValidationError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(self.message)

class SubmissionValidationError(Exception):
    def __init__(self, errors: Dict[str, str], version_used: int):
        self.errors = errors
        self.version_used = version_used
        self.message = "Submission data did not pass schema validation."
        super().__init__(self.message)
