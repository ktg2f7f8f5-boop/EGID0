import ast
import csv
import json
import re
from pathlib import Path

import frappe
from frappe.tests.utils import FrappeTestCase

APP = Path(frappe.get_app_path("egid_core"))
ARABIC = re.compile(r"[\u0621-\u064a]")
LATIN = re.compile(r"[A-Za-z]{2}")
UNTRANSLATED = {"EGP", "USD", "EUR", "EGID", "ar", "en"}


def _table(language):
    with open(APP / "translations" / f"{language}.csv", newline="", encoding="utf-8") as source:
        return {row[0].replace("\\n", "\n"): row[1] for row in csv.reader(source)}


class TestTranslations(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.arabic, cls.english = _table("ar"), _table("en")

    def _missing(self, text):
        text = text.strip()
        if ARABIC.search(text):
            return text not in self.english
        return bool(LATIN.search(text)) and text not in self.arabic and text not in UNTRANSLATED

    def test_every_doctype_label_and_option_has_arabic(self):
        missing = set()
        for path in APP.glob("**/doctype/*/*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("doctype") != "DocType":
                continue
            texts = [data["name"]]
            for field in data["fields"]:
                texts += [field.get("label"), field.get("description")]
                if field["fieldtype"] == "Select" and field["fieldname"] != "naming_series":
                    texts += (field.get("options") or "").split("\n")
            missing |= {text for text in filter(None, texts) if self._missing(text)}
        self.assertFalse(missing)

    def test_every_server_message_has_both_languages(self):
        missing, unmarked = set(), []
        for path in APP.rglob("*.py"):
            if "tests" in path.parts:
                continue
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not isinstance(node, ast.Call) or not node.args:
                    continue
                first = node.args[0]
                if getattr(node.func, "id", "") == "_" and isinstance(first, ast.Constant):
                    if self._missing(first.value):
                        missing.add(first.value)
                elif getattr(node.func, "attr", "") == "throw" and isinstance(first, ast.Constant | ast.JoinedStr):
                    unmarked.append(f"{path.name}:{node.lineno}")
        self.assertFalse(missing)
        self.assertFalse(unmarked)

    def test_placeholders_survive_translation(self):
        marks = re.compile(r"\{\d\}|%\(\w+\)s")
        for table in (self.arabic, self.english):
            for source, target in table.items():
                self.assertEqual(sorted(marks.findall(source)), sorted(marks.findall(target)), source)

    def test_messages_follow_the_visitor_language(self):
        self.assertEqual(frappe._("The uploaded file is empty.", "ar"), "الملف المرفوع فارغ.")
        self.assertEqual(frappe._("يلزم تسجيل الدخول.", "en"), "You must sign in.")
