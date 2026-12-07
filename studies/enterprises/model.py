"""Typed, source-linked enterprise events and accounting-safe combinations."""

from __future__ import annotations

from csv import DictReader
from datetime import date
from decimal import Decimal
from pathlib import Path

from attrs import define
from cattrs import Converter


@define(frozen=True)
class Company:
    company_id: str
    name: str
    state: str = ""
    state_basis: str = ""
    source_url: str = ""


@define(frozen=True)
class Transaction:
    source_id: str
    target_id: str
    date: date
    kind: str
    source_url: str
    notes: str = ""

    def __attrs_post_init__(self):
        if not self.source_id or not self.target_id or self.source_id == self.target_id or not self.source_url.startswith("https://"):
            raise ValueError(f"Invalid or unsourced transaction: {self}")


@define(frozen=True)
class Filing:
    company_id: str
    period_start: date | None
    period_end: date
    as_of: date
    currency: str
    revenue: Decimal | None
    profit: Decimal | None
    market_cap: Decimal | None
    pe_ratio: Decimal | None
    market_date: date | None
    revenue_source: str = ""
    profit_source: str = ""
    market_source: str = ""
    notes: str = ""


@define(frozen=True)
class ComparableTotals:
    """Illustrative sum of standalone periods, never a post-deal filing."""

    companies: frozenset[str]
    currency: str
    period_start: date
    period_end: date
    revenue: Decimal | None
    profit: Decimal | None
    market_cap: Decimal | None = None
    market_date: date | None = None

    @classmethod
    def from_filing(cls, filing: Filing) -> ComparableTotals:
        if filing.period_start is None:
            raise ValueError("A comparable financial period must have two date boundaries")
        return cls(
            frozenset({filing.company_id}),
            filing.currency,
            filing.period_start,
            filing.period_end,
            filing.revenue,
            filing.profit,
            filing.market_cap,
            filing.market_date,
        )

    @property
    def pe_ratio(self):
        """Price/earnings is a quotient, never the sum of issuer multiples."""
        if self.market_cap is not None and self.market_date and self.profit is not None and self.profit > 0:
            return self.market_cap / self.profit
        return None

    def __add__(self, other):
        if not isinstance(other, ComparableTotals):
            return NotImplemented
        if self.companies & other.companies:
            raise ValueError("Combining overlapping entities would double-count")
        if (self.currency, self.period_start, self.period_end) != (other.currency, other.period_start, other.period_end):
            raise ValueError("Combine only identical reporting windows and currencies")
        same_market = self.market_date is not None and self.market_date == other.market_date
        return ComparableTotals(
            self.companies | other.companies,
            self.currency,
            self.period_start,
            self.period_end,
            strict_sum(self.revenue, other.revenue),
            strict_sum(self.profit, other.profit),
            strict_sum(self.market_cap, other.market_cap) if same_market else None,
            self.market_date if same_market else None,
        )

    def __radd__(self, other):
        if isinstance(other, int) and other == 0:
            return self
        return NotImplemented


def strict_sum(left, right):
    return None if left is None or right is None else left + right


converter = Converter()
converter.register_structure_hook(date, lambda value, _: date.fromisoformat(value))
converter.register_structure_hook(Decimal, lambda value, _: Decimal(value))
converter.register_unstructure_hook(date, date.isoformat)
converter.register_unstructure_hook(Decimal, str)


def rows(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        yield from DictReader(stream)


def present(row, field):
    val = row.get(field)
    return val if val is not None and val.strip() else None


def load_companies(path):
    keys = ("company_id", "name", "state", "state_basis", "source_url")
    companies = [converter.structure({k: r.get(k, "") for k in keys}, Company) for r in rows(path)]
    if len({x.company_id for x in companies}) != len(companies):
        raise ValueError("Duplicate company identifier")
    return companies


def load_transactions(path):
    keys = ("source_id", "target_id", "date", "kind", "source_url", "notes")
    txs = [converter.structure({k: r.get(k, "") for k in keys}, Transaction) for r in rows(path)]
    if len(set(txs)) != len(txs):
        raise ValueError("Duplicate transaction record")
    return sorted(txs, key=lambda x: (x.date, x.source_id, x.target_id, x.kind))


def load_filings(path):
    keys = (
        "company_id",
        "period_start",
        "period_end",
        "as_of",
        "currency",
        "revenue",
        "profit",
        "market_cap",
        "pe_ratio",
        "market_date",
        "revenue_source",
        "profit_source",
        "market_source",
        "notes",
    )
    required = {"company_id", "period_end", "as_of", "currency"}
    refs = {"revenue_source", "profit_source", "market_source", "notes"}
    filings = []
    for row in rows(path):
        data = {k: row[k] if k in required else row.get(k, "") if k in refs else present(row, k) for k in keys}
        item = converter.structure(data, Filing)
        if item.period_end > item.as_of or (item.period_start and item.period_start > item.period_end):
            raise ValueError(f"Invalid fiscal chronology: {item}")
        if item.market_date and item.market_date > item.as_of:
            raise ValueError(f"Price from the future: {item}")
        for name in ("revenue", "profit", "market_cap", "pe_ratio"):
            amount = getattr(item, name)
            if amount is not None and not amount.is_finite():
                raise ValueError(f"Nonfinite {name}: {item}")
        if item.pe_ratio is not None and (not item.market_date or not item.market_source):
            raise ValueError(f"Unverified P/E: {item}")
        filings.append(item)
    return filings
