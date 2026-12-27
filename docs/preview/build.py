"""Copy the project stages to stages.json, so the static preview shows the same list as the server.

Run: python3 docs/preview/build.py          (add --check to only compare)
"""
import ast
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "frappe_app/egid_core/api/v1/rc7_content.py"


def stages():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    parts = [node for node in tree.body
             if isinstance(node, ast.Assign) and node.targets[0].id in ("PROJECT_STAGES", "STAGE_DETAILS_EN")
             or isinstance(node, ast.FunctionDef) and node.name == "interface_stages"]
    scope = {}
    exec(compile(ast.Module(parts, []), str(SOURCE), "exec"), scope)
    return json.dumps(scope["interface_stages"](), ensure_ascii=False, indent=1) + "\n"


target = HERE / "stages.json"
if "--check" in sys.argv:
    if target.read_text(encoding="utf-8") != stages():
        sys.exit("docs/preview/stages.json is old. Run: python3 docs/preview/build.py")
else:
    target.write_text(stages(), encoding="utf-8")
