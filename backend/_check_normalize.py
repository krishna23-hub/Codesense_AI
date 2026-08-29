from gemini_service import normalize_analysis, _extract_json

raw = """```json
{"overview": {"what_it_does": "Adds numbers", "main_concepts": ["loops"]}, "explanation": "hi", "line_by_line": [{"line": 1, "code": "x=1", "explanation": "assign"}], "errors": [], "fixed_code": "x=1", "changes": "none", "complexity": {"time": "O(1)", "space": "O(1)", "explanation": "const"}, "quality_score": 90, "improvements": {"readability": ["names"], "performance": [], "error_handling": ["try"], "structure": ["funcs"]}}
```"""
parsed = _extract_json(raw)
out = normalize_analysis(parsed)
assert out["quality_score"] == 90
assert out["errors"] == []
print("ok")
