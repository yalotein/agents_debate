"""Tests for version-locked, source-attributed S15 SBOM license enrichment."""

import runpy
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "enrich_sbom_licenses.py"
_ENRICH_BOM = runpy.run_path(str(_SCRIPT))["enrich_bom"]


def _bom():
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "components": [
            {"name": "protobuf", "version": "7.36.2"},
            {"name": "pydeck", "version": "0.9.3"},
            {"name": "tiktoken", "version": "0.14.0"},
            {
                "name": "already-reviewed",
                "version": "1.0",
                "licenses": [{"license": {"id": "MIT"}}],
            },
        ],
    }


def test_enrichment_adds_exact_reviewed_licenses_and_source_properties_idempotently():
    bom = _bom()

    first = _ENRICH_BOM(bom)
    second = _ENRICH_BOM(first)

    components = {component["name"]: component for component in second["components"]}
    assert components["protobuf"]["licenses"][0]["license"]["id"] == "BSD-3-Clause"
    assert components["pydeck"]["licenses"][0]["license"]["id"] == "Apache-2.0"
    assert components["tiktoken"]["licenses"][0]["license"]["id"] == "MIT"
    assert all(
        len(component.get("properties", [])) == 1
        for component in components.values()
        if component["name"] in {"protobuf", "pydeck", "tiktoken"}
    )
    assert second == first


def test_enrichment_fails_closed_on_version_drift():
    bom = _bom()
    next(component for component in bom["components"] if component["name"] == "pydeck")[
        "version"
    ] = "0.9.4"

    with pytest.raises(ValueError, match="version changed"):
        _ENRICH_BOM(bom)


def test_enrichment_fails_closed_on_unreviewed_license_gap():
    bom = _bom()
    bom["components"].append({"name": "new-package", "version": "1.0"})

    with pytest.raises(ValueError, match="unreviewed components"):
        _ENRICH_BOM(bom)
