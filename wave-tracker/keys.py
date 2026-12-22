"""Read keys.env. A '#' starts a comment only at the beginning of a line, never inside a value."""
from pathlib import Path


def load(path=Path(__file__).parent / "keys.env"):
    keys = {}
    for line in Path(path).read_text(encoding="utf-8-sig").splitlines():
        if line.lstrip().startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)  # first '=' only, so passwords may contain '='
        keys[name.strip()] = value.strip()
    return keys
