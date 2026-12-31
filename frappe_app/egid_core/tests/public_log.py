"""The log of the test web server, as far as everybody may read it: when it failed, which requests went wrong, and the kind and place of each error in our own code.
No query, no message, no value. Whoever needs more runs the step on an own machine.

python3 public_log.py /tmp/egid-web.log
"""
import re
import sys

REQUEST = re.compile(r'"([A-Z]+) (/[^\s?"]*)[^"]*" (\d{3})')
PLACE = re.compile(r'File "[^"]*?/apps/((?:egid_core|frappe|erpnext|crm)/[\w/]+\.py)", line (\d+), in ([\w<>]+)')
ERROR = re.compile(r"^((?:[A-Za-z_]\w*\.)*[A-Z]\w*(?:Error|Exception|Exit|Interrupt|NotFound|Refused|Expired))\b")
NUMBERED = re.compile(r"[0-9a-f]{8,}|[^/\s]*(?:@|%)[^/\s]*")  # a key, an address or a name in the path


def shown(lines):
    for line in lines:
        if found := REQUEST.search(line):
            if found[3] >= "500":
                yield f"{found[3]} {found[1]} {NUMBERED.sub('…', found[2])}"
        elif found := PLACE.search(line):
            yield f"    {found[1]}:{found[2]} {found[3]}"
        elif found := ERROR.match(line.strip()):
            yield found[1]


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8", errors="replace") as file:
        last = list(shown(file))[-200:]
    print("\n".join(last) or "The web server wrote no error.")
