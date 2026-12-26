"""The approved step list of each project type. Steps are suggestions a manager applies, then controls.

Every row is (Arabic title, English title, lifecycle stage).
"""

GREENFIELD = (
    ("تحديد النشاط والمنتجات", "Define the activity and products", "Opportunity"),
    ("دراسة السوق", "Market study", "Pre-Feasibility"),
    ("الدراسة الفنية", "Technical study", "Feasibility"),
    ("دراسة الجدوى والتمويل", "Feasibility and finance study", "Feasibility"),
    ("تأسيس الشركة", "Company setup", "Feasibility"),
    ("اختيار الموقع", "Site selection", "Site Selection"),
    ("فحص الملكية والمرافق", "Ownership and utilities check", "Land / Facility Acquisition"),
    ("التصميم الهندسي", "Engineering design", "Design & Engineering"),
    ("موافقات ما قبل البناء", "Pre-construction approvals", "Design & Engineering"),
    ("رخصة البناء والتنفيذ", "Building permit and construction", "Construction & Installation"),
    ("المرافق والتجهيزات", "Utilities and fit-out", "Construction & Installation"),
    ("توريد وتركيب المعدات", "Equipment supply and installation", "Construction & Installation"),
    ("التشغيل التجريبي", "Trial operation", "Pre-Operation"),
    ("استكمال التراخيص", "Complete the licences", "Pre-Operation"),
    ("التشغيل التجاري والتوسع", "Commercial operation and expansion", "Operation"),
)
ACQUISITION = (
    ("تحديد مواصفات المصنع المطلوب", "Define the required factory", "Opportunity"),
    ("البحث والترشيح", "Search and shortlist", "Site Selection"),
    ("التحقق من هوية البائع وصفته", "Verify the seller's identity and authority", "Site Selection"),
    ("فحص الملكية والتخصيص", "Check ownership and allocation", "Site Selection"),
    ("فحص التراخيص والمخالفات", "Check licences and violations", "Site Selection"),
    ("معاينة المبنى والمرافق", "Inspect the building and utilities", "Site Selection"),
    ("معاينة المعدات", "Inspect the equipment", "Site Selection"),
    ("التقييم", "Valuation", "Land / Facility Acquisition"),
    ("التفاوض", "Negotiation", "Land / Facility Acquisition"),
    ("التعاقد", "Contract", "Land / Facility Acquisition"),
    ("نقل الملكية أو الحيازة", "Transfer of ownership or possession", "Land / Facility Acquisition"),
    ("التسليم والاستلام", "Handover", "Land / Facility Acquisition"),
    ("خطة إعادة التشغيل أو التطوير", "Restart or development plan", "Pre-Operation"),
)
EXPANSION = (
    ("تقييم الوضع الحالي", "Assess the current state", "Opportunity"),
    ("تحديد نقطة الاختناق", "Identify the bottleneck", "Pre-Feasibility"),
    ("تحديد الطاقة المطلوبة", "Define the needed capacity", "Pre-Feasibility"),
    ("فحص المساحة والمرافق", "Check space and utilities", "Feasibility"),
    ("تحديد المعدات", "Specify the equipment", "Feasibility"),
    ("حساب التكلفة والعائد", "Cost and return", "Feasibility"),
    ("الموافقات", "Approvals", "Licensing"),
    ("التنفيذ", "Execution", "Construction & Installation"),
    ("الاختبارات", "Tests", "Pre-Operation"),
    ("اعتماد التشغيل", "Operation approval", "Operation"),
)
CONTRACT_MANUFACTURING = (
    ("تحديد المنتج والمواصفات", "Define the product and specifications", "Opportunity"),
    ("تحديد الكميات", "Define the quantities", "Opportunity"),
    ("البحث عن مصنع", "Find a factory", "Pre-Feasibility"),
    ("فحص القدرات والشهادات", "Check capability and certificates", "Feasibility"),
    ("فحص الجودة والطاقة الإنتاجية", "Check quality and capacity", "Feasibility"),
    ("عروض الأسعار", "Quotations", "Procurement"),
    ("اعتماد العينة", "Sample approval", "Procurement"),
    ("التعاقد", "Contract", "Procurement"),
    ("متابعة الإنتاج", "Production follow-up", "Operation"),
    ("فحص الجودة قبل الاستلام", "Quality inspection", "Operation"),
    ("التسليم", "Delivery", "Operation"),
    ("تكرار التوريد", "Repeat supply", "Expansion"),
)
TRADING = (
    ("تحديد المنتج والسوق", "Define the product and market", "Opportunity"),
    ("البحث عن الموردين", "Find suppliers", "Pre-Feasibility"),
    ("مراجعة المواصفات والمستندات", "Review specifications and documents", "Feasibility"),
    ("التفاوض على السعر والكمية", "Negotiate price and quantity", "Procurement"),
    ("التعاقد", "Contract", "Procurement"),
    ("الشحن", "Shipping", "Procurement"),
    ("التخزين", "Storage", "Operation"),
    ("التسويق", "Marketing", "Operation"),
    ("التوزيع", "Distribution", "Operation"),
    ("التحصيل", "Collection", "Operation"),
    ("إعادة الطلب أو التوسع", "Reorder or expand", "Expansion"),
)

PATHS = {
    "New Industrial Establishment": GREENFIELD,
    "Factory / Facility Development": GREENFIELD,
    "Factory Acquisition": ACQUISITION,
    "Industrial Expansion": EXPANSION,
    "Production Line / Equipment": EXPANSION,
    "Industrial Upgrade": EXPANSION,
    "Contract Manufacturing": CONTRACT_MANUFACTURING,
    "Trading and Distribution": TRADING,
}
# These types never pass through land, building or industrial-licence stages.
_BUILDING_STAGES = frozenset({
    "Site Selection", "Land / Facility Acquisition", "Licensing",
    "Design & Engineering", "Construction & Installation",
})
EXCLUDED_STAGES = {
    "Contract Manufacturing": _BUILDING_STAGES,
    "Trading and Distribution": _BUILDING_STAGES,
}
