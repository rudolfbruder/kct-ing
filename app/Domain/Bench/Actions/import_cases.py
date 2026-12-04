"""ImportCases: create or update the cases of a seed file (path, JSON text or dict). Never deletes.

    kct.bench.import_cases.execute("docs/samples/bench_cases_SAMPLE.json")   [ImportOutcome]

The whole file is checked first, so a mistake in one case changes nothing.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Union

from app.Domain.Bench.Actions.create_case import CreateCase
from app.Domain.Bench.Actions.update_case import UpdateCase
from app.Domain.Bench.Data.case import CaseFile
from app.Domain.Bench.Data.import_outcome import ImportOutcome
from app.Domain.Bench.Queries.case_queries import CaseQueries


class ImportCases:
    def __init__(self, cases: CaseQueries, create: CreateCase, update: UpdateCase) -> None:
        self.cases = cases
        self.create = create
        self.update = update

    def execute(self, source: Union[str, Path, dict]) -> List[ImportOutcome]:
        if isinstance(source, dict):
            data = source
        elif isinstance(source, Path) or (isinstance(source, str) and not source.lstrip().startswith("{")):
            data = json.loads(Path(source).read_text(encoding="utf-8"))
        else:
            data = json.loads(source)
        file = CaseFile.model_validate(data)
        outcomes = []
        for given in file.cases:
            if not self.cases.exists(given.reference):
                self.create.execute(given)
                action = "created"
            elif self.cases.find(given.reference).as_input() == given:
                action = "unchanged"
            else:
                self.update.execute(given.reference, given)
                action = "updated"
            outcomes.append(ImportOutcome(reference=given.reference, action=action))
        return outcomes
