# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Nunzio Curcuruto
"""Session-scoped neural servers. Call blocking operations in a worker."""
from pathlib import Path
from hashlib import sha256
from threading import RLock
from uuid import uuid4
from rusca_generation import GenerationClient
from rusca_embeddings import EmbeddingClient


class NeuralSession:
    def __init__(self, engine_factory=None):
        if engine_factory is None:
            from rusca_engine import Engine
            engine_factory = Engine
        self._factory = engine_factory
        self._lock = RLock()
        self._servers = {}

    def _start(self, kind, model, args, gpu):
        path = Path(model).resolve(strict=True)
        if not path.is_file() or path.suffix.lower() != '.gguf':
            raise ValueError('Expected a GGUF model')
        if kind in self._servers:
            raise RuntimeError('Stop the current session before changing models')
        engine = self._factory(f'ruscalore-{kind}-{uuid4().hex}')
        self._servers[kind] = engine
        try:
            engine.start(str(path), args, gpu=gpu)
            if not engine.wait_ready() or not engine.running:
                raise RuntimeError('Neural server not ready')
            return engine
        except BaseException:
            engine.stop(wait=True)
            self._servers.pop(kind, None)
            raise

    def generation(self, model, *, gpu=True):
        with self._lock:
            engine = self._start('generation', model, ['-c', '8192', '-np', '1'], gpu)
            return GenerationClient(port=engine.port, api_key=engine.key)

    def embedding(self, model, *, gpu=False):
        with self._lock:
            path = Path(model).resolve(strict=True)
            with path.open('rb') as stream:
                identity = sha256()
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    identity.update(block)
            engine = self._start('embedding', path, ['--embedding', '-c', '2048', '-b', '2048', '-ub', '2048'], gpu)
            try:
                client = EmbeddingClient(port=engine.port, api_key=engine.key)
                client.embed('RuscaLore embedding dimension check')
                return client, identity.hexdigest(), client.dimensions
            except BaseException:
                engine.stop(wait=True)
                self._servers.pop('embedding', None)
                raise

    def close(self):
        with self._lock:
            for kind, engine in list(self._servers.items()):
                engine.stop(wait=True)
                self._servers.pop(kind)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
