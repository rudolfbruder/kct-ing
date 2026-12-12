"""SpreadsheetEvidenceInputParser on the fake workbook (tests/factories/xlsx_factory.py)."""
from __future__ import annotations

import io
import json
import unittest
import zipfile

import openpyxl

from app.Domain.Evidence.Enums import AttachmentLocationKind, EvidenceKind, FieldControl
from app.Domain.Evidence.Exceptions import InvalidEvidenceError
from app.Domain.Evidence.Parsers.Spreadsheet.spreadsheet_evidence_input_parser import SpreadsheetEvidenceInputParser
from tests.factories import XlsxFactory
from tests.factories.ole import ole_file


def parse(data: bytes, name: str = "EV-12.xlsx", folder: str = ""):
    return SpreadsheetEvidenceInputParser().parse(data, name, folder=folder)


def workbook_bytes(fill) -> bytes:
    """A small workbook made with openpyxl, for the cases the fake workbook does not cover."""
    workbook = openpyxl.Workbook()
    fill(workbook)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


class SpreadsheetEvidenceInputParserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = XlsxFactory().make()
        cls.result = parse(cls.data)
        cls.document = cls.result.document

    def sheet(self, name: str):
        return self.document.sheet(name)

    def cell(self, sheet: str, ref: str):
        for block in self.sheet(sheet).blocks:
            for cell in getattr(block, "cells", []):
                if getattr(cell, "ref", None) == ref:
                    return cell
        self.fail(f"no cell {sheet}!{ref} in a grid")

    # --- Workbook and sheets ---

    def test_workbook_facts(self) -> None:
        d = self.document
        self.assertEqual((d.schema_, d.kind, d.file), ("kct.spreadsheet-structure/1", EvidenceKind.SPREADSHEET, "EV-12.xlsx"))
        self.assertEqual(d.title, "Access review KC-0472 (SAMPLE)")
        self.assertEqual([(s.name, s.index, s.state) for s in d.sheets],
                         [("Review", 1, "visible"), ("Users", 2, "visible"), ("Export", 3, "visible"),
                          ("Lookup", 4, "hidden")])

    def test_hidden_sheet_is_parsed_like_the_others(self) -> None:
        lookup = self.sheet("Lookup")
        self.assertEqual([c.text for c in lookup.blocks[0].cells], ["Result", "Effective", "Not effective"])

    def test_empty_sheet_has_no_blocks(self) -> None:
        document = parse(workbook_bytes(lambda wb: wb.create_sheet("Notes"))).document
        self.assertEqual([(s.name, s.used_range, s.blocks) for s in document.sheets],
                         [("Sheet", None, []), ("Notes", None, [])])

    # --- Cells ---

    def test_merged_value_next_to_its_label(self) -> None:
        self.assertEqual(self.cell("Review", "A3").text, "Control owner:")
        owner = self.cell("Review", "C3")
        self.assertEqual((owner.text, owner.merged), ("J. Novak", "C3:F3"))
        self.assertIn("C3:F3", self.sheet("Review").merged)

    def test_date_and_percent_as_shown_with_typed_values(self) -> None:
        date, percent = self.cell("Review", "C5"), self.cell("Review", "C6")
        self.assertEqual((date.text, date.value), ("31.03.2026", "2026-03-31"))
        self.assertEqual((percent.text, percent.value), ("25%", 0.25))
        self.assertIsNone(date.number_format)                  # understood, so not repeated

    def test_formula_with_its_saved_value(self) -> None:
        cell = self.cell("Review", "C10")
        self.assertEqual((cell.text, cell.value, cell.formula), ("1", 1, "=C9-7"))

    def test_formula_never_calculated_gives_a_warning(self) -> None:
        cell = self.cell("Review", "C15")
        self.assertEqual((cell.text, cell.value, cell.formula), ("", None, "=SUM(C9:C10)"))
        self.assertIn("Review: formulas never calculated, no saved value: C15", self.document.warnings)

    def test_red_cell_with_a_comment_and_a_link(self) -> None:
        result = self.cell("Review", "C11")
        self.assertEqual((result.text, result.fill), ("1 exception", "#FF0000"))
        self.assertEqual((result.comment.author, result.comment.text), ("M. Kral", "See the approval email."))
        self.assertEqual(self.cell("Review", "C12").link, "https://tickets.example.com/CHG-881")

    def test_style_fields_only_when_set(self) -> None:
        plain = self.cell("Review", "C4").model_dump(exclude_none=True)
        self.assertEqual(set(plain), {"ref", "text", "value"})

    # --- Headings, grids, tables ---

    def test_form_sections_are_headings_and_grids(self) -> None:
        kinds = [(b.type, getattr(b, "range", None) or getattr(b, "ref", None)) for b in self.sheet("Review").blocks
                 if b.type in ("heading", "grid")]
        self.assertEqual(kinds, [("heading", "A1"), ("grid", "A3:F6"), ("heading", "A8"), ("grid", "A9:C15"),
                                 ("grid", "A20:A20")])

    def test_excel_table_is_a_table_block(self) -> None:
        table = self.sheet("Users").blocks[0]
        self.assertEqual((table.type, table.name, table.range, table.row_count),
                         ("table", "Users", "A1:D6", 5))
        self.assertEqual(table.columns, ["User", "Role", "Status", "Disabled on"])
        self.assertEqual(table.rows[0].row, 2)
        self.assertIsNone(table.rows_file)

    def test_data_export_keeps_20_rows_and_writes_all_to_jsonl(self) -> None:
        table = self.sheet("Export").blocks[0]
        self.assertEqual((table.id, table.row_count, len(table.rows), table.rows_file),
                         ("s3.b1", 300, 20, "tables/s3.b1.jsonl"))
        lines = self.result.assets["tables/s3.b1.jsonl"].decode("utf-8").splitlines()
        self.assertEqual(len(lines), 300)
        self.assertEqual(json.loads(lines[0]), table.rows[0].model_dump())     # the same rows, in the same form
        self.assertEqual(json.loads(lines[-1])["row"], 301)                     # the last row of the sheet

    # --- Pictures, text boxes, controls ---

    def test_pasted_screenshot_at_full_size(self) -> None:
        screenshot = next(b for b in self.document.blocks("image") if b.width == 1920)
        self.assertEqual((screenshot.anchor, screenshot.height, screenshot.readable), ("B17", 1080, True))
        with zipfile.ZipFile(io.BytesIO(self.data)) as source:
            original = next(source.read(n) for n in source.namelist() if n.startswith("xl/media/image"))
        self.assertEqual(self.result.assets[screenshot.file], original)

    def test_emf_picture_is_kept_and_flagged(self) -> None:
        emf = next(b for b in self.document.blocks("image") if b.alt_text == "Org chart")
        self.assertEqual((emf.format, emf.readable, emf.anchor, emf.width), ("emf", False, "J2:K4", None))
        self.assertEqual(self.document.coverage.unreadable_images, 1)

    def test_picture_in_a_cell(self) -> None:
        in_cell = next(b for b in self.document.blocks("image") if b.in_cell)
        self.assertEqual((in_cell.anchor, in_cell.width, in_cell.height), ("E20", 400, 300))

    def test_text_box(self) -> None:
        box = self.document.blocks("textbox")[0]
        self.assertEqual((box.text, box.anchor), ("Approved by CISO\non 31.03.2026", "G10:I12"))

    def test_checkbox_and_dropdown(self) -> None:
        fields = {b.control: b for b in self.document.blocks("field")}
        checkbox, dropdown = fields[FieldControl.CHECKBOX], fields[FieldControl.DROPDOWN]
        self.assertEqual((checkbox.label, checkbox.checked, checkbox.ref), ("Review complete", True, "B14"))
        self.assertEqual((dropdown.label, dropdown.value, dropdown.ref), ("Effective?", "Effective", "C13"))

    def test_blocks_in_reading_order_with_ids(self) -> None:
        review = self.sheet("Review").blocks
        self.assertEqual([b.id for b in review], [f"s1.b{n}" for n in range(1, len(review) + 1)])
        self.assertEqual([b.type for b in review][:3], ["heading", "image", "grid"])

    # --- Embedded files and coverage ---

    def test_embedded_email_with_sheet_and_cells(self) -> None:
        found = self.result.found[0]
        self.assertEqual(found.name, "approval_SAMPLE.msg")
        self.assertEqual((found.location.kind, found.location.sheet, found.location.anchor),
                         (AttachmentLocationKind.SPREADSHEET_EMBEDDED, "Review", "H11:I13"))
        icon = next(b for b in self.document.blocks("image") if b.icon)
        self.assertEqual(icon.anchor, "H11:I13")

    def test_coverage_counts_everything(self) -> None:
        coverage = self.document.coverage
        self.assertEqual(coverage.captured, coverage.cells)
        self.assertEqual((coverage.images, coverage.in_cell_images, coverage.embedded_files, coverage.charts,
                          coverage.hidden_sheets), (3, 1, 1, 1, 1))
        self.assertEqual(coverage.not_understood, [])

    def test_assets_inside_a_folder(self) -> None:
        result = parse(self.data, folder="attachments/a1/")
        self.assertTrue(all(name.startswith("attachments/a1/") for name in result.assets))
        self.assertEqual(result.document.sheet("Export").blocks[0].rows_file, "attachments/a1/tables/s3.b1.jsonl")

    # --- Same file, same JSON; files that cannot be read ---

    def test_same_file_gives_the_same_json(self) -> None:
        self.assertEqual(parse(self.data).document.to_json(), self.document.to_json())

    def test_broken_and_encrypted_files_raise(self) -> None:
        with self.assertRaisesRegex(InvalidEvidenceError, "not a readable Excel workbook"):
            parse(b"not a zip")
        with self.assertRaisesRegex(InvalidEvidenceError, "protected with a password"):
            parse(ole_file({"EncryptedPackage": b"x", "EncryptionInfo": b"x"}))

    def test_macros_are_not_read_but_cells_are(self) -> None:
        source = zipfile.ZipFile(io.BytesIO(workbook_bytes(lambda wb: wb.active.cell(1, 1, "Owner"))))
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as target:
            for name in source.namelist():
                target.writestr(name, source.read(name))
            target.writestr("xl/vbaProject.bin", b"not real macros")
        document = parse(buffer.getvalue(), "EV-15.xlsm").document
        self.assertEqual(document.sheets[0].blocks[0].cells[0].text, "Owner")
        self.assertIn("The workbook has macros; they were not read", document.warnings)
        self.assertIn("macros (VBA) were not read", document.coverage.not_understood)


if __name__ == "__main__":
    unittest.main()
