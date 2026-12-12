"""CitationResolver: checks one citation of the assessment against the parsed evidence.

    check = resolver.check(document, "EV-07.pdf › p3.b5.r3", "jdoe | Admin | Disabled")
    check = resolver.check(workbook, "EV-12.xlsx › Export!A250", "user249", rows=read_rows_file)

`document` is the evidence file the address starts with. The result says whether the address
exists and whether the quote is in it, and where it is: a label for people, the source of a
nested file, the box on the page for PDF units, the cell for workbooks. No AI: the same
citation always gives the same result. `rows` reads a workbook's long tables (tables/*.jsonl)
from next to the JSON, for rows after the first 20.
"""
from __future__ import annotations

from typing import Optional

from app.Domain.Evidence.Data.citation_check import CitationCheckData
from app.Domain.Evidence.Data.locator import LocatorData
from app.Domain.Evidence.Enums import CitationStatus
from app.Domain.Evidence.Exceptions import InvalidLocator
from app.Domain.Evidence.Services.evidence_units import EvidenceUnits
from app.Domain.Evidence.Services.locator_labels import LocatorLabels
from app.Domain.Evidence.Services.quote_normaliser import QuoteNormaliser
from app.Domain.Evidence.Services.sheet_units import RowsReader


class CitationResolver:
    def __init__(self, units: EvidenceUnits, labels: LocatorLabels, normaliser: QuoteNormaliser) -> None:
        self.units = units
        self.labels = labels
        self.normaliser = normaliser

    def check(self, document, ref: str, quote: str, rows: Optional[RowsReader] = None) -> CitationCheckData:
        try:
            locator = LocatorData.parse(ref)
        except InvalidLocator as exc:
            return self.unresolvable(ref, quote, str(exc))

        found, reason = self.units.find(document, locator, rows)
        if found is None:
            return self.unresolvable(ref, quote, reason)

        verified = self.normaliser.contains(found.text, quote)
        return CitationCheckData(
            ref=ref,
            quote=quote,
            status=CitationStatus.VERIFIED if verified else CitationStatus.NOT_FOUND,
            label=self.labels.label(found.document, locator.unit),
            source=found.attachment.source if found.attachment else None,
            part=found.part,
            block=found.block.id if found.block else None,
            bbox=found.bbox,
            cell=found.cell,
            text=found.text,
        )

    @staticmethod
    def unresolvable(ref: str, quote: str, reason: str) -> CitationCheckData:
        return CitationCheckData(ref=ref, quote=quote, status=CitationStatus.UNRESOLVABLE, reason=reason)
