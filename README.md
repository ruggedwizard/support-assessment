# Advanced Form Engine

A sophisticated API built with **FastAPI** and **MongoDB** designed to manage dynamic forms, evaluate schema-based constraints, store versioned history, evaluate computed fields dynamically, and persist validated form submissions.

## Core Features
1. **Version Control**: Every schema update creates an immutable `FormVersion` in MongoDB and a tracked internal changelog of added/modified/removed fields.
2. **Schema Logic**: Fields support mathematical evaluation logic alongside conditional visibility (e.g. `show if X > 10`).
3. **Data Normalization**: Retrieving stored legacy submissions maps ancient layouts cleanly to your latest `current_version` schema dynamically in memory.
4. **Structured Error Handling**: Invalid submissions return fully detailed JSON nodes isolating precisely which inputs failed conditions, logic, or types (with `422 Unprocessable Entity`).

---

## Installation & Execution

### 1. Requirements
Ensure **Python 3.8+** is installed, alongside a running instance of **MongoDB**.
Check the .env.sample for the MONGO_URI.
It defaults to `mongodb://localhost:27017` on startup but can be overwritten using the `MONGO_URI` environment variable.

### 2. Install Dependencies
```bash
# Set up a virtual env and install
python -m venv venv
venv\Scripts\activate   # Windows (I use windows )
# source venv/bin/activate # Mac/Linux

pip install -r requirements.txt
```

### 3. Start the Server
```bash
uvicorn main:app --reload
```
The Interactive Swagger API documentation can be explored by visiting `http://localhost:8000/docs`.

---

## API Endpoints & cURL Examples

### 1. Create a Form (`POST /forms`)
This generates a new `Form` schema internally. This example introduces conditional logic (`visible_if`), multiple types, and a mathematical expression.
```bash
curl -X POST "http://localhost:8000/forms" -H "Content-Type: application/json" -d '{
  "name": "Employee Survey",
  "schema_def": {
    "fields": [
      {
        "name": "department",
        "label": "Working Department",
        "type": "dropdown",
        "required": true,
        "options": ["Engineering", "HR", "Sales"]
      },
      {
        "name": "developer_years",
        "label": "Years as a Developer",
        "type": "number",
        "required": false,
        "min_value": 0,
        "visible_if": {
          "field": "department",
          "operator": "equals",
          "value": "Engineering"
        }
      },
      {
        "name": "base_salary",
        "label": "Base Salary",
        "type": "number",
        "required": true,
        "min_value": 30000
      },
      {
        "name": "bonus_calc",
        "label": "Computed Bonus",
        "type": "computed",
        "expression": "base_salary * 0.15"
      }
    ]
  }
}'
```
*(Save the returned `id` string for the subsequent examples! We will refer to it as `FORM_ID`)*

### 2. Submit Data (`POST /forms/{form_id}/submit`)
Submit valid data mimicking an "Engineering" department payload. The engine will transparently calculate the `bonus_calc` mathematical logic against `base_salary` on the backend and persist it alongside natively!
```bash
curl -X POST "http://localhost:8000/forms/FORM_ID/submit" -H "Content-Type: application/json" -d '{
  "data": {
    "department": "Engineering",
    "developer_years": 5,
    "base_salary": 100000
  }
}'
```

### 3. Handle Validation Failures (`POST /forms/{form_id}/submit`)
Let\'s try an incorrect submission missing required fields and inserting an incorrect type logic format.
```bash
curl -X POST "http://localhost:8000/forms/FORM_ID/submit" -H "Content-Type: application/json" -d '{
  "data": {
    "department": "IT_Support",
    "base_salary": 20000 
  }
}'
```
**Response (422 Error):**
```json
{
  "error": "Submission Validation Error",
  "message": "Submission data did not pass schema validation.",
  "schema_version_used": 1,
  "field_errors": {
    "department": "The selected value for 'department' must be one of the following exact options: ['Engineering', 'HR', 'Sales'].",
    "base_salary": "The minimum allowed value for 'base_salary' is 30000.0."
  }
}
```

### 4. Dry-Run Check a Payload (`POST /forms/{form_id}/validate`)
If you want to live-check validation states on the frontend without saving the payload to MongoDB, you can use the validate pathway.
```bash
curl -X POST "http://localhost:8000/forms/FORM_ID/validate" -H "Content-Type: application/json" -d '{
  "data": {
    "department": "Sales",
    "base_salary": 50000
  }
}'
```
This safely evaluates any conditions, ignores the `developer_years` field natively (because condition `department == Engineering` fails), resolves the computed fields, and yields a safe true/false `"valid"` dictionary payload.

### 5. Update the Form Schema (`PUT /forms/{form_id}`)
Modify your form structure. For example, removing `developer_years` and adding a new `email` text field.
```bash
curl -X PUT "http://localhost:8000/forms/FORM_ID" -H "Content-Type: application/json" -d '{
  "fields": [
    {
      "name": "department",
      "label": "Working Department",
      "type": "dropdown",
      "required": true,
      "options": ["Engineering", "HR", "Sales"]
    },
    {
      "name": "contact_email",
      "label": "Corporate Email",
      "type": "email",
      "required": true
    },
    {
      "name": "base_salary",
      "label": "Base Salary",
      "type": "number",
      "required": true,
      "min_value": 30000
    },
    {
      "name": "bonus_calc",
      "label": "Computed Bonus",
      "type": "computed",
      "expression": "base_salary * 0.15"
    }
  ]
}'
```
This will instantly create `version 2` of the Form inside MongoDB and inject an immutable diff-based changelog describing precisely what shifted under the hood.

### 6. Get All Form Submissions (`GET /forms/{form_id}/submissions`)
Retrieves the unified history of every single submission mapping legacy inputs cleanly mapped to the newly defined `version 2` schema layout seamlessly!
```bash
curl -X GET "http://localhost:8000/forms/FORM_ID/submissions"
```
