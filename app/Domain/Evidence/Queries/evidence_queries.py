"""EvidenceQueries: what evidence there is to parse, what was parsed, and its output files.

    kct.evidence.queries.files("KC-0472/")          PDFs that can be parsed (outputs left out)
    kct.evidence.queries.results("KC-0472")          ParseResultData of the case, oldest first
    kct.evidence.queries.output_file(result, "images/p3_1.png")   bytes of a file of the output
    kct.evidence.queries.domains()                   every domain with its cases, PDFs parsed or not
    kct.evidence.queries.cases("IAM")                the cases of one domain
    kct.evidence.queries.case("IAM", "KC-0472")      the PDFs of one case, parsed or not

The storage holds <domain>/<case>/<files>: IAM/KC-0472/EV-07.pdf is case KC-0472 of domain IAM.
"""
from __future__ import annotations

from typing import Dict, List

from app.Domain.Evidence.Actions.parse_evidence import OUTPUT_SUFFIX, output_folder
from app.Domain.Evidence.Contracts.evidence_storage import EvidenceStorage
from app.Domain.Evidence.Contracts.parse_result_repository import ParseResultRepository
from app.Domain.Evidence.Data.evidence_status import CaseStatusData, DomainStatusData, FileStatusData, ParsedFileData
from app.Domain.Evidence.Data.parse_result import ParseResultData
from app.Domain.Evidence.Services.evidence_parsers import EvidenceParsers


class EvidenceQueries:
    def __init__(self, parsers: EvidenceParsers, storage: EvidenceStorage, results: ParseResultRepository) -> None:
        self.parsers = parsers
        self.storage = storage
        self.repository = results

    def files(self, prefix: str = "") -> List[str]:
        # Only files we can parse, and not the PDFs we wrote ourselves (embedded files in *.structure/).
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
        return status.model_copy(update={"parsed_at": last.parsed_at, "output_uri": last.output_uri})
