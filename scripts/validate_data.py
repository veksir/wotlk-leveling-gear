"""Valida los artefactos JSON del pipeline contra los esquemas de `schemas/`.

Los generadores llaman a `validate_document()` antes de escribir; la CLI sirve para
CI y para comprobar los artefactos ya generados.

Uso:
    python scripts/validate_data.py
    python scripts/validate_data.py --require-all
    python scripts/validate_data.py data/gear_data.json
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = ROOT / "schemas"
SCHEMA_FILES = {
    "gear_data": "gear_data.schema.json",
    "items": "items.schema.json",
    "loot": "loot.schema.json",
    "loot_wrath": "loot_wrath.schema.json",
}
DEFAULT_FILES = {
    "gear_data": ROOT / "data" / "gear_data.json",
    "items": ROOT / "data" / "items.json",
    "loot": ROOT / "data" / "loot.json",
    "loot_wrath": ROOT / "data" / "loot_wrath.json",
}
_CHECKERS = {}


class ValidationError:
    __slots__ = ("path", "message")

    def __init__(self, path, message):
        self.path = tuple(path)
        self.message = message


class SchemaValidationError(ValueError):
    def __init__(self, artifact, errors):
        self.artifact = artifact
        self.errors = list(errors)
        first = format_error(self.errors[0]) if self.errors else "sin detalles"
        suffix = f" (+{len(self.errors) - 1} errores más)" if len(self.errors) > 1 else ""
        super().__init__(f"{artifact}: {first}{suffix}")


def load_schema(artifact):
    if artifact not in SCHEMA_FILES:
        raise KeyError(f"Esquema desconocido: {artifact!r}")
    return json.loads((SCHEMAS_DIR / SCHEMA_FILES[artifact]).read_text(encoding="utf-8"))


def format_path(path):
    out = "$"
    for part in path:
        if isinstance(part, int):
            out += f"[{part}]"
        else:
            out += f"[{part!r}]"
    return out


def format_error(error):
    return f"{format_path(error.path)}: {error.message}"


def json_equal(left, right):
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(json_equal(a, b) for a, b in zip(left, right))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(json_equal(left[k], right[k]) for k in left)
    return left == right


def matches_type(value, expected):
    if expected == "null":
        return value is None
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "string":
        return isinstance(value, str)
    if expected == "array":
        return isinstance(value, list)
    if expected == "object":
        return isinstance(value, dict)
    raise ValueError(f"Tipo JSON Schema no soportado: {expected!r}")


class SchemaChecker:
    def __init__(self, schema):
        self.root = schema
        self.refs = {}

    def resolve(self, ref):
        if ref not in self.refs:
            if not ref.startswith("#/"):
                raise ValueError(f"$ref no local no soportado: {ref!r}")
            node = self.root
            for part in ref[2:].split("/"):
                node = node[part.replace("~1", "/").replace("~0", "~")]
            self.refs[ref] = node
        return self.refs[ref]

    def check(self, schema, value, path=()):
        if "$ref" in schema:
            yield from self.check(self.resolve(schema["$ref"]), value, path)

        expected = schema.get("type")
        if expected is not None:
            types = [expected] if isinstance(expected, str) else expected
            if not any(matches_type(value, item) for item in types):
                shown = json.dumps(expected, ensure_ascii=False)
                yield ValidationError(path, f"{value!r} is not of type {shown}")
                return

        if "enum" in schema and not any(json_equal(value, item) for item in schema["enum"]):
            yield ValidationError(path, f"{value!r} is not one of {schema['enum']!r}")
        if "const" in schema and not json_equal(value, schema["const"]):
            yield ValidationError(path, f"{value!r} is not equal to {schema['const']!r}")

        if isinstance(value, str):
            if "minLength" in schema and len(value) < schema["minLength"]:
                yield ValidationError(path, f"{value!r} es más corto que {schema['minLength']} caracteres")
            if "pattern" in schema and not re.search(schema["pattern"], value):
                yield ValidationError(path, f"{value!r} no cumple el patrón {schema['pattern']!r}")

        if isinstance(value, (int, float)) and not isinstance(value, bool):
            if "minimum" in schema and value < schema["minimum"]:
                yield ValidationError(path, f"{value!r} es menor que el mínimo {schema['minimum']!r}")
            if "maximum" in schema and value > schema["maximum"]:
                yield ValidationError(path, f"{value!r} es mayor que el máximo {schema['maximum']!r}")

        if isinstance(value, list):
            yield from self.check_array(schema, value, path)
        if isinstance(value, dict):
            yield from self.check_object(schema, value, path)

    def check_array(self, schema, value, path):
        if "minItems" in schema and len(value) < schema["minItems"]:
            yield ValidationError(path, f"el array tiene menos de {schema['minItems']} elementos")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            yield ValidationError(path, f"el array tiene más de {schema['maxItems']} elementos")
        if schema.get("uniqueItems"):
            for i, item in enumerate(value):
                if any(json_equal(item, other) for other in value[:i]):
                    yield ValidationError(path + (i,), "elemento duplicado")
                    break
        prefix = schema.get("prefixItems") or []
        for index, subschema in enumerate(prefix):
            if index < len(value):
                yield from self.check(subschema, value[index], path + (index,))
        items = schema.get("items")
        if isinstance(items, dict):
            for index in range(len(prefix), len(value)):
                yield from self.check(items, value[index], path + (index,))

    def check_object(self, schema, value, path):
        if "minProperties" in schema and len(value) < schema["minProperties"]:
            yield ValidationError(path, f"el objeto tiene menos de {schema['minProperties']} propiedades")
        for key in schema.get("required", ()):
            if key not in value:
                yield ValidationError(path, f"falta el campo requerido {key!r}")
        properties = schema.get("properties", {})
        for key, subschema in properties.items():
            if key in value:
                yield from self.check(subschema, value[key], path + (key,))
        names = schema.get("propertyNames")
        if isinstance(names, dict):
            for key in value:
                yield from self.check(names, key, path + (key,))
        extra = [key for key in value if key not in properties]
        additional = schema.get("additionalProperties", True)
        if additional is False:
            for key in extra:
                yield ValidationError(path + (key,), "propiedad adicional no permitida")
        elif isinstance(additional, dict):
            for key in extra:
                yield from self.check(additional, value[key], path + (key,))


def get_checker(artifact):
    if artifact not in _CHECKERS:
        _CHECKERS[artifact] = SchemaChecker(load_schema(artifact))
    return _CHECKERS[artifact]


TOKEN_CURS = {"t7-token", "t8-token", "t9-token", "t10-token"}


def gear_vendor_errors(data):
    items = data.get("items") if isinstance(data, dict) else None
    if not isinstance(items, dict):
        return []
    errors = []
    for iid, item in items.items():
        if not isinstance(item, dict):
            continue
        src = item.get("src")
        if not isinstance(src, dict) or src.get("t") != "Vendor" or int(item.get("ilvl") or 0) < 200:
            continue
        if not src.get("cur") or "cost" not in src:
            errors.append(ValidationError(
                ("items", str(iid), "src"),
                f"vendedor {item.get('n', '?')} iLvl {item.get('ilvl')} sin moneda/importe; "
                "regenera con scripts/apply_vendor_costs.py desde data/vendor_costs.json",
            ))
        elif src.get("cur") in TOKEN_CURS and not src.get("tok"):
            errors.append(ValidationError(
                ("items", str(iid), "src", "tok"),
                f"la moneda {src.get('cur')} requiere las fichas concretas en tok (data/vendor_costs.json)",
            ))
    return errors


def validate_document(artifact, data):
    try:
        errors = list(get_checker(artifact).check(get_checker(artifact).root, data))
    except KeyError:
        raise
    if errors:
        raise SchemaValidationError(artifact, errors)
    return True


def validate_vendor_costs(data):
    errors = gear_vendor_errors(data)
    if errors:
        raise SchemaValidationError("gear_data", errors)
    return True


def validate_file(path, artifact=None):
    path = Path(path)
    artifact = artifact or path.stem
    data = json.loads(path.read_text(encoding="utf-8"))
    validate_document(artifact, data)
    if artifact == "gear_data":
        validate_vendor_costs(data)
    return True


def default_paths(require_all):
    paths = [DEFAULT_FILES["gear_data"]]
    for name in ("items", "loot", "loot_wrath"):
        path = DEFAULT_FILES[name]
        if require_all or path.exists():
            paths.append(path)
    return paths


def main(argv=None):
    parser = argparse.ArgumentParser(description="Valida los artefactos JSON contra su esquema.")
    parser.add_argument("files", nargs="*", help="archivos a validar (por defecto: gear_data y los intermedios existentes)")
    parser.add_argument("--require-all", action="store_true", help="exige también items.json, loot.json y loot_wrath.json")
    args = parser.parse_args(argv)

    if args.files:
        paths = [Path(name) for name in args.files]
    else:
        paths = default_paths(args.require_all)

    ok = True
    for path in paths:
        artifact = path.stem
        if artifact not in SCHEMA_FILES:
            print(f"ERROR {path}: no hay esquema para {artifact!r}", file=sys.stderr)
            ok = False
            continue
        if not path.exists():
            print(f"ERROR {path}: archivo inexistente", file=sys.stderr)
            ok = False
            continue
        try:
            validate_file(path, artifact)
        except json.JSONDecodeError as exc:
            print(f"ERROR {path}: JSON inválido en línea {exc.lineno}, columna {exc.colno}: {exc.msg}", file=sys.stderr)
            ok = False
        except SchemaValidationError as exc:
            for error in exc.errors[:20]:
                print(f"ERROR {path}: {format_error(error)}", file=sys.stderr)
            if len(exc.errors) > 20:
                print(f"ERROR {path}: ... y {len(exc.errors) - 20} errores más", file=sys.stderr)
            ok = False
        else:
            print(f"OK   {path}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
