"""Controlled EGID client onboarding. Public applications never create users or grant roles."""
import frappe

CONSENT = "أوافق على استخدام بيانات التواصل لمراجعة طلب التسجيل والرد عليه وفق سياسة الخصوصية وقانون حماية البيانات رقم 151 لسنة 2020."
POLICY_VERSION = "2026-12-12"
REVIEW_ROLES = {"System Manager", "EGID Verification Officer"}


def _require_reviewer():
    if frappe.session.user == "Guest" or not set(frappe.get_roles()).intersection(REVIEW_ROLES):
        frappe.throw("يلزم مسؤول تحقق مخوّل لتنفيذ هذا الإجراء.", frappe.PermissionError)


@frappe.whitelist(methods=["POST"], allow_guest=True)
def submit_client_onboarding(applicant_name, email=None, phone=None, company_name=None,
                             preferred_channel="Phone", privacy_consent=0):
    if str(privacy_consent).lower() not in ("1", "true", "yes"):
        frappe.throw("يلزم قبول موافقة الخصوصية لإرسال طلب التسجيل.")
    email = (email or "").strip().lower()
    phone = (phone or "").strip()
    if not email and not phone:
        frappe.throw("أدخل البريد الإلكتروني أو رقم الهاتف على الأقل.")
    if email and ("@" not in email or len(email) > 140):
        frappe.throw("صيغة البريد الإلكتروني غير صحيحة.")
    if len(phone) > 40 or len((applicant_name or "").strip()) < 2:
        frappe.throw("يرجى مراجعة الاسم ورقم الهاتف.")
    if preferred_channel not in ("Phone", "Email", "WhatsApp"):
        frappe.throw("وسيلة التواصل غير صحيحة.")
    # Prevent duplicate open applications without disclosing whether a record exists.
    filters = {"status": ["in", ["Pending Review", "Under Verification"]]}
    if email:
        filters["email"] = email
    elif phone:
        filters["phone"] = phone
    if frappe.db.exists("EGID Client Onboarding", filters):
        frappe.throw("يوجد طلب تسجيل قيد المراجعة بهذه البيانات بالفعل.")
    doc = frappe.get_doc({
        "doctype": "EGID Client Onboarding",
        "applicant_name": applicant_name.strip(),
        "company_name": (company_name or "").strip(),
        "email": email,
        "phone": phone,
        "preferred_channel": preferred_channel,
        "privacy_consent": 1,
        "consent_text": CONSENT,
        "consent_timestamp": frappe.utils.now_datetime(),
        "policy_version": POLICY_VERSION,
        "status": "Pending Review",
    })
    doc.insert(ignore_permissions=True)
    return {"application_id": doc.name, "status": doc.status,
            "message": "تم استلام طلب التسجيل للمراجعة. لم يتم إنشاء حساب أو منح صلاحية بعد."}


@frappe.whitelist(methods=["POST"])
def review_client_onboarding(application_id, decision, identity_verified=0,
                             verification_method=None, verification_reference=None,
                             target_user=None, review_note=None):
    _require_reviewer()
    if decision not in ("Under Verification", "Approve", "Reject"):
        frappe.throw("قرار المراجعة غير صحيح.")
    doc = frappe.get_doc("EGID Client Onboarding", application_id)
    if doc.status in ("Approved", "Rejected", "Suspended"):
        frappe.throw("لا يمكن تغيير طلب مغلق؛ استخدم إجراء التعليق عند الحاجة.")
    doc.reviewed_by = frappe.session.user
    doc.reviewed_on = frappe.utils.now_datetime()
    doc.review_note = (review_note or "").strip()
    if decision == "Under Verification":
        doc.status = "Under Verification"
        doc.identity_verified = 0
        doc.save(ignore_permissions=True)
        return {"application_id": doc.name, "status": doc.status}
    if decision == "Reject":
        if not doc.review_note:
            frappe.throw("يجب توثيق سبب رفض الطلب.")
        doc.status = "Rejected"
        doc.identity_verified = 0
        doc.save(ignore_permissions=True)
        return {"application_id": doc.name, "status": doc.status}
    if str(identity_verified).lower() not in ("1", "true", "yes"):
        frappe.throw("لا يمكن الاعتماد قبل إتمام التحقق من الهوية.")
    if verification_method not in ("In-person review", "Official company email",
                                   "Official company documents", "Authorized representative review"):
        frappe.throw("حدد وسيلة تحقق معتمدة.")
    if not verification_reference or not verification_reference.strip():
        frappe.throw("سجل مرجع إثبات التحقق في سجل المراجعة.")
    if not target_user or not frappe.db.exists("User", target_user):
        frappe.throw("يجب ربط الطلب بحساب مستخدم موجود ومحدد.")
    user = frappe.get_doc("User", target_user)
    if user.enabled != 1:
        frappe.throw("لا يمكن اعتماد حساب مستخدم معطّل.")
    if doc.email:
        if (user.email or "").strip().lower() != doc.email:
            frappe.throw("البريد الإلكتروني للحساب لا يطابق طلب التسجيل.")
    elif doc.phone:
        registered_phone = (user.mobile_no or user.phone or "").strip()
        if registered_phone != doc.phone:
            frappe.throw("رقم الهاتف للحساب لا يطابق طلب التسجيل.")
    else:
        frappe.throw("لا توجد وسيلة تواصل يمكن مطابقتها.")
    if "EGID Client" not in set(frappe.get_roles(target_user)):
        user.add_roles("EGID Client")
    doc.identity_verified = 1
    doc.verification_method = verification_method
    doc.verification_reference = verification_reference.strip()
    doc.target_user = target_user
    doc.status = "Approved"
    doc.approved_by = frappe.session.user
    doc.approved_on = frappe.utils.now_datetime()
    doc.save(ignore_permissions=True)
    return {"application_id": doc.name, "status": doc.status,
            "target_user": target_user, "role_granted": "EGID Client"}


@frappe.whitelist(methods=["POST"])
def suspend_egid_client(target_user, reason):
    _require_reviewer()
    reason = (reason or "").strip()
    if not reason:
        frappe.throw("يجب تسجيل سبب تعليق الحساب.")
    if not frappe.db.exists("User", target_user):
        frappe.throw("حساب المستخدم غير موجود.")
    user = frappe.get_doc("User", target_user)
    if "EGID Client" not in set(frappe.get_roles(target_user)):
        frappe.throw("المستخدم لا يحمل صلاحية EGID Client.")
    user.remove_roles("EGID Client")
    user.add_comment("Comment", text="EGID client access suspended by {0}: {1}".format(frappe.session.user, reason))
    frappe.db.set_value("EGID Client Onboarding",
        {"target_user": target_user, "status": "Approved"},
        {"status": "Suspended", "suspended_by": frappe.session.user,
         "suspended_on": frappe.utils.now_datetime(), "review_note": reason},
        update_modified=True)
    return {"target_user": target_user, "role_removed": "EGID Client", "status": "Suspended"}
