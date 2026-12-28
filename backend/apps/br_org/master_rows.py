# ruff: noqa: E501
"""The table "Master settings" of docs/WORKFLOW.md, row by row and in its order. `tests/test_master_settings.py` reads
the Markdown table and compares: a row, a default or a "per store" that differs fails there.

A row marked `built_in` can be changed already, but the step named there makes the work follow it. Its CO row has that
step as target."""

from core.settings_registry.registry import MasterRow, register_master

APPROVALS, LIMITS, OTP, MONTH, PAPERS, MESSAGES, MANAGEMENT = (
    "approvals", "limits", "otp", "month", "papers", "messages", "management",
)  # fmt: skip

GROUPS = (
    (APPROVALS, "Approvals", "অনুমোদন"),
    (LIMITS, "Limits", "সীমা"),
    (OTP, "OTP and login", "ওটিপি ও লগইন"),
    (MONTH, "Dates and monthly return", "তারিখ ও মাসিক রিটার্ন"),
    (PAPERS, "Papers and names", "কাগজপত্র ও নাম"),
    (MESSAGES, "Messages and app", "বার্তা ও অ্যাপ"),
    (MANAGEMENT, "Management dashboards", "ব্যবস্থাপনা ড্যাশবোর্ড"),
)

STOCK_IN_KINDS = ("in_against_pr", "in_project", "in_contract", "in_section_rehab", "in_recovered", "direct_in")

