from pathlib import Path

import frappe
from frappe.website.page_renderers.base_renderer import BaseRenderer
from werkzeug.wrappers import Response


class ManifestRenderer(BaseRenderer):
	def can_render(self):
		return self.path.strip("/") == "manifest.webmanifest"

	def render(self):
		manifest_path = Path(frappe.get_app_path("egid_core", "www", "manifest.webmanifest"))
		content = manifest_path.read_text(encoding="utf-8")
		return Response(content, status=200, mimetype="application/manifest+json")
