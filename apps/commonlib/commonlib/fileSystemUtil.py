from pathlib import Path
from os.path import isfile, join
import os

REPO_ROOT = Path(__file__).resolve().parents[3]

def resolveRepoPath(path: str) -> Path:
    """Anchor a relative path at the repo root so every process resolves it to the same file."""
    p = Path(path)
    return p if p.is_absolute() else REPO_ROOT / p

def createFolder(filename: str) -> Path:
    path = Path(filename)
    path.parent.mkdir(exist_ok=True, parents=True)
    return path

def listFiles(folder: Path) -> list[str]:
    return [f for f in os.listdir(folder.absolute()) if isfile(join(folder, f))]

def getSrcPath() -> str:
    return str(Path(os.getcwd()))
