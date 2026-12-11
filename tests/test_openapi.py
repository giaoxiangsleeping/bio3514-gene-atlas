"""Validate OpenAPI syntax and check that it covers every Flask API operation."""
import json
import re
import sys
from pathlib import Path
from openapi_spec_validator import validate_spec

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'backend'))
from app import app

spec=json.loads((root/'docs/openapi.json').read_text(encoding='utf-8'))
validate_spec(spec)
actual={(method.lower(),re.sub(r'<(?:int:)?([^>]+)>',r'{\1}',str(rule)))
        for rule in app.url_map.iter_rules() if str(rule).startswith('/api/v1/')
        for method in rule.methods-{'HEAD','OPTIONS'}}
documented={(method,path) for path,operations in spec['paths'].items() for method in operations}
assert actual==documented,(actual-documented,documented-actual)
print(f'OpenAPI validates and covers all {len(actual)} API operations.')
