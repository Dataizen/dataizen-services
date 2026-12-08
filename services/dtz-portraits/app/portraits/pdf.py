"""Export PDF par impression du HTML via Chrome headless (rendu fidèle, A4 paysage)."""
import subprocess
import tempfile
from pathlib import Path
from . import config


def html_vers_pdf(html: str, sortie: Path) -> Path:
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(html)
        tmp = Path(f.name)
    # Profil dédié et jetable : évite tout conflit de verrou avec un Chrome déjà ouvert.
    profil = Path(tempfile.mkdtemp(prefix="portraits-chrome-"))
    try:
        subprocess.run(
            [config.CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
             f"--user-data-dir={profil}", "--no-first-run", "--no-pdf-header-footer",
             "--allow-file-access-from-files",
             f"--print-to-pdf={sortie}", f"file://{tmp}"],
            check=True, capture_output=True, timeout=120,
        )
    finally:
        tmp.unlink(missing_ok=True)
        import shutil
        shutil.rmtree(profil, ignore_errors=True)
    return sortie
