"""Validate the archived exports without loading any model or modifying inputs."""
import ast
import hashlib
import json
from pathlib import Path

def main():
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / 'source_manifest.json').read_text(encoding='utf-8'))
    errors = []
    for item in manifest['files']:
        path = (root / item['path']).resolve()
        if not path.is_relative_to(root.resolve()):
            errors.append(f"Path outside snapshot: {item['path']}")
            continue
        try:
            data = path.read_bytes()
            if hashlib.sha256(data).hexdigest() != item['export_sha256']:
                errors.append(f"SHA256 mismatch: {item['path']}")
            if path.suffix == '.json':
                json.loads(data)
            if path.suffix == '.py':
                ast.parse(data.decode('utf-8'), filename=str(path))
        except (OSError, ValueError, SyntaxError) as exc:
            errors.append(f"{item['path']}: {exc}")
    print(json.dumps({'passed': not errors, 'files_checked': len(manifest['files']),
                      'errors': errors, 'scope': 'export integrity, JSON and Python syntax only'}, indent=2))
    raise SystemExit(1 if errors else 0)

if __name__ == '__main__':
    main()
