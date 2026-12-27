"""Finds phone numbers, email addresses, links and postal addresses in a conversation, so they never pass between the client and the company.

It also catches the usual tricks: Arabic digits, separators between digits, digits written as words, and a number split over messages.
No filter catches everything. A person from EGID still reads every message before it reaches the other side.
"""
import re
import unicodedata

import frappe
from frappe import _

SPACE = r"[^\w+]{0,3}"
DIGITS = "صفر زيرو واحد واحده اتنين اثنين اثنان تلاته ثلاثه ثلاث اربعه اربع خمسه خمس سته ست سبعه سبع تمانيه ثمانيه تمنيه ثماني تسعه تسع zero one two three four five six seven eight nine"
WORDS = "(?:" + "|".join(sorted(DIGITS.split(), key=len, reverse=True)) + ")"


def _number(prefix, digits):
    return prefix + rf"(?:{SPACE}\d){{{digits}}}"


PHONE = re.compile("|".join((
    _number(r"(?:\+|(?<!\d)00)" + SPACE + r"[1-9]", "7,13"),
    _number(rf"(?<!\d)(?:2{SPACE})?0{SPACE}1{SPACE}[0125]", "8"),
    _number(rf"(?<!\d)0{SPACE}[2-9]", "7,8") + r"(?!\d)",
    r"(?<!\d)(?:20)?1[0125](?!0{8})\d{8}(?!\d)",
    rf"(?<!\w){WORDS}(?:\W+(?:و\s*)?{WORDS}){{6,}}(?!\w)",
)), re.I)
DATE = re.compile(r"(?<!\d)(?:\d{1,2}\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*(?:19|20)\d\d|(?:19|20)\d\d\s*[/.\-]\s*\d{1,2}\s*[/.\-]\s*\d{1,2})(?!\d)")
EMAIL = re.compile(r"[\w.+\-]+\s*(?:@|\(at\)|\[at\])\s*[\w\-]+\s*(?:\.|\(dot\)|\[dot\])\s*\w{2,}|(?<!\w)(?:gmail|hotmail|yahoo|outlook|icloud|جيميل|هوتميل|ياهو)(?!\w)", re.I)
LINK = re.compile(r"(?:https?|ftp)\s*:\s*/\s*/|(?<!\w)www\s*\.|(?<![\w@])[\w\-]+\.(?:com|net|org|eg|io|me|co|info|app|site|shop|store|biz|online|link|ly|gl)(?![\w])"
                  r"|(?<![\w.])@[a-z_][\w.]{2,}", re.I)
ADDRESS = re.compile(
    r"(?<!\w)(?:شارع|ش\s*[./])\s*\w{2,}|(?<!\w)(?:عماره|شقه|عقار|فيلا)\s*(?:رقم)?\s*\d+|(?<!\w)صندوق\s+بريد"
    r"|(?<!\w)(?:عنواني|عنواننا|عنوان\s+(?:الشركه|المكتب|المصنع|البيت|المقر)|العنوان\s*(?::|هو))"
    r"|(?<!\w)\d+\s+(?:[a-z]+\s+){1,3}(?:street|st|road|rd|avenue|ave)(?!\w)|(?<!\w)p\.?\s?o\.?\s?box|(?<!\w)(?:my|our)\s+address"
    r"|(?<!\d)\d{1,2}\.\d{4,}\s*[,،\s]\s*\d{1,3}\.\d{4,}", re.I)
KINDS = (("Phone Number", PHONE), ("Email Address", EMAIL), ("Link", LINK), ("Address", ADDRESS))


def _plain(text):
    """One form for the same text: ordinary digits and letters, no hidden characters, no Arabic marks."""
    text = unicodedata.normalize("NFKC", str(text or ""))
    text = "".join(char for char in text if unicodedata.category(char) not in ("Cf", "Mn") and char != "ـ")
    text = "".join(str(unicodedata.digit(char)) if char.isdigit() else char for char in text)
    return re.sub("[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")


def find_contacts(text, earlier=()):
    """Kinds of contact details in a text. Earlier messages of the same sender show a phone number sent in parts."""
    plain = _plain(text)
    numbers = DATE.sub(" date ", plain)
    found = [kind for kind, pattern in KINDS if pattern.search(numbers if kind == "Phone Number" else plain)]
    if "Phone Number" not in found and earlier and re.search(r"\d", plain):
        parts = [_plain(part).strip() for part in (*earlier, text)]
        # Only bare fragments join, so two ordinary sentences with quantities never make a number.
        if all(re.fullmatch(r"[\d\W]+", part) for part in parts[-2:]) and PHONE.search(DATE.sub(" date ", " ".join(parts[-3:]))):
            found.insert(0, "Phone Number")
    return found


def _names(found):
    return ("، " if (frappe.local.lang or "").startswith("ar") else ", ").join(_(kind) for kind in found)


def refuse_contacts(text, hidden=()):
    """For staff text that goes to the other side: no contact details, and none of the names that stay hidden."""
    found = find_contacts(text)
    if found:
        frappe.throw(_("Remove the contact details first: {0}").format(_names(found)))
    plain = " ".join(_plain(text).casefold().split())
    if any(name in plain for name in (" ".join(_plain(name).casefold().split()) for name in hidden) if len(name) > 3):
        frappe.throw(_("This text names the other side or shows their details. Remove that first."))


def blocked_answer(found):
    """What the sender sees. The words are the same for the client and the company."""
    return {"blocked": found, "message": _("Your message was not delivered. It contains: {0}. Phone numbers, emails, links and addresses are not allowed in the conversation. EGID was notified.").format(_names(found))}
