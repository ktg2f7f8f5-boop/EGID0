import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from egid_core.api.v1 import projects
from egid_core.egid_projects.project_paths import EXCLUDED_STAGES, PATHS

STOP = {
    "cause": "Waiting for Client", "reason": "Internal: the client has not sent the plan.",
    "responsible_party": "Client", "required_action": "Send the approved plan.",
}


class TestProjectFlow(FrappeTestCase):
    def setUp(self):
        self.addCleanup(frappe.set_user, "Administrator")
        frappe.set_user("Administrator")
        self.manager = self._user("EGID Project Manager")
        self.verifier = self._user("EGID Verification Officer")
        self.client = self._user("EGID Client", "Website User")
        frappe.set_user(self.manager)

    def _user(self, role, user_type="System User"):
        user = frappe.get_doc({
            "doctype": "User", "email": f"flow-{frappe.generate_hash(length=10)}@example.test", "first_name": "Flow", "enabled": 1,
            "user_type": user_type, "send_welcome_email": 0, "roles": [{"role": role}],
        })
        user.flags.ignore_permissions = True
        # Frappe limits how many users one hour may create.
        with self.set_user("Administrator"):
            frappe.flags.in_import, before = True, frappe.flags.in_import
            try:
                user.insert()
            finally:
                frappe.flags.in_import = before
        return user.name

    def _project(self, project_type="Trading and Distribution", **values):
        return projects.create_egid_project(
            project_title=f"Demo {frappe.generate_hash(length=6)}", project_type=project_type,
            client_name="Demo client", client_email="demo@example.test", **values)["name"]

    def _steps(self, project):
        return {row.step_code: row for row in frappe.get_doc("EGID Project", project).milestones}

    def _move(self, project, code, status, **values):
        return projects.update_egid_project_milestone(
            project=project, milestone=self._steps(project)[code].name, status=status, **values)

    def _finish(self, project, code):
        frappe.set_user(self.manager)
        self._move(project, code, "In Progress")
        frappe.set_user(self.verifier)
        self._move(project, code, "Completed")
        frappe.set_user(self.manager)

    def _activate(self, project):
        projects.transition_egid_project(project=project, project_status="Under Review")
        projects.transition_egid_project(project=project, project_status="Active")

    def _refused(self, message, call, *args, **kwargs):
        frappe.clear_messages()
        with self.assertRaisesRegex((frappe.ValidationError, frappe.PermissionError), message):
            call(*args, **kwargs)

    def test_paths_use_known_types_and_stages(self):
        types = set(frappe.get_meta("EGID Project").get_field("project_type").options.split("\n"))
        self.assertLessEqual(set(PATHS), types)
        for project_type, steps in PATHS.items():
            order = [projects.STAGE_ORDER.index(stage) for _ar, _en, stage in steps]
            self.assertEqual(order, sorted(order), project_type)
            self.assertFalse({stage for _ar, _en, stage in steps} & EXCLUDED_STAGES.get(project_type, set()))
        self.assertEqual([len(PATHS[name]) for name in (
            "New Industrial Establishment", "Factory Acquisition", "Industrial Expansion",
            "Contract Manufacturing", "Trading and Distribution")], [15, 13, 10, 12, 11])

    def test_path_is_applied_once_and_in_order(self):
        project = self._project()
        self.assertEqual(projects.apply_egid_project_path(project)["steps"], 11)
        self._refused("already has steps", projects.apply_egid_project_path, project)
        self._refused("no ready path", projects.apply_egid_project_path, self._project("Other"))
        self._refused("S02 cannot start before", self._move, project, "S02", "In Progress")
        self._finish(project, "S01")
        self._move(project, "S02", "In Progress")
        self._refused("not part of the path", projects.transition_egid_project, project, project_stage="Licensing")
        self._refused("Complete or defer the earlier steps", projects.transition_egid_project, project, project_stage="Feasibility")

    def test_only_a_manager_applies_a_path(self):
        project = self._project()
        for user in (self.verifier, self.client):
            frappe.set_user(user)
            with self.assertRaises(frappe.PermissionError):
                projects.apply_egid_project_path(project)

    def test_dependencies_need_a_reason_and_cannot_loop(self):
        project = self._project()
        projects.apply_egid_project_path(project)
        steps = self._steps(project)

        def change(code, depends_on, **values):
            return projects.update_egid_project_milestone(
                project=project, milestone=steps[code].name, depends_on=depends_on, **values)

        self._refused("reason for changing", change, "S03", "S01")
        self._refused("wait for each other", change, "S01", "S11", milestone_note="Loop")
        self._refused("does not exist", change, "S03", "S99", milestone_note="Unknown")
        change("S03", "S01", milestone_note="Can run beside the supplier search")
        self._finish(project, "S01")
        self._move(project, "S03", "In Progress")
        doc = frappe.get_doc("EGID Project", project)
        doc.milestones[4].depends_on = ""
        self._refused("only through the project action", doc.save)
        doc = frappe.get_doc("EGID Project", project)
        doc.append("milestones", {"milestone_title": "Skipped approval", "lifecycle_stage": "Operation",
                                  "status": "Completed", "completed_on": today()})
        self._refused("starts as Not Started", doc.save)
        doc = frappe.get_doc("EGID Project", project)
        doc.milestones = [row for row in doc.milestones if row.step_code != "S03"]
        self._refused("cannot be removed|does not exist", doc.save)

    def test_a_step_stops_only_with_a_full_record(self):
        project = self._project(prerequisite_project=None)
        projects.apply_egid_project_path(project)
        self._move(project, "S01", "In Progress")
        self._refused("To stop work", self._move, project, "S01", "Blocked")
        self._refused("To stop work", self._move, project, "S01", "Blocked", stop={**STOP, "review_date": ""})
        self._refused("in the past", self._move, project, "S01", "Blocked", stop={**STOP, "review_date": add_days(today(), -1)})
        self._move(project, "S01", "Blocked", stop=frappe.as_json({**STOP, "review_date": add_days(today(), 3)}))
        doc = frappe.get_doc("EGID Project", project)
        self.assertEqual((doc.open_stops, str(doc.stop_review_date)), (1, add_days(today(), 3)))
        self.assertEqual(doc.stop_reasons[0].started_by, self.manager)
        doc.stop_reasons = []
        self._refused("Stop records change only", doc.save)
        self._refused("how the stop was resolved", self._move, project, "S01", "In Progress")
        self._move(project, "S01", "In Progress", milestone_note="The plan arrived.")
        doc = frappe.get_doc("EGID Project", project)
        self.assertEqual((doc.open_stops, doc.stop_review_date, len(doc.stop_reasons)), (0, None, 1))
        self.assertEqual(doc.stop_reasons[0].resume_note, "The plan arrived.")

    def test_project_on_hold_records_the_reason_and_freezes_its_steps(self):
        project = self._project()
        projects.apply_egid_project_path(project)
        self._activate(project)
        self._refused("To stop work", projects.transition_egid_project, project, project_status="On Hold", note="Stopped")
        projects.transition_egid_project(project, project_status="On Hold", stop={**STOP, "review_date": today()})
        self._refused("on hold", self._move, project, "S01", "In Progress")
        self._refused("how the stop was resolved", projects.transition_egid_project, project, project_status="Active")
        projects.transition_egid_project(project, project_status="Active", note="Resumed")
        self._move(project, "S01", "In Progress")

    def test_client_sees_the_stop_without_internal_notes(self):
        project = self._project()
        frappe.db.set_value("EGID Project", project, "client_user", self.client)
        projects.apply_egid_project_path(project)
        self._activate(project)
        self._move(project, "S01", "In Progress")
        self._move(project, "S01", "Blocked", stop={**STOP, "review_date": today()})
        projects.transition_egid_project(project, project_status="On Hold", stop={
            **STOP, "responsible_party": "EGID", "required_action": "Internal approval", "review_date": today()})
        frappe.set_user(self.client)
        overview = projects.get_my_egid_portal_overview()
        stops = overview["projects"][0]["stops"]
        self.assertEqual([stop["required_action"] for stop in stops], ["Send the approved plan.", None])
        self.assertNotIn("Internal", frappe.as_json(overview))

    def test_sub_projects_and_prerequisites(self):
        main = self._project()
        first = self._project(parent_project=main)
        second = self._project(parent_project=main, prerequisite_project=first)
        projects.transition_egid_project(second, project_status="Under Review")
        self._refused("waits for project", projects.transition_egid_project, second, project_status="Active")
        doc = frappe.get_doc("EGID Project", second)
        doc.prerequisite_project = None
        self._refused("Record the reason", doc.save)
        doc = frappe.get_doc("EGID Project", first)
        doc.prerequisite_project = second
        self._refused("linked to itself", doc.save)
        doc = frappe.get_doc("EGID Project", first)
        doc.prerequisite_project = main
        self._refused("its own main project", doc.save)
        self._activate(main)
        for project in (main, first):
            frappe.db.set_value("EGID Project", project, "actual_completion_date", today())
        frappe.set_user(self.verifier)
        self._refused("Finish the sub-projects", projects.transition_egid_project, main, project_status="Completed")
        frappe.set_user(self.manager)
        self._activate(first)
        frappe.set_user(self.verifier)
        projects.transition_egid_project(first, project_status="Completed")
        frappe.set_user(self.manager)
        projects.transition_egid_project(second, project_status="Active")

    def test_sub_project_stays_with_the_client_of_its_main_project(self):
        main = self._project()
        frappe.db.set_value("EGID Project", main, "client_user", self.client)
        child = self._project(parent_project=main)
        self.assertEqual(frappe.db.get_value("EGID Project", child, "client_user"), self.client)
        other = frappe.get_doc("EGID Project", self._project())
        other.parent_project = main
        self._refused("same client account", other.save)

    def test_a_public_file_cannot_support_a_responsibility(self):
        for private in (0, 1):
            file_url = f"/{'private/' if private else ''}files/{frappe.generate_hash(length=8)}.pdf"
            row = frappe.new_doc("File")
            row.update({"file_name": file_url.rsplit("/", 1)[1], "file_url": file_url, "is_private": private})
            row.name = frappe.generate_hash(length=10)
            row.db_insert()
            doc = frappe.get_doc({"doctype": "EGID Project", "project_title": "Demo", "project_type": "Other", "client_name": "Demo",
                                  "responsibilities": [{"service_area": "Licensing & Approvals", "responsibility": "Deferred / Not Required",
                                                        "requirement_status": "Deferred", "supporting_document": file_url}]})
            if private:
                doc.insert()
            else:
                self.assertRaisesRegex(frappe.ValidationError, "private files", doc.insert)

    def test_a_late_step_needs_a_reason_and_costs_stay_internal(self):
        project = self._project()
        projects.apply_egid_project_path(project)
        doc = frappe.get_doc("EGID Project", project)
        doc.client_user = self.client
        doc.milestones[0].update({"planned_start": add_days(today(), -9), "target_date": add_days(today(), -2), "planned_cost": 1000, "actual_cost": 1200})
        doc.save()
        doc.milestones[1].update({"planned_start": today(), "target_date": add_days(today(), -1)})
        self._refused("cannot end before it starts", doc.save)
        self._move(project, "S01", "In Progress")
        self.assertEqual(str(self._steps(project)["S01"].started_on), today())
        frappe.set_user(self.verifier)
        self._refused("ended after its date", self._move, project, "S01", "Completed")
        self._move(project, "S01", "Completed", delay_reason="The survey was late")
        frappe.set_user(self.manager)
        doc.reload()
        doc.milestones[1].target_date = add_days(today(), 5)
        doc.save()
        doc.milestones[1].target_date = add_days(today(), 9)
        self._refused("new delay reason", doc.save)
        doc.reload()
        doc.milestones[1].update({"target_date": add_days(today(), 9), "delay_reason": "Waiting for the supplier"})
        doc.save()

        def seen():
            with self.set_user(self.client):
                return next(row for row in projects.get_my_egid_portal_overview()["projects"] if row.name == project).milestones
        first = seen()[0]
        self.assertEqual((first.delay_reason, "planned_cost" in first, "actual_cost" in first), ("The survey was late", False, False))
        doc.reload()
        doc.show_costs_to_client = 1
        doc.save()
        self.assertEqual((seen()[0].planned_cost, seen()[0].actual_cost), (1000, 1200))

    def test_the_manager_is_reminded_once_about_a_late_step(self):
        from egid_core.reminders import late_steps

        project = self._project(project_manager=self.manager)
        projects.apply_egid_project_path(project)
        self._activate(project)
        doc = frappe.get_doc("EGID Project", project)
        doc.milestones[0].target_date = add_days(today(), -1)
        doc.save()
        for _attempt in range(2):
            late_steps()
        told = frappe.get_all("Notification Log", {"document_name": project, "for_user": self.manager}, pluck="title")
        self.assertEqual(len([title for title in told if "S01" in title]), 1)
