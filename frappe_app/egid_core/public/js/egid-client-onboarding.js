/* Native Frappe Desk actions for the EGID client onboarding workflow. */
frappe.ui.form.on("EGID Client Onboarding", {
  refresh(frm) {
    const canReview =
      frappe.user.has_role("EGID Verification Officer") ||
      frappe.user.has_role("System Manager");

    if (!canReview || frm.is_new()) return;

    const api = "egid_core.api.v1.onboarding.";
    const runAction = (method, args) => {
      frappe.call({
        method: api + method,
        args,
        freeze: true,
        callback() {
          frm.reload_doc();
        },
      });
    };

    if (frm.doc.status === "Pending Review") {
      frm.add_custom_button(__("بدء التحقق / Start verification"), () => {
        runAction("review_client_onboarding", {
          application_id: frm.doc.name,
          decision: "Under Verification",
        });
      }, __("EGID Review"));
      frm.add_custom_button(__("رفض الطلب / Reject"), () => {
        frappe.prompt(
          [{ fieldname: "review_note", label: __("سبب الرفض / Rejection reason"), fieldtype: "Small Text", reqd: 1 }],
          (values) => runAction("review_client_onboarding", {
            application_id: frm.doc.name,
            decision: "Reject",
            review_note: values.review_note,
          }),
          __("Reject registration"),
        );
      }, __("EGID Review"));
    }

    if (frm.doc.status === "Under Verification") {
      frm.add_custom_button(__("اعتماد العميل / Approve client"), () => {
        frappe.prompt(
          [
            {
              fieldname: "verification_method",
              label: __("وسيلة التحقق / Verification method"),
              fieldtype: "Select",
              options: [
                "In-person review",
                "Official company email",
                "Official company documents",
                "Authorized representative review",
              ].join("\n"),
              reqd: 1,
            },
            { fieldname: "verification_reference", label: __("مرجع إثبات التحقق / Verification reference"), fieldtype: "Data", reqd: 1 },
            { fieldname: "target_user", label: __("حساب Frappe / Frappe Website User"), fieldtype: "Link", options: "User", reqd: 1 },
            { fieldname: "review_note", label: __("ملاحظة المراجعة / Review note"), fieldtype: "Small Text" },
          ],
          (values) => runAction("review_client_onboarding", {
            application_id: frm.doc.name,
            decision: "Approve",
            identity_verified: 1,
            verification_method: values.verification_method,
            verification_reference: values.verification_reference,
            target_user: values.target_user,
            review_note: values.review_note,
          }),
          __("Approve EGID client"),
        );
      }, __("EGID Review"));

      frm.add_custom_button(__("رفض الطلب / Reject"), () => {
        frappe.prompt(
          [{ fieldname: "review_note", label: __("سبب الرفض / Rejection reason"), fieldtype: "Small Text", reqd: 1 }],
          (values) => runAction("review_client_onboarding", {
            application_id: frm.doc.name,
            decision: "Reject",
            review_note: values.review_note,
          }),
          __("Reject registration"),
        );
      }, __("EGID Review"));
    }

    if (frm.doc.status === "Approved" && frm.doc.target_user) {
      frm.add_custom_button(__("تعليق الصلاحية / Suspend access"), () => {
        frappe.prompt(
          [{ fieldname: "reason", label: __("سبب التعليق / Suspension reason"), fieldtype: "Small Text", reqd: 1 }],
          (values) => runAction("suspend_egid_client", {
            target_user: frm.doc.target_user,
            reason: values.reason,
          }),
          __("Suspend EGID client"),
        );
      }, __("EGID Review"));
    }

    if (frm.doc.status === "Suspended" && frm.doc.target_user) {
      frm.add_custom_button(__("إعادة التفعيل / Reinstate access"), () => {
        frappe.prompt(
          [{ fieldname: "reason", label: __("سبب إعادة التفعيل / Reinstatement reason"), fieldtype: "Small Text", reqd: 1 }],
          (values) => runAction("reinstate_egid_client", {
            target_user: frm.doc.target_user,
            reason: values.reason,
          }),
          __("Reinstate EGID client"),
        );
      }, __("EGID Review"));
    }
  },
});