register_master(
    # ------------------------------------------------------------ approvals
    MasterRow(
        "requisition_incharge", APPROVALS,
        "Requisition needs SSAE approval", "চাহিদাপত্রে এসএসএই-এর অনুমোদন লাগবে", "On", "চালু", True,
        "When on, a requisition waits for the SSAE before the keeper can issue it.",
        "চালু থাকলে চাহিদাপত্র এসএসএই অনুমোদন করার পর স্টোর কিপার মাল দিতে পারবেন।",
        ("br.enforce.incharge_req_issue",), built_in="13.4",
    ),
    MasterRow(
        "direct_out_approval", APPROVALS,
        "Direct stock out needs AEN/SAEN approval", "সরাসরি স্টক আউটে এইএন/এসএইএন-এর অনুমোদন লাগবে",
        "Only above the limit", "শুধু সীমার বেশি হলে", True,
        "Decides whether a direct stock out goes to the AEN/SAEN never, only above the limit, or every time.",
        "সরাসরি স্টক আউট এইএন/এসএইএন-এর কাছে কখনও যাবে না, শুধু সীমার বেশি হলে যাবে, নাকি প্রতিবার যাবে তা ঠিক করে।",
        ("br.approval.direct_out",), built_in="13.3",
    ),
    MasterRow(
        "stock_in_approval", APPROVALS,
        "Stock in needs AEN/SAEN approval", "স্টক ইনে এইএন/এসএইএন-এর অনুমোদন লাগবে",
        "On, for each kind", "চালু, প্রতিটি ধরনের জন্য", True,
        "When on, received material counts as stock only after the AEN/SAEN has approved it.",
        "চালু থাকলে এইএন/এসএইএন অনুমোদন করার পরই গৃহীত মাল মজুদ হিসেবে গণ্য হবে।",
        tuple(f"br.approval.{kind}" for kind in STOCK_IN_KINDS), built_in="13.5",
    ),
    MasterRow(
        "subdivision_approver", APPROVALS,
        "AEN, SAEN or either can approve", "এইএন, এসএইএন অথবা যে কোনো একজন অনুমোদন করতে পারবেন",
        "Either", "যে কোনো একজন", True,
        "Decides whether the AEN, the SAEN or either of them approves for the sub-division.",
        "উপ-বিভাগের পক্ষে এইএন, এসএইএন নাকি যে কোনো একজন অনুমোদন করবেন তা ঠিক করে।",
        ("br.approver.subdiv",),
    ),
    MasterRow(
        "approval_steps", APPROVALS,
        "Approval steps for each kind of paper", "প্রতিটি কাগজের অনুমোদনের ধাপ", "As in this plan", "পরিকল্পনা অনুযায়ী", False,
        "Decides which offices approve each kind of paper, one after the other.",
        "কোন কাগজ কোন কোন দপ্তর পরপর অনুমোদন করবে তা ঠিক করে।",
        ("br.chain.opening", "br.chain.damage", "br.chain.audit_adj", "br.chain.over_limit", "br.chain.pr"),
        built_in="13.1",
    ),
    MasterRow(
        "den_large_excess", APPROVALS,
        "Extra DEN step for large excess", "সীমার অনেক বেশি হলে ডিইএন-এর অতিরিক্ত ধাপ", "Off", "বন্ধ", False,
        "When on, a line far above its limit also needs the DEN.",
        "চালু থাকলে সীমার অনেক বেশি পরিমাণের জন্য ডিইএন-এর অনুমোদনও লাগবে।",
        ("br.approval.den_large_excess",), built_in="13.2",
    ),
    MasterRow(
        "pr_ce_amount", APPROVALS,
        "Purchase amount that also needs the CE", "যে মূল্যের বেশি হলে সিই-এর অনুমোদনও লাগবে",
        "BDT 20 lakh", "২০ লক্ষ টাকা", False,
        "A purchase requisition above this amount goes to the CE after the DEN.",
        "ক্রয় চাহিদার মূল্য এর বেশি হলে ডিইএন-এর পর সিই-এর কাছে যাবে।",
        ("br.pr.ce_threshold",),
    ),
    MasterRow(
        "transfer_inspection", APPROVALS,
        "Inspection when a transfer arrives", "স্থানান্তরের মাল পৌঁছালে পরিদর্শন", "Off", "বন্ধ", True,
        "When on, a transfer that arrives is inspected before it counts as stock.",
        "চালু থাকলে স্থানান্তরের মাল পরিদর্শনের পর মজুদে যোগ হবে।",
        ("br.enforce.inspection_transfer",),
    ),
    MasterRow(
        "reminder_days", APPROVALS,
        "Reminder, and when the DEN can act", "স্মরণ করানো, এবং কখন ডিইএন সিদ্ধান্ত দিতে পারবেন",
        "1 day, 3 days", "১ দিন, ৩ দিন", False,
        "An approver is reminded after the first number of days; after the second the DEN may decide too.",
        "প্রথম সংখ্যার দিন পর অনুমোদনকারীকে মনে করানো হবে; দ্বিতীয় সংখ্যার দিন পর ডিইএন-ও সিদ্ধান্ত দিতে পারবেন।",
        ("br.approval.reminder_days", "br.approval.den_after_days"), built_in="13.1",
    ),
    # ------------------------------------------------------------ limits
    MasterRow(
        "post_limits", LIMITS,
        "Limits per post and item, per issue and per month", "পদ ও আইটেম অনুযায়ী প্রতিবার ও প্রতি মাসের সীমা", "Empty", "খালি", True,
        "Above the limit a line also needs the AEN/SAEN; without a limit the SSAE decides alone.",
        "সীমার বেশি হলে এইএন/এসএইএন-এর অনুমোদনও লাগবে; সীমা না থাকলে এসএসএই একাই সিদ্ধান্ত দেবেন।",
        place="/br/settings", built_in="13.2",
    ),
    MasterRow(
        "person_limit", LIMITS, "Limit for one person", "একজন ব্যক্তির সীমা", "Empty", "খালি", True,
        "A person's own limit is used before the limit of the post.",
        "ব্যক্তির নিজের সীমা থাকলে পদের সীমার আগে সেটি ধরা হবে।",
        place="/br/settings", built_in="13.2",
    ),
    MasterRow(
        "reorder_level", LIMITS, "Reorder level per item", "আইটেম অনুযায়ী পুনঃচাহিদা স্তর", "Empty", "খালি", True,
        "When the stock of an item falls below this level, the SSAE and the AEN/SAEN are told.",
        "আইটেমের মজুদ এই স্তরের নিচে নামলে এসএসএই ও এইএন/এসএইএন-কে জানানো হবে।",
        place="/br/items",
    ),
    MasterRow(
        "sanction_scale", LIMITS, "Sanction scale", "অনুমোদিত স্কেল",
        "New 65, S/H 60, U/S 50", "নতুন ৬৫, এস/এইচ ৬০, ইউ/এস ৫০", True,
        "Printed in the monthly return by condition. It does not block or warn.",
        "মাসিক রিটার্নে মালের অবস্থা অনুযায়ী ছাপা হবে। এটি কিছু আটকায় না, সতর্কও করে না।",
        ("br.sanction.new", "br.sanction.sh", "br.sanction.us"), built_in="14.3",
    ),
    # ------------------------------------------------------------ OTP and login
    MasterRow(
        "otp_stock_out", OTP, "OTP on every stock out", "প্রতিটি স্টক আউটে ওটিপি", "On", "চালু", False,
        "When on, stock drops only after the right code is entered.",
        "চালু থাকলে সঠিক কোড দেওয়ার পরই মজুদ কমবে।",
        ("br.otp.direct_out_enabled", "br.otp.req_collect_enabled"),
    ),
    MasterRow(
        "otp_receiver", OTP, "Who gets the stock-out OTP", "স্টক আউটের ওটিপি কে পাবেন", "SSAE", "এসএসএই", True,
        "Decides whose phone gets the code that confirms a stock out.",
        "স্টক আউট নিশ্চিত করার কোড কার ফোনে যাবে তা ঠিক করে।",
        ("br.otp.direct_out_recipient",), built_in="13.3",
    ),
    MasterRow(
        "otp_channel", OTP, "OTP by SMS or email", "ওটিপি এসএমএস নাকি ইমেইলে", "SMS", "এসএমএস", False,
        "Decides whether codes are sent by SMS or by e-mail.",
        "কোড এসএমএস নাকি ইমেইলে পাঠানো হবে তা ঠিক করে।",
        ("br.otp.channel",), built_in="12.1",
    ),
    MasterRow(
        "phone_login_days", OTP, "Login again on the phone after", "ফোনে আবার লগইন করতে হবে", "30 days", "৩০ দিন পর", False,
        "After this many days the phone app asks for a new code.",
        "এত দিন পর ফোনের অ্যাপ নতুন কোড চাইবে।",
        ("br.login.phone_days",), built_in="12.1",
    ),
    MasterRow(
        "web_otp", OTP, "Website asks for the OTP", "ওয়েবসাইট কখন ওটিপি চাইবে", "At every login", "প্রতিবার লগইনে", False,
        "Decides whether the website asks for a code at every login or only in a new browser. The Admin always needs it.",
        "ওয়েবসাইট প্রতিবার লগইনে কোড চাইবে, নাকি শুধু নতুন ব্রাউজারে, তা ঠিক করে। অ্যাডমিনের সব সময় লাগবে।",
        ("br.login.web_otp",), built_in="12.1",
    ),
    MasterRow(
        "browser_days", OTP,
        "OTP again in a known browser after (only for the choice “new browser”)",
        "চেনা ব্রাউজারে আবার ওটিপি লাগবে (শুধু “নতুন ব্রাউজার” বেছে নিলে)", "30 days", "৩০ দিন পর", False,
        "After this many days a remembered browser asks for a code again.",
        "এত দিন পর মনে রাখা ব্রাউজারে আবার কোড লাগবে।",
        ("br.login.browser_days",), built_in="12.1",
    ),
    # ------------------------------------------------------------ dates and monthly return
    MasterRow(
        "late_entry_days", MONTH, "Reason needed for a late entry after", "দেরিতে এন্ট্রির কারণ লাগবে", "3 days", "৩ দিন পর", False,
        "An entry whose real date is older than this needs a reason.",
        "প্রকৃত তারিখ এর চেয়ে পুরোনো হলে কারণ লিখতে হবে।",
        ("br.entry.late_reason_days",), built_in="13.5",
    ),
    MasterRow(
        "return_days", MONTH, "Draft day, due day, reminder", "খসড়ার দিন, জমার শেষ দিন, স্মরণ করানো",
        "1st, 20th, 5 days before", "১ তারিখ, ২০ তারিখ, ৫ দিন আগে", False,
        "The draft is made on the first day, is due on the second, and reminders start this many days before.",
        "প্রথম তারিখে খসড়া হবে, দ্বিতীয় তারিখের মধ্যে জমা দিতে হবে, আর তার এত দিন আগে থেকে মনে করানো হবে।",
        ("br.return.draft_day", "br.return.due_day", "br.return.reminder_days_before"),
    ),
    MasterRow(
        "return_receivers", MONTH, "Who receives the monthly return", "মাসিক রিটার্ন কারা পাবেন",
        "AEN/SAEN, DEN, CE, HQ", "এইএন/এসএইএন, ডিইএন, সিই, সদর দপ্তর", False,
        "These offices get the PDF and Excel when a month is submitted.",
        "মাস জমা হলে এই দপ্তরগুলো পিডিএফ ও এক্সেল পাবে।",
        ("br.return.recipients",), built_in="14.4",
    ),
    MasterRow(
        "return_reopen", MONTH, "Who can re-open a month", "কে মাস পুনরায় খুলতে পারবেন", "DEN", "ডিইএন", False,
        "A submitted month stays locked until this office re-opens it.",
        "জমা দেওয়া মাস এই দপ্তর না খোলা পর্যন্ত তালাবদ্ধ থাকবে।",
        ("br.chain.return_reopen",),
    ),
    # ------------------------------------------------------------ papers and names
    MasterRow(
        "memo_numbers", PAPERS, "Memo numbers", "স্মারক নম্বর", "Must be filled in", "পূরণ করতে হবে", True,
        "Printed on every paper of the store. A store cannot go live without it.",
        "স্টোরের প্রতিটি কাগজে ছাপা হবে। এটি ছাড়া স্টোর চালু করা যাবে না।",
        place="/admin/settings/numbering", built_in="14.1",
    ),
    MasterRow(
        "store_name_format", PAPERS, "Store name format", "স্টোরের নামের ধরন",
        "`SSAE/WAY-{name}`", "`SSAE/WAY-{name}`", False,
        "How the name of a store is written on screens, papers and messages.",
        "স্ক্রিন, কাগজ ও বার্তায় স্টোরের নাম কীভাবে লেখা হবে তা ঠিক করে।",
        ("br.store.name_format",), built_in="12.3",
    ),
    MasterRow(
        "challan_remarks", PAPERS, "Challan remarks wording", "চালানের মন্তব্যের ভাষা",
        "Built-in Bangla sentence", "তৈরি বাংলা বাক্য", False,
        "This sentence is printed in the remarks of a transfer challan.",
        "স্থানান্তরের চালানের মন্তব্যের ঘরে এই বাক্য ছাপা হবে।",
        ("br.transfer.order_text_bn",),
    ),
    MasterRow(
        "challan_qr", PAPERS, "Print the QR code", "কিউআর কোড ছাপানো", "On", "চালু", False,
        "When on, the challan carries a QR code that shows whether it is genuine.",
        "চালু থাকলে চালানে কিউআর কোড থাকবে, যা দিয়ে চালানটি আসল কি না দেখা যাবে।",
        ("br.challan.qr",), built_in="14.2",
    ),
    # ------------------------------------------------------------ messages and app
    MasterRow(
        "message_matrix", MESSAGES, "Who is told about each event, and how", "কোন ঘটনায় কাকে, কীভাবে জানানো হবে",
        "As in this plan", "পরিকল্পনা অনুযায়ী", False,
        "Decides for each event who gets a message and by which way.",
        "প্রতিটি ঘটনায় কে কোন মাধ্যমে বার্তা পাবেন তা ঠিক করে।",
        place="/br/settings/notifications",
    ),
    MasterRow(
        "message_wording", MESSAGES, "Message wording, Bangla and English", "বার্তার ভাষা, বাংলা ও ইংরেজি", "Built-in", "তৈরি লেখা", False,
        "These words are sent instead of the built-in ones.",
        "তৈরি লেখার বদলে এই লেখা পাঠানো হবে।",
        place="/br/settings/templates",
    ),
    MasterRow(
        "requester_stock", MESSAGES, "Requesters see exact stock", "চাহিদাকারী সঠিক মজুদ দেখবেন",
        "Off, they see in stock, low or none", "বন্ধ, তাঁরা আছে, কম বা নেই দেখবেন", True,
        "When on, a requester sees the quantity; when off, only in stock, low or none.",
        "চালু থাকলে চাহিদাকারী পরিমাণ দেখবেন; বন্ধ থাকলে শুধু আছে, কম বা নেই দেখবেন।",
        ("br.mobile.show_qty",),
    ),
    MasterRow(
        "oldest_app", MESSAGES, "Oldest app version allowed", "অ্যাপের সবচেয়ে পুরোনো অনুমোদিত সংস্করণ", "Latest", "সর্বশেষ", False,
        "An older app must be updated before it can be used.",
        "এর চেয়ে পুরোনো অ্যাপ হালনাগাদ না করে ব্যবহার করা যাবে না।",
        ("br.app.oldest_version",), built_in="18.8",
    ),
    # ------------------------------------------------------------ management dashboards
    MasterRow(
        "critical_items", MANAGEMENT, "Which items are critical", "কোন আইটেমগুলো জরুরি",
        "Every item with a reorder level", "পুনঃচাহিদা স্তর আছে এমন সব আইটেম", False,
        "The figures about critical material count these items only.",
        "জরুরি মালের হিসাবে শুধু এই আইটেমগুলো ধরা হবে।",
        place="/br/items", built_in="17.1",
    ),
    MasterRow(
        "kpi_targets", MANAGEMENT, "Targets and warning levels of each KPI", "প্রতিটি কেপিআই-এর লক্ষ্য ও সতর্কতার স্তর",
        "As in `docs/KPI.md`", "`docs/KPI.md` অনুযায়ী", False,
        "Decides the target line and when a figure turns yellow or red.",
        "লক্ষ্যের রেখা এবং কখন সংখ্যা হলুদ বা লাল হবে তা ঠিক করে।",
        place="/br/dashboard", built_in="17.1",
    ),
    MasterRow(
        "monthly_summary", MANAGEMENT, "Monthly summary by email", "ইমেইলে মাসিক সারসংক্ষেপ",
        "On, 5th of the month", "চালু, মাসের ৫ তারিখ", False,
        "When on, DG, ADG and CE get the summary of the finished month by e-mail on this day.",
        "চালু থাকলে ডিজি, এডিজি ও সিই এই দিনে শেষ হওয়া মাসের সারসংক্ষেপ ইমেইলে পাবেন।",
        ("br.summary.enabled", "br.summary.day"), built_in="17.4",
    ),
)  # fmt: skip
