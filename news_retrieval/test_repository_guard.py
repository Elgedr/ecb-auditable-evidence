"""Guard for D13: no licensed file in the repository folder.

Licensed Reuters material lives in the data folder, outside the repository.
.gitignore keeps such files out of commits but hides them from git status,
so this test looks at the folder itself, ignored files included.
Run: pytest -q
"""

from pathlib import Path

import fetch_ecb_news as fen

REPO = Path(__file__).resolve().parent.parent

# Tool folders, not ours: never searched.
SKIP = {".git", ".venv", "venv", ".idea", "__pycache__", ".pytest_cache", "node_modules"}

# Story bodies, headline files, raw responses, and the old data folder.
FILE_PATTERNS = ("*.html", "*.parquet")
FOLDER_NAMES = {"headlines_raw", "data"}


def _walk(folder: Path):
    for path in folder.iterdir():
        if path.name in SKIP:
            continue
        yield path
        if path.is_dir() and not path.is_symlink():
            yield from _walk(path)


def test_no_licensed_file_in_the_repository():
    found = [p.relative_to(REPO) for p in _walk(REPO)
             if (p.is_file() and any(p.match(pat) for pat in FILE_PATTERNS))
             or (p.is_dir() and p.name in FOLDER_NAMES)]
    assert not found, (
        f"Licensed files in the repository folder: {[str(p) for p in found]}. "
        "Move them to the data folder (D13)."
    )


def test_the_data_folder_is_outside_the_repository():
    root = fen.data_root().resolve()
    assert root != REPO and REPO not in root.parents, (
        f"The data folder {root} is inside the repository (D13).")
