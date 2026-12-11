"""State adapter protocol, source discovery and allow-listed field projection."""

import hashlib
import json
from datetime import date, datetime
from importlib import import_module, resources
from typing import Protocol

from attrs import define

from .models import Access, Kind, Record, Source, StateProfile, codec

DATA = json.loads(resources.files("gvmt_registry").joinpath("catalog.json").read_text(encoding="utf-8"))
STATES = tuple(sorted(DATA["states"]))


class UnsupportedAccess(ValueError):
    """Source does not support this ingestion mode."""


class RegistryAdapter(Protocol):
    @property
    def profile(self) -> StateProfile: ...

    def source(self, key: str) -> Source: ...

    def project(self, source: Source, row: dict[str, object]) -> Record | None: ...


def iso_day(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        token = value.split()[0]
        return datetime.strptime(token, "%Y%m%d" if len(token) == 8 and token.isdigit() else "%m/%d/%Y").date()


@define(frozen=True)
class ConfiguredAdapter:
    profile: StateProfile

    def source(self, key: str) -> Source:
        for source in self.profile.sources:
            if source.key == key:
                return source
        raise UnsupportedAccess(f"{self.profile.code}: no verified source named {key!r}")

    def project(self, source: Source, row: dict[str, object]) -> Record | None:
        # Select only declared business fields. Never retain contact/address/agent data.
        values = {
            target: str(row[field]).strip() if row.get(field) is not None else None for target, field in (source.fields or {}).items()
        }
        identity = values.get("registry_identifier")
        if identity and source.identifier_prefix:
            if not identity.startswith(source.identifier_prefix):
                raise ValueError("Registry identifier does not match its source namespace.")
            identity = identity.removeprefix(source.identifier_prefix)
            values["registry_identifier"] = identity
        filing = values.get("filing_identifier")
        source_record_id = values.get("source_record_identifier")
        if "source_record_identifier" in values and not source_record_id:
            raise ValueError("The source row identifier is missing.")
        if not identity or (source.kind is Kind.FILING and not (filing or source_record_id)):
            return None
        clean = {}
        invalid_dates = {}
        for key_name, value in values.items():
            try:
                clean[key_name] = iso_day(value) if key_name.endswith("_on") else value
            except ValueError:
                if value:
                    invalid_dates[key_name] = value
                clean[key_name] = None
        key = f"{identity}:{filing}" if filing else identity
        if source_record_id:
            # Keep publisher rows distinct without inventing new legal entities.
            key = f"source-row:{source_record_id}"
        # Grouped entity snapshots can have multiple factual variants for one ID.
        # Preserve differences rather than picking silently based on API response order.
        if source.grouped or source.kind is Kind.MERGER:
            signature = json.dumps(values, sort_keys=True).encode()
            key += ":" + hashlib.sha256(signature).hexdigest()
        return Record(
            state=self.profile.code,
            source_key=source.key,
            kind=source.kind,
            namespace=source.namespace,
            record_key=key,
            invalid_dates=invalid_dates,
            **clean,
        )


def configured(code: str) -> RegistryAdapter:
    entry = DATA["states"][code]
    specs = entry.get("sources")
    if not specs:
        specs = [
            {
                "key": "registry",
                "title": f"{entry['name']} registry",
                "access": Access.ORDER.value if entry.get("automation") == "manual_or_bulk_order" else Access.UNREVIEWED.value,
                "citation": entry.get("official_source") or entry["directory_link"],
                "coverage": entry.get(
                    "coverage",
                    "Directory route only; bulk access and coverage unverified.",
                ),
            }
        ]
    return ConfiguredAdapter(
        StateProfile(
            code=code,
            name=entry["name"],
            directory_url=entry["directory_link"],
            sources=tuple(codec.structure(item, Source) for item in specs),
        )
    )


def get_adapter(code: str) -> RegistryAdapter:
    code = code.upper()
    if code not in STATES:
        raise ValueError(f"Unknown US state: {code}")
    return import_module(f".states.{code.lower()}", __package__).ADAPTER
