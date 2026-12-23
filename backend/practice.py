"""Word storage and independent practice logic."""
import re
import secrets
import threading
from pathlib import Path

from .storage import WordStore


def normalize_text(text):
    """Normalize typography and spacing for case-insensitive answers."""
    text = text.translate(str.maketrans({"’": "'", "‘": "'", "–": "-", "“": '"', "”": '"'}))
    text = " ".join(text.split())
    return re.sub(r"\s+([,.!?])", r"\1", text).casefold().rstrip(".!?").strip()


def validate_entry(word, ipa, meaning=""):
    word = " ".join(word.strip().translate(str.maketrans({"’": "'", "‘": "'", "–": "-"})).split())
    ipa = ipa.strip()
    token = r"[A-Za-z]+(?:['-][A-Za-z]+)*"
    if len(word) > 300 or not re.fullmatch(rf"{token}(?:[,!.?]? {token})*[,!.?]?", word):
        raise ValueError("请输入有效的英文单词或句子，最多 300 个字符")
    if not ipa or len(ipa) > 600:
        raise ValueError("请输入有效的音标")
    if len(meaning) > 200:
        raise ValueError("中文解释最多 200 字")
    return word, ipa


def validate_group(grade=None, unit=""):
    if grade in ("", None):
        grade = None
    else:
        try:
            grade = int(grade)
        except (ValueError, TypeError):
            raise ValueError("年级应为 1 至 12") from None
        if not 1 <= grade <= 12:
            raise ValueError("年级应为 1 至 12")
    if not isinstance(unit, str) or len(unit.strip()) > 80:
        raise ValueError("单元名称最多 80 字")
    return grade, unit.strip()


class Practice:
    def __init__(self, words_path=None, db_path=None):
        legacy = Path(words_path or Path(__file__).parent / "data" / "words.json")
        database = Path(db_path) if db_path else legacy.with_suffix(".sqlite3")
        self.store = WordStore(database, legacy, normalize_text)
        self.questions = {}
        self.lock = threading.RLock()

    def groups(self):
        return self.store.groups()

    def next_question(self, grade=None, unit=None, mode="ipa", previous=None):
        if mode not in ("ipa", "chinese_word", "translation"):
            raise ValueError("练习模式无效")
        if grade != "none" and grade is not None:
            grade, _ = validate_group(grade)
        if unit is not None:
            _, unit = validate_group(None, unit)
        with self.lock:
            last = self.questions.get(previous, {}).get("word") if isinstance(previous, str) else None
            entry = self.store.random_word(grade, unit, mode, last)
            if entry is None:
                raise ValueError("当前范围和模式没有可用词句，请调整设置或补充词库")
            question_id = secrets.token_urlsafe(16)
            if len(self.questions) >= 10000:
                self.questions.pop(next(iter(self.questions)))
            self.questions[question_id] = entry
            prompt = entry["ipa"] if mode == "ipa" else entry["meaning"]
            from .audio import ipa_variants
            return {"id": question_id, "prompt": prompt, "mode": mode,
                    "has_image": bool(entry.get("image")),
                    **({"ipa": entry["ipa"], "variants": ipa_variants(entry["ipa"])} if mode == "ipa" else {})}

    def hints(self, question_id):
        with self.lock:
            entry = self.questions[question_id]
            return {"meaning": entry.get("meaning", ""), "image": entry.get("image", "")}

    def check(self, question_id, answer):
        with self.lock:
            return normalize_text(answer) == normalize_text(self.questions[question_id]["word"])

    def pronunciation(self, question_id):
        with self.lock:
            return self.questions[question_id]["word"]

    def pronunciations(self, question_id):
        from .audio import ipa_variants
        with self.lock:
            return ipa_variants(self.questions[question_id]["ipa"])

    def list_words(self):
        return self.store.list_words()

    def save_word(self, word, ipa, original=None, meaning="", image=None, grade=None, unit=""):
        word, ipa = validate_entry(word, ipa, meaning)
        grade, unit = validate_group(grade, unit)
        with self.lock:
            words = self.list_words()
            if original is not None and not any(w["word"] == original for w in words):
                raise ValueError("原单词不存在")
            if any(normalize_text(w["word"]) == normalize_text(word) and w["word"] != original for w in words):
                raise ValueError("该内容已存在")
            previous = next((w for w in words if w["word"] == original), {})
            entry = {"word": word, "ipa": ipa, "meaning": meaning.strip(), "grade": grade, "unit": unit,
                     "image": previous.get("image", "") if image is None else image}
            self.store.save(entry, original)

    def import_words(self, records, preview=False):
        with self.lock:
            words = self.list_words()
            seen = {normalize_text(w["word"]) for w in words}
            added = 0
            skipped = 0
            errors = []
            for row, record in records:
                try:
                    word, ipa = validate_entry(record["word"], record["ipa"], record.get("meaning", ""))
                    grade, unit = validate_group(record.get("grade"), record.get("unit", ""))
                except ValueError as error:
                    errors.append(f"第 {row} 行：{error}")
                    continue
                key = normalize_text(word)
                if key in seen:
                    skipped += 1
                    continue
                seen.add(key)
                words.append({"word": word, "ipa": ipa, "meaning": record.get("meaning", "").strip(),
                              "grade": grade, "unit": unit})
                added += 1
            if errors:
                return {"added": 0, "skipped": 0, "errors": errors[:50]}
            if added and not preview:
                self.store.add_many(words[-added:])
            return {"added": added, "skipped": skipped, "errors": []}

    def delete_word(self, word):
        with self.lock:
            self.store.delete(word)
