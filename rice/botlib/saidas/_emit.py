"""Carrega o rice-island-emit (o mesmo que os adaptadores usam) como módulo."""
import importlib.machinery
import importlib.util

from ..pastas import RICE


def load():
    loader = importlib.machinery.SourceFileLoader("rice_island_emit", str(RICE / "bin" / "rice-island-emit"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("rice_island_emit", loader))
    loader.exec_module(module)
    return module


emitter = load()
