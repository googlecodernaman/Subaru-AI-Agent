"""
Schema Validation Utilities

Provides JSON schema validation for LLM outputs and API requests.
"""

import json
import os
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from pathlib import Path

# Try to import jsonschema, fallback to basic validation if not available
try:
    import jsonschema
    from jsonschema import Draft7Validator, ValidationError
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False


@dataclass
class ValidationResult:
    """Result of schema validation"""
    is_valid: bool
    errors: List[str]
    warnings: List[str]
    fixed_data: Optional[Dict[str, Any]] = None  # Auto-corrected data if possible


class SchemaValidator:
    """
    Validate data against JSON schemas with auto-correction capabilities.
    """
    
    # Schema cache
    _schemas: Dict[str, Dict] = {}
    
    @classmethod
    def load_schema(cls, schema_name: str) -> Optional[Dict]:
        """Load a schema by name from the nlu directory"""
        if schema_name in cls._schemas:
            return cls._schemas[schema_name]
        
        # Find schema file
        base_dir = Path(__file__).parent
        schema_paths = [
            base_dir / f"{schema_name}.json",
            base_dir / "nlu" / f"{schema_name}.json",
            Path("src/nlu") / f"{schema_name}.json",
        ]
        
        for path in schema_paths:
            if path.exists():
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        schema = json.load(f)
                        cls._schemas[schema_name] = schema
                        return schema
                except Exception:
                    continue
        
        return None
    
    @classmethod
    def validate(cls, data: Dict[str, Any], schema_name: str) -> ValidationResult:
        """
        Validate data against a named schema.
        
        Args:
            data: Data to validate
            schema_name: Name of schema file (without .json extension)
        
        Returns:
            ValidationResult with is_valid, errors, and optional fixed_data
        """
        schema = cls.load_schema(schema_name)
        if not schema:
            return ValidationResult(
                is_valid=True,  # Pass if no schema found
                errors=[],
                warnings=[f"Schema '{schema_name}' not found, skipping validation"]
            )
        
        return cls.validate_against_schema(data, schema)
    
    @classmethod
    def validate_against_schema(cls, data: Dict[str, Any], schema: Dict) -> ValidationResult:
        """Validate data against a schema object"""
        if HAS_JSONSCHEMA:
            return cls._validate_with_jsonschema(data, schema)
        else:
            return cls._validate_basic(data, schema)
    
    @classmethod
    def _validate_with_jsonschema(cls, data: Dict[str, Any], schema: Dict) -> ValidationResult:
        """Validate using jsonschema library"""
        errors = []
        warnings = []
        
        try:
            validator = Draft7Validator(schema)
            validation_errors = list(validator.iter_errors(data))
            
            for error in validation_errors:
                path = "/".join(str(p) for p in error.absolute_path) or "root"
                errors.append(f"{path}: {error.message}")
            
            # Try to auto-fix common issues
            fixed_data = cls._auto_fix(data, schema, validation_errors)
            
            return ValidationResult(
                is_valid=len(errors) == 0,
                errors=errors,
                warnings=warnings,
                fixed_data=fixed_data if fixed_data != data else None
            )
            
        except Exception as e:
            return ValidationResult(
                is_valid=False,
                errors=[f"Validation error: {str(e)}"],
                warnings=[]
            )
    
    @classmethod
    def _validate_basic(cls, data: Dict[str, Any], schema: Dict) -> ValidationResult:
        """Basic validation without jsonschema library"""
        errors = []
        warnings = []
        
        # Check required fields
        required = schema.get("required", [])
        for field in required:
            if field not in data:
                errors.append(f"Missing required field: {field}")
        
        # Check property types
        properties = schema.get("properties", {})
        for field, field_schema in properties.items():
            if field in data:
                value = data[field]
                expected_type = field_schema.get("type")
                
                if expected_type and not cls._check_type(value, expected_type):
                    errors.append(f"Field '{field}' has wrong type: expected {expected_type}")
                
                # Check enum values
                if "enum" in field_schema and value not in field_schema["enum"]:
                    errors.append(f"Field '{field}' has invalid value: {value}")
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings
        )
    
    @staticmethod
    def _check_type(value: Any, expected_type: Any) -> bool:
        """Check if value matches expected JSON schema type"""
        type_map = {
            "string": str,
            "number": (int, float),
            "integer": int,
            "boolean": bool,
            "array": list,
            "object": dict,
            "null": type(None)
        }
        
        if isinstance(expected_type, list):
            # Union type (e.g., ["string", "null"])
            return any(SchemaValidator._check_type(value, t) for t in expected_type)
        
        expected_python_type = type_map.get(expected_type)
        if expected_python_type:
            return isinstance(value, expected_python_type)
        
        return True  # Unknown type, pass validation
    
    @classmethod
    def _auto_fix(cls, data: Dict[str, Any], schema: Dict, errors: List) -> Dict[str, Any]:
        """Try to auto-fix common validation errors"""
        fixed = data.copy()
        
        properties = schema.get("properties", {})
        
        for field, field_schema in properties.items():
            if field not in fixed:
                # Add default values for missing fields
                if "default" in field_schema:
                    fixed[field] = field_schema["default"]
                elif field_schema.get("type") == "array":
                    fixed[field] = []
                elif field_schema.get("type") == "object":
                    fixed[field] = {}
            else:
                # Fix type mismatches
                value = fixed[field]
                expected_type = field_schema.get("type")
                
                if expected_type == "array" and isinstance(value, str):
                    # Convert comma-separated string to array
                    fixed[field] = [v.strip() for v in value.split(",")]
                elif expected_type == "string" and isinstance(value, (int, float)):
                    fixed[field] = str(value)
                elif expected_type == "number" and isinstance(value, str):
                    try:
                        fixed[field] = float(value.replace(",", ""))
                    except ValueError:
                        pass
        
        return fixed


