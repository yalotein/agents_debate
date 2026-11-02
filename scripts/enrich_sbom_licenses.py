#!/usr/bin/env python3
"""Add reviewed PyPI license metadata to the three current S15 SBOM gaps.

This is intentionally version-pinned. A lock update must trigger a fresh
metadata review instead of silently inheriting a prior license mapping.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

REVIEWED_LICENSES: dict[str, dict[str, str]] = {
    "protobuf": {
        "version": "7.36.2",
        "spdx": "BSD-3-Clause",
        "source": "https://pypi.org/project/protobuf/7.36.2/",
    },
    "pydeck": {
        "version": "0.9.3",
        "spdx": "Apache-2.0",
        "source": "https://pypi.org/project/pydeck/0.9.3/",
    },
    "tiktoken": {
        "version": "0.14.0",
        "spdx": "MIT",
        "source": "https://pypi.org/project/tiktoken/0.14.0/",
    },
}


def enrich_bom(bom: dict[str, Any]) -> dict[str, Any]:
    components = bom.get("components")
    if not isinstance(components, list):
        raise ValueError("CycloneDX BOM must contain a components list")

    by_name: dict[str, list[dict[str, Any]]] = {}
    for component in components:
        if isinstance(component, dict) and isinstance(component.get("name"), str):
            by_name.setdefault(component["name"], []).append(component)

    for name, reviewed in REVIEWED_LICENSES.items():
        matches = by_name.get(name, [])
        if len(matches) != 1:
            raise ValueError(f"expected exactly one {name} component, found {len(matches)}")
        component = matches[0]
        if component.get("version") != reviewed["version"]:
            raise ValueError(
                f"{name} version changed: expected {reviewed['version']}, "
                f"found {component.get('version')!r}; review license metadata again"
            )

        expected_license = {"id": reviewed["spdx"]}
        licenses = component.get("licenses")
        if licenses:
            ids = {
                entry.get("license", {}).get("id")
                for entry in licenses
                if isinstance(entry, dict) and isinstance(entry.get("license"), dict)
            }
            if reviewed["spdx"] not in ids:
                raise ValueError(f"{name} already has license metadata that conflicts with review")
        else:
            component["licenses"] = [
                {"license": {**expected_license, "acknowledgement": "declared"}}
            ]

        properties = component.setdefault("properties", [])
        if not isinstance(properties, list):
            raise ValueError(f"{name} properties must be a list")
        evidence_property = {
            "name": "agents-debate:license-metadata-source",
            "value": reviewed["source"],
        }
        if evidence_property not in properties:
            properties.append(evidence_property)

    missing = [component.get("name") for component in components if not component.get("licenses")]
    if missing:
        raise ValueError(f"unreviewed components still lack license metadata: {missing}")
    return bom


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="raw CycloneDX JSON BOM")
    parser.add_argument("output", type=Path, help="enriched CycloneDX JSON BOM")
    args = parser.parse_args()

    bom = json.loads(args.input.read_text(encoding="utf-8"))
    enriched = enrich_bom(bom)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(enriched, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
