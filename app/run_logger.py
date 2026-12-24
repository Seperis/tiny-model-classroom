"""
run_logger.py -- the classroom's training diary.

Every training run writes <run folder>/metrics.jsonl: one JSON record per line, written and
flushed the moment it happens, never rewritten. The classroom's pages only ever READ that file.

Record types: meta (once, at the start), step, eval (a practice exam), sample (writing the
model produced), checkpoint, note, finish.

Copied from Jenn's earlier dashboard project (2026-12-24), keeping only the recording part.
The live dashboard server it used to include isn't part of the classroom.
"""

from __future__ import annotations

import json
import math
import pathlib
import time

SCHEMA_VERSION = 1


def _num(v):
    """Plain float/int from Python numbers, numpy scalars, or 0-d torch tensors.
    NaN/Inf become strings, because strict JSON can't hold them and the
    dashboard needs to SEE them rather than silently drop them."""
    if v is None:
        return None
    if hasattr(v, "item"):          # torch / numpy scalar
        v = v.item()
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v
    v = float(v)
    if math.isnan(v):
        return "NaN"
    if math.isinf(v):
        return "Infinity" if v > 0 else "-Infinity"
    return v


def _clean(obj):
    if isinstance(obj, dict):
        return {str(k): _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    if isinstance(obj, str) or obj is None:
        return obj
    try:
        return _num(obj)
    except (TypeError, ValueError):
        return str(obj)


class RunLogger:
    def __init__(self, log_dir, run_name: str | None = None, resume: bool = False):
        self.dir = pathlib.Path(log_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "metrics.jsonl"
        if self.path.exists() and self.path.stat().st_size > 0 and not resume:
            raise FileExistsError(
                f"{self.path} already has data. Use a new folder for a new run, "
                "or RunLogger(..., resume=True) to keep appending to this one."
            )
        self.run_name = run_name or self.dir.name
        self._f = open(self.path, "a", encoding="utf-8")

    # ---- writing -------------------------------------------------------
    def _write(self, rec: dict):
        rec = _clean(rec)
        rec.setdefault("time", time.time())
        self._f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        self._f.flush()

    def meta(self, model=None, data=None, hparams=None, max_steps=None, notes=None):
        """Run description. Call once at the start (calling again updates it)."""
        self._write({"type": "meta", "schema": SCHEMA_VERSION,
                     "run_name": self.run_name, "model": model or {},
                     "data": data or {}, "hparams": hparams or {},
                     "max_steps": max_steps, "notes": notes,
                     "started_at": time.time()})

    def step(self, step, loss, lr=None, grad_norm=None, tokens_per_sec=None,
             tokens_seen=None, **extra):
        """One training step's numbers. Log every N steps, not necessarily every step."""
        rec = {"type": "step", "step": int(step), "loss": loss, "lr": lr,
               "grad_norm": grad_norm, "tokens_per_sec": tokens_per_sec,
               "tokens_seen": tokens_seen}
        if extra:
            rec["extra"] = extra
        self._write(rec)

    def eval(self, step, val_loss, **extra):
        rec = {"type": "eval", "step": int(step), "val_loss": val_loss}
        if extra:
            rec["extra"] = extra
        self._write(rec)

    def sample(self, step, text: str, prompt: str | None = None):
        """Text the model generated at this step (the fun part)."""
        self._write({"type": "sample", "step": int(step), "prompt": prompt,
                     "text": str(text)})

    def checkpoint(self, step, path):
        self._write({"type": "checkpoint", "step": int(step), "path": str(path)})

    def note(self, step, text: str):
        """Your own annotation, e.g. 'lowered LR by hand', shown on the charts."""
        self._write({"type": "note", "step": int(step), "text": str(text)})

    def finish(self, status: str = "finished"):
        self._write({"type": "finish", "status": status})

    def close(self):
        self._f.close()
