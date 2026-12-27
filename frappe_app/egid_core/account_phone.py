"""One written form for every phone, so sign-in and recovery find the same account."""
import re

DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def normalize_phone(value):
    """Egyptian mobiles become 01xxxxxxxxx; other countries keep +code. Returns None when it is not a phone."""
    text = re.sub(r"[\s().-]", "", str(value or "").translate(DIGITS))
    text = re.sub(r"^00", "+", text)
    local = re.fullmatch(r"(?:\+?20)?0?(1[0125]\d{8})", text)
    if local:
        return "0" + local[1]
    return text if re.fullmatch(r"\+[1-9]\d{7,14}", text) else None


def normalize_user_phone(doc, _method=None):
    """Keep a customer's sign-in phone in the one form. Staff and unusual numbers stay as written."""
    if doc.user_type == "Website User" and doc.mobile_no:
        doc.mobile_no = normalize_phone(doc.mobile_no) or doc.mobile_no
