"""Read CSV and standard XLSX worksheets for vocabulary import."""
import base64
import csv
import io
import posixpath
import re
import zipfile
import xml.etree.ElementTree as ET

MAX_FILE = 5 * 1024 * 1024
MAX_ROWS = 5000
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def xlsx_rows(content):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 32 * 1024 * 1024:
            raise ValueError("Excel 解压后文件过大")
        def xml(name):
            return ET.fromstring(archive.read(name))
        workbook = xml("xl/workbook.xml")
        sheet = workbook.find("m:sheets/m:sheet", NS)
        if sheet is None:
            raise ValueError("Excel 没有工作表")
        relationships = xml("xl/_rels/workbook.xml.rels")
        target = next((r.get("Target") for r in relationships if r.get("Id") == sheet.get(REL)), None)
        if not target:
            raise ValueError("无法读取工作表")
        name = posixpath.normpath(target.lstrip("/") if target.startswith("/") else "xl/" + target)
        if not name.startswith("xl/"):
            raise ValueError("工作表路径无效")
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            for item in xml("xl/sharedStrings.xml").findall("m:si", NS):
                shared.append("".join(t.text or "" for t in item.findall(".//m:t", NS)))
        for row in xml(name).findall("m:sheetData/m:row", NS):
            values = {}
            for cell in row.findall("m:c", NS):
                ref = re.match(r"([A-Z]+)", cell.get("r", ""))
                if not ref:
                    continue
                column = 0
                for letter in ref.group(1):
                    column = column * 26 + ord(letter) - 64
                if column > 100:
                    raise ValueError("表格列数过多")
                value = cell.findtext("m:v", default="", namespaces=NS)
                if cell.get("t") == "s":
                    value = shared[int(value)]
                elif cell.get("t") == "inlineStr":
                    value = "".join(t.text or "" for t in cell.findall(".//m:t", NS))
                values[column - 1] = value
            if values:
                yield int(row.get("r", "0")), [values.get(i, "") for i in range(max(values) + 1)]


def read_import(filename, encoded):
    if not isinstance(encoded, str) or len(encoded) > (MAX_FILE + 2) // 3 * 4:
        raise ValueError("文件不能超过 5 MB")
    try:
        content = base64.b64decode(encoded, validate=True)
        if len(content) > MAX_FILE:
            raise ValueError("文件不能超过 5 MB")
        if filename.lower().endswith(".csv"):
            text = content.decode("utf-8-sig")
            rows = enumerate(csv.reader(io.StringIO(text)), 1)
        elif filename.lower().endswith(".xlsx"):
            rows = xlsx_rows(content)
        else:
            raise ValueError("请选择 CSV 或 XLSX 文件")
        aliases = {
            "word": {"word", "英文", "英文单词", "英文单词或句子", "词句", "单词", "句子", "english", "text"},
            "ipa": {"ipa", "音标", "phonetic"},
            "meaning": {"meaning", "中文", "中文解释", "释义", "translation"},
            "grade": {"grade", "年级"},
            "unit": {"unit", "单元", "单元名称"},
        }
        header = None
        records = []
        errors = []
        for number, cells in rows:
            if not any(str(v).strip() for v in cells):
                continue
            if header is None:
                header = {}
                for i, value in enumerate(cells):
                    for key, names in aliases.items():
                        if str(value).strip().lower() in names:
                            header[key] = i
                if "word" not in header or "ipa" not in header:
                    raise ValueError("表头必须包含 word 和 ipa（或英文单词、音标）")
                continue
            if len(records) + len(errors) >= MAX_ROWS:
                raise ValueError("一次最多导入 5000 行")
            record = {key: str(cells[i]).strip() if i < len(cells) else "" for key, i in header.items()}
            if not record.get("word") or not record.get("ipa"):
                errors.append(f"第 {number} 行缺少英文或音标")
            else:
                if record.get("grade"):
                    grades = {"一": "1", "二": "2", "三": "3", "四": "4", "五": "5", "六": "6",
                              "七": "7", "八": "8", "九": "9", "十": "10", "十一": "11", "十二": "12"}
                    value = record["grade"].removesuffix("年级").strip()
                    record["grade"] = grades.get(value, value)
                records.append((number, record))
        if header is None or not records and not errors:
            raise ValueError("表格没有数据")
        return records, errors
    except (UnicodeError, zipfile.BadZipFile, ET.ParseError, KeyError, IndexError, csv.Error, OverflowError) as error:
        raise ValueError("文件格式错误，请使用 UTF-8 CSV 或有效 XLSX") from error
