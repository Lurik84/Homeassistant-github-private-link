from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from custom_components.github_private_link.installer import install


def archive(version, extra=None):
    buf = BytesIO()
    prefix = "repo-sha/custom_components/demo/"
    with ZipFile(buf, "w") as z:
        z.writestr(prefix + "manifest.json", '{"domain":"demo"}')
        z.writestr(prefix + "__init__.py", version)
        if extra:
            z.writestr(prefix + extra, "bad")
    return buf.getvalue()


with TemporaryDirectory() as root:
    base = Path(root) / "custom_components"
    base.mkdir()
    install(root, "demo", archive("one"))
    install(root, "demo", archive("two"))
    for extra in ("../escape", "/absolute", "sub/../../escape"):
        try:
            install(root, "demo", archive("bad", extra))
        except ValueError:
            continue
        raise AssertionError(extra)
    assert (base / "demo/__init__.py").read_text() == "two"
    assert (Path(root) / ".github_private_link/demo/__init__.py").read_text() == "one"
