# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nunzio Curcuruto
from pathlib import Path
import os
import rusca_models


def model_paths(kind):
    found = {}
    for folder in (*rusca_models.dirs(kind), *rusca_models.linked(kind)):
        for root, dirs, files in os.walk(folder, followlinks=False):
            dirs[:] = sorted(d for d in dirs if not d.startswith('.'))
            for name in sorted(files):
                if name.startswith('.') or not name.lower().endswith('.gguf') or 'mmproj' in name.lower():
                    continue
                path = Path(root) / name
                try:
                    if path.is_file():
                        found.setdefault(path.resolve(strict=True), str(path))
                except OSError:
                    continue
    return list(found.values())
