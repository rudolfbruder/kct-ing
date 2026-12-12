"""EvidenceQueries: what evidence there is to parse, what was parsed, and its output files.

    kct.evidence.queries.files("KC-0472/")          files that can be parsed: PDF, Word, email (outputs left out)
    kct.evidence.queries.results("KC-0472")          ParseResultData of the case, oldest first
    kct.evidence.queries.output_file(result, "images/p3_1.png")   bytes of a file of the output
    kct.evidence.queries.domains()                   every domain with its cases, files parsed or not
    kct.evidence.queries.cases("IAM")                the cases of one domain
    kct.evidence.queries.case("IAM", "KC-0472")      the files of one case, parsed or not
    kct.evidence.queries.evidence_map("IAM", "KC-0472")   every file of the case and every file inside them
    kct.evidence.queries.evidence_text("IAM", "KC-0472")  the case's evidence as text, every unit with its address
    kct.evidence.queries.resolve("KC-0472", "EV-07.pdf › p3.b5.r3", "jdoe | Admin")   checks a citation

The storage holds <domain>/<case>/<files>: IAM/KC-0472/EV-07.pdf is case KC-0472 of domain IAM.
"""
from __future__ import annotations

from typing import Dict, List

from app.Domain.Evidence.Actions.parse_evidence import OUTPUT_SUFFIX, output_folder
from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Contracts.evidence_text_renderer import EvidenceTextRenderer
from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.citation_check import CitationCheckData
from app.Domain.Evidence.Data.evidence_map import EvidenceMapData, map_entry, unparsed_entry
from app.Domain.Evidence.Data.evidence_status import CaseStatusData, DomainStatusData, FileStatusData, ParsedFileData
from app.Domain.Evidence.Data.locator import LocatorData
from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Exceptions import InvalidLocator
from app.Domain.Evidence.Services.citation_resolver import CitationResolver
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers


class EvidenceQueries:
    def __init__(self, parsers: EvidenceParsers, storage: EvidenceStorage, results: ParseResultRepository,
                 renderer: EvidenceTextRenderer, citations: CitationResolver) -> None:
        self.parsers = parsers
        self.storage = storage
        self.repository = results
        self.renderer = renderer
        self.citations = citations

    def files(self, prefix: str = "") -> List[str]:
        # Only files we can parse, and not the files we wrote ourselves (attachments in *.structure/).
        return [path for path in self.storage.list(prefix)
                if self.parsers.supports(path) and f"{OUTPUT_SUFFIX}/" not in path]

    def results(self, case_id: str) -> List[ParseResultData]:
        return self.repository.for_case(case_id)

    def output_file(self, result: ParseResultData, relative: str) -> bytes:
        return self.storage.read(output_folder(result.file) + relative)

    def domains(self) -> List[DomainStatusData]:
        parsed = self._parsed_by_file()
        return [DomainStatusData(domain=domain, cases=self._cases(domain, cases, parsed))
                for domain, cases in sorted(self._tree("").items())]

    def cases(self, domain: str) -> List[CaseStatusData]:
        domain = domain.strip("/")
        cases = self._tree(domain + "/").get(domain, {})
        return self._cases(domain, cases, self._parsed_by_file())

    def case(self, domain: str, case_id: str) -> CaseStatusData:
        domain, case_id = domain.strip("/"), case_id.strip("/")
        paths = self._tree(f"{domain}/{case_id}/").get(domain, {}).get(case_id, [])
        parsed = self._parsed_by_file()
        return CaseStatusData(domain=domain, case_id=case_id, files=[self._status(p, parsed) for p in paths])

    def evidence_map(self, domain: str, case_id: str) -> EvidenceMapData:
        """The case's evidence files, each with the files found inside it (the newest parse of each file)."""
        case = self.case(domain, case_id)
        newest = self._newest(case.case_id)
        entries = []
        for status in case.files:
            result = newest.get(status.file)
            name = status.file.rsplit("/", 1)[-1]
            entries.append(map_entry(result.document) if result else unparsed_entry(name))
        return EvidenceMapData(domain=case.domain, case_id=case.case_id, files=entries)

    def evidence_text(self, domain: str, case_id: str) -> str:
        """Every evidence file of the case as text for the assessment (the newest parse of each file).
        Files not parsed yet are listed, so the assessment knows they exist."""
        case = self.case(domain, case_id)
        newest = self._newest(case.case_id)
        texts = []
        for status in case.files:
            result = newest.get(status.file)
            name = status.file.rsplit("/", 1)[-1]
            texts.append(self.renderer.render(result.document) if result else f"=== {name}: not parsed yet")
        return "\n\n".join(texts)

    def resolve(self, case_id: str, ref: str, quote: str) -> CitationCheckData:
        """Check a citation of the assessment: does the address exist in the case's evidence, and is
        the quote in it? Uses the newest parse of the evidence file the address starts with."""
        try:
            file_name = LocatorData.parse(ref).file
        except InvalidLocator as exc:
            return self.citations.unresolvable(ref, quote, str(exc))

        results = [r for r in self._newest(case_id).values() if r.document.file == file_name]
        if not results:
            return self.citations.unresolvable(ref, quote, f"no parsed evidence file {file_name!r} in case {case_id}")
        result = results[0]
        # A workbook's long tables are in files next to its JSON; they are read only when cited.
        return self.citations.check(result.document, ref, quote, rows=lambda relative: self.output_file(result, relative))

    def _newest(self, case_id: str) -> Dict[str, ParseResultData]:
        """The newest parse of every file of the case, by path (results are oldest first)."""
        return {result.file: result for result in self.results(case_id)}

    def _tree(self, prefix: str) -> Dict[str, Dict[str, List[str]]]:
        """{domain: {case: [paths]}} of the parseable files under the prefix."""
        tree: Dict[str, Dict[str, List[str]]] = {}
        for path in self.files(prefix):
            parts = path.split("/")
            if len(parts) < 3:
                continue                    # a case file is <domain>/<case>/<file>; others belong to no case
            tree.setdefault(parts[0], {}).setdefault(parts[1], []).append(path)
        return tree

    def _cases(self, domain: str, cases: Dict[str, List[str]],
               parsed: Dict[str, ParsedFileData]) -> List[CaseStatusData]:
        return [CaseStatusData(domain=domain, case_id=case_id, files=[self._status(p, parsed) for p in paths])
                for case_id, paths in sorted(cases.items())]

    def _parsed_by_file(self) -> Dict[str, ParsedFileData]:
        return {p.file: p for p in self.repository.parsed_files()}

    def _status(self, path: str, parsed: Dict[str, ParsedFileData]) -> FileStatusData:
        status = FileStatusData(file=path, file_uri=self.storage.uri(path))
        last = parsed.get(path)
        if last is None:
            return status
        return status.model_copy(update=last.model_dump(include={"parsed_at", "output_uri", "kind", "title",
                                                                 "attachment_count", "not_parsed_count"}))
