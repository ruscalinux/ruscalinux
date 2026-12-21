# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nunzio Curcuruto
"""Build a single project corpus without replacing existing knowledge."""
import os
import tempfile
from pathlib import Path
from hashlib import file_digest
from rusca_knowledge import KnowledgeStore


def build_index(project, client, identity, dimensions, progress=lambda n,t: None):
    from rusca_reader import read_document, reading_units
    project = Path(project)
    folder = project / 'knowledge'
    documents = project / 'documents'
    if any(p.is_symlink() or not p.is_dir() for p in (folder, documents)):
        raise ValueError('Cartelle del progetto non valide.')
    if list(folder.glob('*.sqlite')):
        raise FileExistsError('Il progetto contiene già una banca dati: ricostruzione non ancora supportata.')
    units, seen, originals = [], set(), []
    for path in sorted(documents.iterdir()):
        if path.is_symlink() or not path.is_file() or path.suffix.lower() not in {'.md','.markdown','.txt','.epub'}:
            continue
        doc = read_document(path)
        originals.append((path, doc.sha256))
        if doc.sha256 in seen:
            continue
        seen.add(doc.sha256)
        for unit in reading_units(doc, size=300, overlap=40):
            units.append(dict(unit, filename=doc.filename, work=doc.title, source_type=path.suffix.lower().lstrip('.'), generated=False))
    if not units:
        raise ValueError('Nessun documento leggibile.')
    progress(0,len(units))
    with tempfile.TemporaryDirectory(prefix='.index-', dir=folder) as temp:
        path = Path(temp)/'index.sqlite'
        with KnowledgeStore(path, identity, dimensions) as store:
            for i, unit in enumerate(units, 1):
                store.add_unit(unit, client.embed(unit['content']))
                progress(i,len(units))
            if store.count()!=len(units) or store.db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise ValueError('Verifica indice fallita.')
            if store.db.execute('SELECT COUNT(*) FROM units_fts').fetchone()[0]!=len(units):
                raise ValueError('Verifica FTS fallita.')
        for original, digest in originals:
            with original.open('rb') as stream:
                if file_digest(stream,'sha256').hexdigest()!=digest:
                    raise ValueError('Documento modificato durante la lettura.')
        target = folder/'index.sqlite'
        os.link(path,target)
    return len(units)