def validate_user_intent(intent: Dict[str, Any]) -> ValidationResult:
    """
    Validate a parsed user intent against the schema.
    
    Args:
        intent: Parsed intent dictionary from LLM
    
    Returns:
        ValidationResult
    """
    return SchemaValidator.validate(intent, "user_intent_schema")


def validate_action_plan(plan: List[Dict[str, Any]]) -> ValidationResult:
    """
    Validate an action plan against the schema.
    
    Args:
        plan: List of action steps
    
    Returns:
        ValidationResult
    """
    return SchemaValidator.validate(plan, "intent_schema")


def ensure_valid_intent(intent: Dict[str, Any]) -> Tuple[Dict[str, Any], List[str]]:
    """
    Ensure intent is valid, applying fixes if needed.
    
    Args:
        intent: Raw intent dictionary
    
    Returns:
        Tuple of (validated/fixed intent, list of warnings)
    """
    result = validate_user_intent(intent)
    
    if result.is_valid:
        return intent, []
    
    if result.fixed_data:
        # Re-validate fixed data
        revalidation = validate_user_intent(result.fixed_data)
        if revalidation.is_valid:
            return result.fixed_data, [f"Auto-fixed: {e}" for e in result.errors]
    
    # Apply manual fixes for common issues
    fixed = intent.copy()
    warnings = []
    
    # Ensure required structure
    if "product" not in fixed:
        fixed["product"] = {"type": "product", "category": "general"}
        warnings.append("Added default product structure")
    
    if "action_intent" not in fixed:
        fixed["action_intent"] = {"primary_action": "search", "add_to_cart": False, "add_to_wishlist": False}
        warnings.append("Added default action intent")
    
    if "best_sites" not in fixed or not fixed["best_sites"]:
        fixed["best_sites"] = ["amazon.in", "flipkart.com"]
        warnings.append("Added default sites")
    
    if "requirements" not in fixed:
        fixed["requirements"] = {
            "must_have": [],
            "must_have_keywords": [],
            "nice_to_have": [],
            "avoid": [],
            "reject_if_missing": []
        }
    
    if "budget" not in fixed:
        fixed["budget"] = {
            "max": None,
            "min": None,
            "optimal_range": None,
            "strategy": "flexible"
        }
    
    if "priorities" not in fixed:
        fixed["priorities"] = {
            "ranking": ["features", "quality", "price", "reviews"],
            "weights": {"features": 0.4, "quality": 0.3, "price": 0.2, "reviews": 0.1}
        }
    
    return fixed, warnings + result.errors
