"""ParsingAgentTools: the tools of the parsing agent, as plain methods that return plain dicts.

The bucket holds <domain>/<case>/<files>, for example IAM/KC-0472/EV-07.pdf.

    tools = ParsingAgentTools(kct.evidence)
    tools.list_domains()                                 every domain: cases, files parsed or not
    tools.list_cases("IAM")                              the cases of a domain
    tools.case_status("IAM", "KC-0472")                  each file: parsed when, kind, files inside, links
    tools.case_map("IAM", "KC-0472")                     the tree of the files and the files inside them
    tools.parse_case("IAM", "KC-0472")                   only says what would be parsed
    tools.parse_case("IAM", "KC-0472", confirmed=True)   parses: summary, OK or FAILED per file, links
    tools.download("IAM", "KC-0472", "EV-07.pdf")        copies the file and its output to this machine

ADK reads each method's name, arguments and docstring and offers them to the model as tools, so
the docstrings are written for the model. The methods only call queries and actions. Icons,
counts and links are made here, in code, so the model only has to show them.
Every method returns a dict; an error becomes {"error": "..."} so the agent can say what went wrong.
"""
from __future__ import annotations

import functools
import logging

from app.Domain.Evidence.Actions.parse_evidence import output_folder
from app.Domain.Evidence.Data.evidence_status import CaseStatusData, FileStatusData
from app.Providers.evidence_service_provider import EvidenceDomain
from app.Support.links import browser_link, folder_link

log = logging.getLogger(__name__)

PARSED, FAILED, NOT_PARSED = "✅", "❌", "⬜"


def reports_errors(method):
    """Turn an exception into {"error": ...}: the model can explain it, and the chat goes on."""
    @functools.wraps(method)
    def wrapper(*args, **kwargs):
        try:
            return method(*args, **kwargs)
        except Exception as exc:  # the model must see every error, not only ours
            log.exception("Tool %s failed", method.__name__)
            return {"error": f"{type(exc).__name__}: {exc}"}
    return wrapper


def counts(files: list) -> str:
    """"2 ✅ parsed, 1 ⬜ not parsed" """
    parsed = sum(f.parsed for f in files)
    return f"{parsed} {PARSED} parsed, {len(files) - parsed} {NOT_PARSED} not parsed"


