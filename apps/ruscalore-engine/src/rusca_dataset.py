# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nunzio Curcuruto
"""Explicitly reviewed chat examples; no training or automatic acquisition."""
import json
import os
import tempfile
from pathlib import Path


def export_example(folder, split, question, answer, *, approved=False):
    if approved is not True:
        raise ValueError('Conferma esplicita necessaria.')
    if split not in ('train', 'validation', 'test'):
        raise ValueError('Partizione non valida.')
    if not all(isinstance(s, str) and s.strip() for s in (question, answer)):
        raise ValueError('Domanda e risposta obbligatorie.')
    folder = Path(folder)
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError('Cartella dataset non valida.')
    from uuid import uuid4
    target = folder / f'{split}-{uuid4().hex}.jsonl'
    record = {'messages': [{'role': 'user', 'content': question.strip()},
                           {'role': 'assistant', 'content': answer.strip()}]}
    fd, temporary = tempfile.mkstemp(prefix='.dataset-', dir=folder)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(json.dumps(record, ensure_ascii=False) + '\n')
        os.link(temporary, target)
    finally:
        os.unlink(temporary)
    return target
