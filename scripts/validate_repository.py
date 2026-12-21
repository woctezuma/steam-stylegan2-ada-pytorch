import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRACE_REF = re.compile(r"(?<!\{)\{([A-Za-z_]\w*)\}(?!\})")
ASSIGNMENT = re.compile(r"^\s*([A-Za-z_]\w*)\s*=(?!=)")
IMPORT = re.compile(r"^\s*import\s+([A-Za-z_]\w*)")
FROM_IMPORT = re.compile(r"^\s*from\s+\S+\s+import\s+(.+)$")
FUNCTION = re.compile(r"^\s*def\s+([A-Za-z_]\w*)")
FOR_LOOP = re.compile(r"^\s*for\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)\s+in\b")
AS_NAME = re.compile(r"\bas\s+([A-Za-z_]\w*)")
OUTDIR = re.compile(r"--outdir=([^\s\\]+)")


def assigned_names(line):
    names = []
    match = ASSIGNMENT.match(line)
    if match:
        names.append(match.group(1))
    match = IMPORT.match(line)
    if match:
        names.append(match.group(1))
    match = FROM_IMPORT.match(line)
    if match:
        for item in match.group(1).split(","):
            name = item.strip().split()[-1]
            if re.fullmatch(r"[A-Za-z_]\w*", name):
                names.append(name)
    match = FUNCTION.match(line)
    if match:
        names.append(match.group(1))
    match = FOR_LOOP.match(line)
    if match:
        names.extend(name.strip() for name in match.group(1).split(","))
    match = AS_NAME.search(line)
    if match:
        names.append(match.group(1))
    return names


def validate_notebook(path):
    errors = []
    defined = set()
    reported = set()
    output_dirs = {}
    notebook = json.loads(path.read_text(encoding="utf-8"))
    for cell_index, cell in enumerate(notebook.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        source = "".join(cell.get("source", []))
        for line in source.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            for name in BRACE_REF.findall(line):
                key = (cell_index, name)
                if name not in defined and key not in reported:
                    errors.append(f"{path.name} cell {cell_index}: '{name}' is referenced before assignment")
                    reported.add(key)
            defined.update(assigned_names(line))
        for outdir in OUTDIR.findall(source):
            if "{" in outdir:
                continue
            if outdir in output_dirs:
                errors.append(
                    f"{path.name} cells {output_dirs[outdir]} and {cell_index} share output directory '{outdir}'"
                )
            else:
                output_dirs[outdir] = cell_index
    return errors


def validate_requirements(path):
    required = {"imageio", "imageio-ffmpeg", "psutil"}
    packages = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name = re.split(r"[<>=!~\[]", stripped, maxsplit=1)[0].strip().lower().replace("_", "-")
        packages.add(name)
    return [f"{path.name}: missing required dependency '{name}'" for name in sorted(required - packages)]


def main():
    errors = []
    for path in sorted(ROOT.glob("*.ipynb")):
        errors.extend(validate_notebook(path))
    errors.extend(validate_requirements(ROOT / "requirements.txt"))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("Repository validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