class ParsingAgentTools:
    def __init__(self, evidence: EvidenceDomain) -> None:
        self.evidence = evidence

    @reports_errors
    def list_domains(self) -> dict:
        """List every domain (a top folder of the evidence bucket) with its number of cases and
        how many of its evidence files are parsed and not parsed."""
        domains = self.evidence.queries.domains()
        if not domains:
            return {"error": "No domains found: the bucket has no <domain>/<case>/<file>."}
        return {"domains": [{"domain": d.domain, "cases": len(d.cases), "files": len(d.files),
                             "summary": counts(d.files)} for d in domains]}

    @reports_errors
    def list_cases(self, domain: str) -> dict:
        """List the cases of one domain, each with its number of files parsed and not parsed.

        Args:
            domain: the domain folder, for example "IAM".
        """
        cases = self.evidence.queries.cases(domain)
        if not cases:
            return {"error": f"No cases found in domain {domain}."}
        return {"domain": domain, "cases": [{"case_id": c.case_id, "files": len(c.files),
                                             "summary": counts(c.files)} for c in cases]}

    @reports_errors
    def case_status(self, domain: str, case_id: str) -> dict:
        """List the evidence files (PDF, Word, email, Excel) of one case. For each: an icon (✅ parsed,
        ⬜ not parsed), when it was parsed, its kind and title, how many files were found inside it
        and how many of those could not be read, and links to the file and to its JSON.

        Args:
            domain: the domain folder, for example "IAM".
            case_id: the case folder, for example "KC-0472".
        """
        case = self.evidence.queries.case(domain, case_id)
        if not case.files:
            return {"error": f"No evidence files found in {domain}/{case_id}/."}
        return self._case(case)

    @reports_errors
    def case_map(self, domain: str, case_id: str) -> dict:
        """Show what is inside the evidence of a case: every parsed file and, under it, every
        file found inside it (attachments of emails, files embedded in Word, Excel or PDF), with where
        it was found and why a file could not be read. Return the "map" text to the user as it is.

        Args:
            domain: the domain folder, for example "IAM".
            case_id: the case folder, for example "KC-0472".
        """
        return {"domain": domain, "case_id": case_id, "map": self.evidence.queries.evidence_map(domain, case_id).text()}

    @reports_errors
    def parse_case(self, domain: str, case_id: str, only_new: bool = True, confirmed: bool = False) -> dict:
        """Parse the evidence files of a case into JSON: saved next to each file and recorded in BigQuery.
        Files found inside them (email attachments, embedded files) are parsed too.

        First call it with confirmed=False: nothing is parsed, it only returns the files that
        would be parsed. Show them to the user and ask. Call it again with confirmed=True only
        after the user said yes.

        Args:
            domain: the domain folder, for example "IAM".
            case_id: the case folder, for example "KC-0472".
            only_new: True parses only the files not parsed yet; False parses every file again.
            confirmed: True only after the user agreed to parse the listed files.
        """
        files = self.evidence.parse_case.files_to_parse(domain, case_id, only_new)
        if not files:
            return {"domain": domain, "case_id": case_id, "to_parse": [],
                    "note": "Nothing to parse: every file is parsed already."}
        if not confirmed:
            return {"domain": domain, "case_id": case_id, "to_parse": files, "parsed": False,
                    "note": "Nothing was parsed yet. Ask the user to confirm, then call again with confirmed=True."}
        outcomes = self.evidence.parse_case.execute(domain, case_id, only_new)
        ok = sum(o.ok for o in outcomes)
        return {"domain": domain, "case_id": case_id,
                "summary": f"{ok} {PARSED} parsed, {len(outcomes) - ok} {FAILED} failed",
                "files": [self._outcome(o.file, o.ok, o.error, o.output_uri) for o in outcomes],
                "case_now": counts(self.evidence.queries.case(domain, case_id).files)}

    @reports_errors
    def download(self, domain: str, case_id: str, file: str) -> dict:
        """Copy one evidence file and its parse output (JSON, pictures, attachments) from the bucket to a
        folder on this machine, so the user can open or download it from Jupyter.

        Args:
            domain: the domain folder, for example "IAM".
            case_id: the case folder, for example "KC-0472".
            file: the file, as a name ("EV-07.pdf") or a full path ("IAM/KC-0472/EV-07.pdf").
        """
        path = file if "/" in file else f"{domain.strip('/')}/{case_id.strip('/')}/{file}"
        copied = self.evidence.download_evidence.execute(path)
        return {"file": path, "folder": str(copied[0].parent), "copied": [str(p) for p in copied]}

    def _case(self, case: CaseStatusData) -> dict:
        return {"domain": case.domain, "case_id": case.case_id, "summary": counts(case.files),
                "folder_link": folder_link(self.evidence.storage.uri(case.folder)),
                "files": [self._file(f) for f in case.files]}

    def _file(self, status: FileStatusData) -> dict:
        entry = {"icon": PARSED if status.parsed else NOT_PARSED, "file": status.file,
                 "parsed_at": status.parsed_at, "file_link": browser_link(status.file_uri)}
        if not status.parsed:
            return entry
        found_inside = {"kind": status.kind, "title": status.title, "files_inside": status.attachment_count,
                        "not_readable_inside": status.not_parsed_count}
        return entry | {k: v for k, v in found_inside.items() if v is not None} | self._output_links(
            status.file, status.output_uri)

    def _outcome(self, path: str, ok: bool, error: str, output_uri: str) -> dict:
        if not ok:
            return {"icon": FAILED, "file": path, "error": error}
        return {"icon": PARSED, "file": path} | self._output_links(path, output_uri)

    def _output_links(self, path: str, output_uri: str) -> dict:
        folder = self.evidence.storage.uri(output_folder(path))
        return {"json_link": browser_link(output_uri) or output_uri,
                "output_folder_link": folder_link(folder) or folder}
