"""EVRP Benchmark Datasets - provenance-first catalogue, parsers, validation and access API.

Public API is imported lazily (PEP 562) so ``python -m evrp_bench.runner`` stays clean.
"""
from importlib import import_module

_EXPORTS = {
    "list_instances": "loader", "load": "loader", "iter_instances": "loader",
    "InstanceInfo": "loader", "InstanceNotFound": "loader",
    "check_instance": "semantic",
    "make_lock": "lock", "verify_lock": "lock", "write_lock": "lock",
    "build_cards": "cards", "load_cards": "cards", "check_cards": "cards", "write_cards": "cards",
    "to_json": "export", "to_cvrp_vrplib": "export", "bibtex_for": "export",
    "Instance": "model", "Node": "model", "Vehicle": "model",
    "build_index": "index", "write_index": "index", "fetch": "fetch",
    "list_variants": "variants", "list_by_variant": "variants",
    "list_vrprep_instances": "vrprep", "list_vrprep_datasets": "vrprep", "list_vrprep_variants": "vrprep",
    "load_vrprep": "vrprep", "read_instance": "vrprep", "norm_variant": "vrprep",
}
__all__ = sorted(_EXPORTS)


def __getattr__(name):
    if name in _EXPORTS:
        return getattr(import_module(f".{_EXPORTS[name]}", __name__), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
