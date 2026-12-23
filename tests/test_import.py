import base64
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from backend.importer import read_import
from backend.practice import Practice


class ImportTests(unittest.TestCase):
    def test_csv_preview_and_duplicates(self):
        data = "word,ipa,meaning\napple,/æpəl/,苹果\nI like apples.,/aɪ laɪk æpəlz/,我喜欢苹果\napple,/æpəl/,苹果\n"
        encoded = base64.b64encode(data.encode("utf-8-sig")).decode()
        records, errors = read_import("words.csv", encoded)
        self.assertFalse(errors)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.json"
            path.write_text("[]")
            practice = Practice(path)
            self.assertEqual(practice.import_words(records, preview=True)["added"], 2)
            self.assertEqual(practice.list_words(), [])
            result = practice.import_words(records)
            self.assertEqual((result["added"], result["skipped"]), (2, 1))

    def test_invalid_batch_does_not_write(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "words.json"
            path.write_text("[]")
            practice = Practice(path)
            result = practice.import_words([(2, {"word": "cat", "ipa": "/kæt/"}),
                                            (3, {"word": "中文", "ipa": "/x/"})])
            self.assertTrue(result["errors"])
            self.assertEqual(practice.list_words(), [])

    def test_xlsx_inline_strings(self):
        ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("xl/workbook.xml", f'<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets></workbook>')
            archive.writestr("xl/_rels/workbook.xml.rels", '<Relationships><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
            archive.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>word</t></is></c><c r="B1" t="inlineStr"><is><t>ipa</t></is></c></row><row r="2"><c r="A2" t="inlineStr"><is><t>cat</t></is></c><c r="B2" t="inlineStr"><is><t>/kæt/</t></is></c></row></sheetData></worksheet>')
        records, errors = read_import("words.xlsx", base64.b64encode(buffer.getvalue()).decode())
        self.assertFalse(errors)
        self.assertEqual(records[0][1]["word"], "cat")
