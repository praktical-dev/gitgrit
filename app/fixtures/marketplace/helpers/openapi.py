# needs: common
import json
import yaml

METHODS = ("get", "put", "post", "delete", "patch", "head", "options", "trace")


def openapi_documents(project):
    """Every OpenAPI or Swagger file as [(path, parsed)]."""
    paths = find(own_files(project.list_files()), "*openapi*.y*ml", "*openapi*.json", "*swagger*.y*ml", "*swagger*.json", "*/openapi/*.y*ml", "api.y*ml", "api-spec.y*ml")
    out = []
    for path, text in read_all(project.get_file_content, paths, limit=20).items():
        try:
            doc = json.loads(text) if path.lower().endswith(".json") else yaml.load(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        except (ValueError, yaml.YAMLError):
            continue
        if isinstance(doc, dict) and (doc.get("openapi") or doc.get("swagger")):
            out.append((path, {**doc, "paths": doc.get("paths") if isinstance(doc.get("paths"), dict) else {}}))
    return out


def operations(documents):
    """[("path: GET /users", operation, document)]"""
    return [
        (f"{path}: {method.upper()} {route}", item[method], doc)
        for path, doc in documents for route, item in doc["paths"].items() if isinstance(item, dict)
        for method in METHODS if isinstance(item.get(method), dict)
    ]
