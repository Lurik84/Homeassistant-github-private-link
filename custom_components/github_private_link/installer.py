"""Install one integration from a GitHub source archive."""
import json
import re
import shutil
import tempfile
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

LIMIT = 64 * 1024 * 1024


def install(config, domain, data):
    if not re.fullmatch("[a-z][a-z0-9_]*", domain) or domain in ("hacs", "github_private_link"):
        raise ValueError
    base = Path(config) / "custom_components"
    target = base / domain
    backup = Path(config) / ".github_private_link" / domain
    if target.is_symlink() or backup.parent.is_symlink():
        raise ValueError
    with ZipFile(BytesIO(data)) as archive, tempfile.TemporaryDirectory(dir=base) as tmp:
        stage = Path(tmp) / domain
        total = 0
        roots = set()
        for item in archive.infolist():
            parts = item.filename.split("/")
            if parts[1:3] != ["custom_components", domain] or item.is_dir():
                continue
            roots.add(parts[0])
            total += item.file_size
            if (total > LIMIT or len(roots) != 1 or "\\" in item.filename
                    or any(p in ("", ".", "..") for p in parts)
                    or (item.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError
            path = stage.joinpath(*parts[3:])
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(item) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst)
        manifest = json.loads((stage / "manifest.json").read_text())
        if manifest.get("domain") != domain or not (stage / "__init__.py").is_file():
            raise ValueError
        if target.exists():
            if json.loads((target / "manifest.json").read_text()).get("domain") != domain:
                raise ValueError
            backup.parent.mkdir(exist_ok=True)
            if backup.exists():
                shutil.rmtree(backup)
            target.rename(backup)
        try:
            stage.rename(target)
        except OSError:
            if not target.exists() and backup.exists():
                backup.rename(target)
            raise
