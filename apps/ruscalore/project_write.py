# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit local project creation and non-overwriting document import."""
import shutil
import tempfile
import os
from pathlib import Path
import project_library as library

FORMATS = {'.md', '.markdown', '.txt', '.epub'}


def create_project(name):
    name = name.strip()
    if not name or name.startswith('.') or '/' in name or '\\' in name or any(ord(c) < 32 for c in name) or len(name.encode()) > 180:
        raise ValueError('Nome del progetto non valido.')
    library.PROJECTS.mkdir(parents=True, exist_ok=True, mode=0o700)
    project = library.PROJECTS / name
    project.mkdir(mode=0o700)
    try:
        for folder in ('documents', 'prepared', 'knowledge', 'evaluations', 'datasets', 'adapters'):
            (project / folder).mkdir(mode=0o700)
    except Exception:
        shutil.rmtree(project)
        raise
    return project


def import_document(project, source):
    project, source = Path(project), Path(source)
    if project not in library.list_projects():
        raise ValueError('Progetto non valido.')
    if not source.is_file() or source.suffix.lower() not in FORMATS:
        raise ValueError('Formato non supportato: MD, TXT, EPUB.')
    folder = project / 'documents'
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('Cartella documenti non valida.')
    target = folder / source.name
    fd, temporary = tempfile.mkstemp(prefix='.import-', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as out, source.open('rb') as inp:
            shutil.copyfileobj(inp, out)
        os.link(temporary, target)  # atomic publication; never overwrite
    finally:
        os.unlink(temporary)
    return target
