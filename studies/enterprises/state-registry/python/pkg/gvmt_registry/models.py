"""Stable, versioned observations. A filing is never an ownership assertion."""

from datetime import date, datetime
from enum import StrEnum

from attrs import define, field
from cattrs import Converter

SCHEMA_VERSION = 1


class Access(StrEnum):
    API = "api"
    CSV = "csv"
    MANUAL = "manual"
    ORDER = "order"
    PUBLIC_LOGIN = "public_login"
    UNREVIEWED = "unreviewed"


class Kind(StrEnum):
    REGISTRATION = "registration"
    FILING = "filing_index_event"
    MERGER = "merger_index_event"


@define(frozen=True, kw_only=True)
class Source:
    key: str
    title: str
    access: Access
    citation: str
    coverage: str
    url: str | None = None
    kind: Kind = Kind.REGISTRATION
    fields: dict[str, str] | None = None
    order: str | None = None
    numeric_key: bool = False
    grouped: bool = False
    namespace: str = "registry"
    delimiter: str = ","
    encoding: str = "utf-8-sig"
    identifier_prefix: str | None = None


@define(frozen=True, kw_only=True)
class StateProfile:
    code: str
    name: str
    directory_url: str
    sources: tuple[Source, ...]


@define(frozen=True, kw_only=True)
class Record:
    state: str
    source_key: str
    kind: Kind
    registry_identifier: str
    namespace: str
    record_key: str
    source_record_identifier: str | None = None
    legal_name: str | None = None
    entity_type: str | None = None
    jurisdiction: str | None = None
    status: str | None = None
    status_recorded_on: date | None = None
    registry_filed_on: date | None = None
    registry_reported_formation_on: date | None = None
    domicile: str | None = None
    filing_identifier: str | None = None
    filing_type: str | None = None
    filed_on: date | None = None
    effective_on: date | None = None
    survivor_identifier: str | None = None
    foreign_name: str | None = None
    other_registry_identifier: str | None = None
    invalid_dates: dict[str, str] = field(factory=dict)
    schema_version: int = SCHEMA_VERSION

    @property
    def entity_key(self) -> str:
        return f"US-{self.state}:{self.namespace}:{self.registry_identifier}"


@define(frozen=True, kw_only=True)
class PageReceipt:
    endpoint: str
    fetched_at: datetime
    sha256: str
    source_rows: int
    source_revision: str | None
    continuation: str | None
    status: str


codec = Converter(forbid_extra_keys=True, omit_if_default=True)
codec.register_unstructure_hook(date, date.isoformat)
codec.register_structure_hook(date, lambda value, _: date.fromisoformat(value))
codec.register_unstructure_hook(datetime, datetime.isoformat)
codec.register_structure_hook(datetime, lambda value, _: datetime.fromisoformat(value))


@define(frozen=True, kw_only=True)
class Relationship:
    assertion_id: str
    owner_entity_key: str
    subject_entity_key: str
    relationship: str
    observed_on: date
    citation: str
    locator: str
    percentage: float | None = None
    effective_start: date | None = None
    effective_end: date | None = None
    scope: str = "corporate_entity"
    schema_version: int = SCHEMA_VERSION


@define(frozen=True, kw_only=True)
class CorporateEvent:
    event_id: str
    predecessor: str
    successor: str
    event_type: str
    event_on: date
    citation: str
    description: str
    schema_version: int = SCHEMA_VERSION
