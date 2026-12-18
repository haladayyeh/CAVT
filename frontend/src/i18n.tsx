import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'

export type Lang = 'ar' | 'en'

const en = {
  challenge: 'CAVT × 42 Applied AI Innovation Challenge',
  navWork: 'Workspace', navRecords: 'Records', navAdmin: 'Administration', cancel: 'Cancel',
  uc: ['Use case 01 · Procedures', 'Use case 02 · Agreements', 'Use case 03 · Filing', 'Use case 04 · Follow-up'],
  chat: {
    eyebrow: 'AI research assistant', title: 'Ask the archive', subtitle: 'Answers come only from documents you are allowed to see, with every source cited.',
    emptyTitle: 'What do you need to find?', noEvidence: 'No document you can access supports an answer.',
    scope: 'Searches only documents you are allowed to see', newline: 'new line',
  },
  appName: 'AI Documentation Officer',
  tagline: 'Answers from DIWAN and shared folders, only from documents you are allowed to see.',
  chooseUser: 'Demo: choose a user to see how permissions change the answers.',
  apiDown: 'API not reachable',
  switchUser: 'Switch user',
  tabAsk: 'Ask', tabFollowups: 'Follow-ups', tabFiling: 'File a document', tabApprovals: 'Approvals', tabAudit: 'Audit & metrics',
  tabHome: 'Overview', tabDocs: 'Documents', signOut: 'Sign out', tabPartners: 'Agreements', tabAdmin: 'Administration',
  rateLimited: 'Too many requests. Wait a minute and try again.',
  sessionExpired: 'Your session expired. Please sign in again.',
  login: { secure: 'Secure sign-in', title: 'Sign in', username: 'Username', password: 'Password', submit: 'Sign in', signingIn: 'Signing in…', required: 'Enter username and password', demo: 'Demo accounts (password demo123)', or: 'or pick a demo account', wrong: 'Wrong username or password' },
  dash: {
    all: 'View all',
    hello: 'Welcome', visible: 'documents you can access', diwan: 'DIWAN correspondence', folders: 'Shared folders', uploads: 'Uploads',
    status: 'By status', byDept: 'By department', followups: 'Follow-ups', confirmed: 'confirmed', overdue: 'overdue', uncertain: 'uncertain',
    approvals: 'Approvals', toReview: 'waiting for your review', mine: 'your proposals pending', recent: 'Latest documents', activity: 'Recent activity',
    lowOcr: 'low-quality scans', quick: 'Quick actions', scopeNote: 'All numbers count only documents you are allowed to see.', empty: 'Nothing yet.',
  },
  ex: {
    eyebrow: 'DIWAN and shared folders', filters: 'Filters', subtitle: 'Search and filter every document you are allowed to see. Counts and filters never include anything else.',
    search: 'Search title, reference or correspondent…', all: 'All', source: 'Repository', department: 'Department', status: 'Status', level: 'Classification',
    type: 'Type', lang: 'Language', sort: 'Sort', byDate: 'Newest', byTitle: 'Title', byStatus: 'Status', results: 'documents', prev: 'Previous', next: 'Next',
    page: 'Page', of: 'of', none: 'No documents match these filters.', clear: 'Clear filters', title: 'Title', date: 'Date', version: 'Version',
    sources: { diwan: 'DIWAN', folder: 'Shared folders', upload: 'Uploads' } as Record<string, string>,
    langs: { ar: 'Arabic', en: 'English', mixed: 'Mixed' } as Record<string, string>,
  },
  actions: { login: 'signed in', logout: 'signed out', chat: 'asked a question', upload: 'uploaded a file', followups: 'checked follow-ups', action_proposed: 'proposed a filing', action_approved: 'approved a filing', action_overridden: 'approved with changes', action_rejected: 'rejected a filing', agent_search: 'assistant searched', login_failed: 'failed sign-in', open_partner: 'opened a partner trail', user_created: 'created a user', user_updated: 'changed a user' } as Record<string, string>,
  askPlaceholder: 'Ask a question…',
  send: 'Send',
  searching: 'Searching authorized sources…',
  examples: 'Try one of the four use cases:',
  ex1: 'What is the latest approved procurement procedure?',
  ex2: 'What was agreed with Partner X?',
  ex3: 'Where should I file a training report?',
  ex4: 'Which correspondence needs follow-up?',
  sources: 'Sources', page: 'p.', responseTime: 'Response time', server: 'server',
  proposed: 'Proposed action sent for approval',
  open: 'Open',
  roles: { admin: 'Admin', manager: 'Manager', employee: 'Employee', student: 'Student' } as Record<string, string>,
  status: { approved: 'Approved', draft: 'Draft', superseded: 'Superseded', unknown: 'Unconfirmed' } as Record<string, string>,
  levels: ['0 · Public', '1 · Internal', '2 · Confidential', '3 · Restricted'],
  notClassified: 'Not classified',
  flags: {
    no_evidence: 'No supporting document found in what you can access',
    conflict: 'Sources contradict each other: both are shown',
    low_ocr_confidence: 'Some text comes from a low-quality scan',
    superseded_source: 'Includes draft or superseded versions',
    uncertain_status: 'Status is uncertain',
    unverified_numbers: 'Some numbers could not be verified in the sources',
    citation_removed_by_access_policy: 'Some sources were hidden by access policy',
  } as Record<string, string>,
  doc: {
    close: 'Close', metadata: 'Details', versions: 'Version history', text: 'Text', department: 'Department', folder: 'Folder',
    level: 'Classification', date: 'Date', ref: 'Reference', owner: 'Owner', correspondent: 'Correspondent',
    ocr: 'OCR confidence', lowOcr: 'Low-quality scan: read with care', current: 'this one', noText: 'No text indexed yet.',
    notFound: 'Document not found.',
  },
  fu: {
    eyebrow: 'Use case 04', all: 'All', byDue: 'Due date', uncertainWhy: 'The data does not say whether a reply was sent',
    title: 'Correspondence that may need follow-up',
    hint: 'Incoming letters with no recorded reply. "Uncertain" means the data does not say whether a reply was sent.',
    confirmed: 'Reply pending', uncertain: 'Uncertain', overdue: 'Overdue', due: 'Due', daysLeft: 'days left', none: 'Nothing needs follow-up.',
  },
  fl: {
    eyebrow: 'Use case 03', step1: 'Upload a document', step2: 'Recommendation from the guide', step3: 'Reviewer approves or changes it', dropHint: 'Drag a file here, or click to choose (.docx, .pdf, .txt, up to 10 MB)', recommendation: 'This is a recommendation. Nothing is filed or moved: the responsible reviewer decides on the Approvals page.',
    title: 'Where should this document be filed?',
    hint: 'Upload a file. The assistant suggests folder, owner, classification and tags from the documentation guide. Nothing moves until the responsible reviewer approves.',
    choose: 'Choose a file (.docx, .pdf, .txt)', titleOpt: 'Title (optional)', upload: 'Upload and suggest', uploading: 'Reading the file…',
    suggestion: 'Suggestion', confidence: 'Confidence', reason: 'Why', guideRule: 'Rule from the classification guide', noRule: 'No rule of the guide matches: a reviewer must classify it by hand.', matched: 'Matched words', alternatives: 'Other possible rules',
    sentForApproval: 'Sent for approval as #', needsOcr: 'Scanned file: only the title could be read, so confidence is low.',
    unclassified: 'Documents nobody can see yet (not classified)', suggest: 'Suggest filing', pending: 'Waiting for approval',
    noStudents: 'Students cannot upload documents.',
  },
  ap: {
    eyebrow: 'Human in the loop', subtitle: 'Every simulated write waits here. Approving updates only the index metadata: the original file in DIWAN or the shared folders never changes.', emptyHint: 'New filing proposals appear here.', recommendation: 'Recommendation', evidence: 'Why', confirmApprove: 'Approve this filing?', confirmOverride: 'Approve with your changes?', confirmBody: 'The document will be indexed under:', confirmReject: 'Reject this proposal?', confirmRejectBody: 'The document stays where it is. The proposer sees your note.', doneApprove: 'Approved. The index is updated and the action is in the audit log.', doneOverride: 'Approved with your changes and logged.', doneReject: 'Proposal rejected and logged.',
    empty: 'No pending actions.', by: 'by', approve: 'Approve', override: 'Override and approve', reject: 'Reject',
    note: 'Note for the audit log', folder: 'Folder', department: 'Department', owner: 'Owner', level: 'Classification', tags: 'Tags (comma separated)',
    notReviewer: 'You see your own proposals. The admin or the manager of the target department approves them.',
    showDone: 'Show reviewed', reviewedBy: 'reviewed by',
    statuses: { pending: 'Pending', approved: 'Approved', rejected: 'Rejected', overridden: 'Approved with changes' } as Record<string, string>,
    stays: 'Stays in DIWAN (no department)',
  },
  au: {
    eyebrow: 'Accountability', subtitle: 'Every sign-in, question, proposal and decision, with live response times.',
    metrics: 'Live metrics', answers: 'answers', p50: 'median', p95: 'p95', max: 'max', users: 'users',
    log: 'Audit log', filterUser: 'User', filterAction: 'Action', refresh: 'Refresh', at: 'Time', user: 'User', action: 'Action', details: 'Details',
  },
  pt: {
    eyebrow: 'Use case 02', span: 'Period',
    title: 'Partners and agreements', hint: 'Every letter and set of minutes exchanged with a partner, oldest first. Only documents you are allowed to see are listed.',
    search: 'Find a partner…', docs: 'documents', letters: 'letters', minutes: 'minutes', awaiting: 'awaiting reply', last: 'last',
    none: 'No partner correspondence you can access.', pick: 'Choose a partner to see the trail.', alsoKnown: 'Also written as',
    ask: 'Ask the assistant what was agreed', askQ: 'What was agreed with {name}? Give the latest position and the documents it comes from.',
    incoming: 'Incoming', outgoing: 'Outgoing', noExcerpt: 'No text indexed yet.', evidenceNote: 'This page lists the documents only. The assistant writes the summary, with citations.',
    types: { letter: 'Letter', minutes: 'Minutes', report: 'Report', procedure: 'Procedure', guide: 'Guide', form: 'Form', circular: 'Circular' } as Record<string, string>,
  },
  ad: {
    eyebrow: 'Administration', subtitle: 'Users, roles and departments decide what each person can see. Changes apply at once.',
    users: 'Users and roles', add: 'Add user', username: 'Username', name: 'Display name', role: 'Role', department: 'Department', password: 'Password',
    newPassword: 'New password (leave empty to keep)', lastLogin: 'Last sign-in', never: 'never', edit: 'Edit', save: 'Save', cancel: 'Cancel', create: 'Create',
    saved: 'Saved. The user\'s open sessions end now and the new rights apply at the next sign-in.', created: 'User created.',
    none: '—', system: 'System health', aiService: 'AI service', up: 'reachable', down: 'not reachable', documents: 'documents indexed', unclassified: 'not classified (admin only)',
    chunks: 'text passages', embedded: 'with vectors', pending: 'filing proposals pending', logins: 'sign-ins (24 h)', failed: 'failed sign-ins (24 h)', questions: 'questions (24 h)',
    rules: 'Who can see what', ruleList: [
      'Admin: every document.', 'Level 0 · Public: everyone, students included.', 'Level 1 · Internal: all staff (managers and employees).',
      'Level 2 · Confidential: staff of the owning department.', 'Level 3 · Restricted: the manager of the owning department.',
      'Drafts: only the owning department.', 'Not classified: admin only, until a reviewer files it.',
    ],
    noDept: 'Admins and students have no department.',
  },
  depts: {
    Procurement: 'Procurement', HR: 'HR', Finance: 'Finance', Programs: 'Programs & Partnerships', Training: 'Training',
    StudentAffairs: 'Student Affairs', QualityAssurance: 'Quality Assurance', IT: 'IT', DirectorGeneralOffice: "Director General's Office",
  } as Record<string, string>,
}

const ar: typeof en = {
  challenge: 'تحدي CAVT × 42 للابتكار في الذكاء الاصطناعي التطبيقي',
  navWork: 'مساحة العمل', navRecords: 'السجلات', navAdmin: 'الإدارة', cancel: 'إلغاء',
  uc: ['الحالة 01 · الإجراءات', 'الحالة 02 · الاتفاقات', 'الحالة 03 · الحفظ', 'الحالة 04 · المتابعة'],
  chat: {
    eyebrow: 'مساعد البحث الذكي', title: 'اسأل الأرشيف', subtitle: 'الإجابات من الوثائق المسموح لك برؤيتها فقط، مع ذكر كل مصدر.',
    emptyTitle: 'عمّ تبحث؟', noEvidence: 'لا توجد وثيقة ضمن صلاحياتك تدعم إجابة.',
    scope: 'يبحث فقط في الوثائق المسموح لك برؤيتها', newline: 'سطر جديد',
  },
  appName: 'مسؤول التوثيق الذكي',
  tagline: 'إجابات من الديوان والمجلدات المشتركة، فقط من الوثائق المسموح لك برؤيتها.',
  chooseUser: 'عرض تجريبي: اختر مستخدماً لترى كيف تتغير الإجابات حسب الصلاحيات.',
  apiDown: 'تعذر الاتصال بالخادم',
  switchUser: 'تبديل المستخدم',
  tabAsk: 'اسأل', tabFollowups: 'المتابعات', tabFiling: 'حفظ وثيقة', tabApprovals: 'الموافقات', tabAudit: 'السجل والأداء',
  tabHome: 'نظرة عامة', tabDocs: 'الوثائق', signOut: 'تسجيل الخروج', tabPartners: 'الاتفاقات', tabAdmin: 'الإدارة',
  rateLimited: 'طلبات كثيرة. انتظر دقيقة ثم حاول مجدداً.',
  sessionExpired: 'انتهت الجلسة. سجّل الدخول من جديد.',
  login: { secure: 'دخول آمن', title: 'تسجيل الدخول', username: 'اسم المستخدم', password: 'كلمة المرور', submit: 'دخول', signingIn: 'جارٍ الدخول…', required: 'أدخل اسم المستخدم وكلمة المرور', demo: 'حسابات تجريبية (كلمة المرور demo123)', or: 'أو اختر حساباً تجريبياً', wrong: 'اسم المستخدم أو كلمة المرور غير صحيحة' },
  dash: {
    all: 'عرض الكل',
    hello: 'أهلاً', visible: 'وثيقة يحق لك الوصول إليها', diwan: 'مراسلات الديوان', folders: 'المجلدات المشتركة', uploads: 'المرفوعات',
    status: 'حسب الحالة', byDept: 'حسب القسم', followups: 'المتابعات', confirmed: 'مؤكدة', overdue: 'متأخرة', uncertain: 'غير مؤكدة',
    approvals: 'الموافقات', toReview: 'بانتظار مراجعتك', mine: 'من اقتراحاتك معلقة', recent: 'أحدث الوثائق', activity: 'آخر النشاطات',
    lowOcr: 'مسوح رديئة', quick: 'إجراءات سريعة', scopeNote: 'كل الأرقام تحسب فقط الوثائق المسموح لك برؤيتها.', empty: 'لا شيء بعد.',
  },
  ex: {
    eyebrow: 'الديوان والمجلدات المشتركة', filters: 'الفلاتر', subtitle: 'ابحث وصفِّ كل وثيقة مسموح لك برؤيتها. الأعداد والفلاتر لا تشمل غيرها أبداً.',
    search: 'ابحث بالعنوان أو الرقم أو الجهة…', all: 'الكل', source: 'المصدر', department: 'القسم', status: 'الحالة', level: 'التصنيف',
    type: 'النوع', lang: 'اللغة', sort: 'الترتيب', byDate: 'الأحدث', byTitle: 'العنوان', byStatus: 'الحالة', results: 'وثيقة', prev: 'السابق', next: 'التالي',
    page: 'صفحة', of: 'من', none: 'لا توجد وثائق تطابق هذه الفلاتر.', clear: 'مسح الفلاتر', title: 'العنوان', date: 'التاريخ', version: 'الإصدار',
    sources: { diwan: 'الديوان', folder: 'المجلدات المشتركة', upload: 'المرفوعات' },
    langs: { ar: 'عربي', en: 'إنجليزي', mixed: 'مختلط' },
  },
  actions: { login: 'سجّل الدخول', logout: 'سجّل الخروج', chat: 'طرح سؤالاً', upload: 'رفع ملفاً', followups: 'راجع المتابعات', action_proposed: 'اقترح حفظ وثيقة', action_approved: 'وافق على حفظ', action_overridden: 'وافق مع تعديل', action_rejected: 'رفض اقتراح حفظ', agent_search: 'بحث المساعد', login_failed: 'محاولة دخول فاشلة', open_partner: 'فتح مراسلات شريك', user_created: 'أنشأ مستخدماً', user_updated: 'عدّل مستخدماً' },
  askPlaceholder: 'اكتب سؤالك…',
  send: 'إرسال',
  searching: 'جارٍ البحث في المصادر المسموح بها…',
  examples: 'جرّب إحدى الحالات الأربع:',
  ex1: 'شو آخر إجراء مشتريات معتمد؟',
  ex2: 'شو اتفقنا مع الشريك X؟',
  ex3: 'وين لازم أحفظ تقرير تدريب؟',
  ex4: 'أي كتب لازم نتابعها؟',
  sources: 'المصادر', page: 'ص', responseTime: 'زمن الاستجابة', server: 'الخادم',
  proposed: 'أُرسل الإجراء المقترح للموافقة',
  open: 'فتح',
  roles: { admin: 'أدمن', manager: 'مدير', employee: 'موظف', student: 'طالب' },
  status: { approved: 'معتمد', draft: 'مسودة', superseded: 'مُلغى', unknown: 'غير مؤكد' },
  levels: ['0 · عام', '1 · داخلي', '2 · سري', '3 · مقيّد'],
  notClassified: 'غير مصنف',
  flags: {
    no_evidence: 'لا توجد وثيقة داعمة ضمن ما يحق لك الوصول إليه',
    conflict: 'المصادر متعارضة: نعرض الاثنين',
    low_ocr_confidence: 'جزء من النص من مسح ضوئي رديء',
    superseded_source: 'تتضمن نسخاً مسودة أو ملغاة',
    uncertain_status: 'الحالة غير مؤكدة',
    unverified_numbers: 'بعض الأرقام لم نجدها في المصادر',
    citation_removed_by_access_policy: 'أُخفيت بعض المصادر حسب الصلاحيات',
  },
  doc: {
    close: 'إغلاق', metadata: 'البيانات', versions: 'سجل الإصدارات', text: 'النص', department: 'القسم', folder: 'المجلد',
    level: 'التصنيف', date: 'التاريخ', ref: 'الرقم المرجعي', owner: 'المسؤول', correspondent: 'الجهة',
    ocr: 'دقة القراءة الضوئية', lowOcr: 'مسح ضوئي رديء: اقرأ بحذر', current: 'هذه', noText: 'لا يوجد نص مفهرس بعد.',
    notFound: 'الوثيقة غير موجودة.',
  },
  fu: {
    eyebrow: 'الحالة 04', all: 'الكل', byDue: 'تاريخ الاستحقاق', uncertainWhy: 'البيانات لا تبيّن إن كان قد أُرسل رد',
    title: 'المراسلات التي قد تحتاج متابعة',
    hint: 'كتب واردة بلا رد مسجل. «غير مؤكد» تعني أن البيانات لا تبيّن إن كان الرد قد أُرسل.',
    confirmed: 'بانتظار الرد', uncertain: 'غير مؤكد', overdue: 'متأخر', due: 'الموعد', daysLeft: 'يوم متبقٍ', none: 'لا يوجد ما يحتاج متابعة.',
  },
  fl: {
    eyebrow: 'الحالة 03', step1: 'ارفع وثيقة', step2: 'توصية من دليل التصنيف', step3: 'المراجع يوافق أو يعدّل', dropHint: 'اسحب ملفاً إلى هنا أو انقر للاختيار (.docx أو .pdf أو .txt حتى 10 ميغابايت)', recommendation: 'هذه توصية فقط. لا يُحفظ أو يُنقل شيء: المراجع المسؤول يقرر في صفحة الموافقات.',
    title: 'وين لازم تنحفظ هاي الوثيقة؟',
    hint: 'ارفع ملفاً. يقترح المساعد المجلد والمسؤول والتصنيف والوسوم حسب دليل التصنيف. لا يُنقل شيء قبل موافقة المراجع المسؤول.',
    choose: 'اختر ملفاً (.docx أو .pdf أو .txt)', titleOpt: 'العنوان (اختياري)', upload: 'ارفع واقترح', uploading: 'جارٍ قراءة الملف…',
    suggestion: 'الاقتراح', confidence: 'الثقة', reason: 'السبب', guideRule: 'القاعدة من دليل التصنيف', noRule: 'لا توجد قاعدة مطابقة في الدليل: يجب أن يصنفها المراجع يدوياً.', matched: 'الكلمات المطابقة', alternatives: 'قواعد محتملة أخرى',
    sentForApproval: 'أُرسل للموافقة برقم #', needsOcr: 'ملف ممسوح ضوئياً: قرأنا العنوان فقط، لذلك الثقة منخفضة.',
    unclassified: 'وثائق لا يراها أحد بعد (غير مصنفة)', suggest: 'اقترح الحفظ', pending: 'بانتظار الموافقة',
    noStudents: 'لا يمكن للطلاب رفع الوثائق.',
  },
  ap: {
    eyebrow: 'القرار للإنسان', subtitle: 'كل عملية كتابة محاكاة تنتظر هنا. الموافقة تحدّث بيانات الفهرس فقط: الملف الأصلي في الديوان أو المجلدات المشتركة لا يتغير.', emptyHint: 'تظهر اقتراحات الحفظ الجديدة هنا.', recommendation: 'التوصية', evidence: 'السبب', confirmApprove: 'الموافقة على هذا الحفظ؟', confirmOverride: 'الموافقة مع تعديلاتك؟', confirmBody: 'ستُفهرس الوثيقة في:', confirmReject: 'رفض هذا الاقتراح؟', confirmRejectBody: 'تبقى الوثيقة مكانها. يرى صاحب الاقتراح ملاحظتك.', doneApprove: 'تمت الموافقة. حُدّث الفهرس وسُجّل الإجراء.', doneOverride: 'تمت الموافقة مع تعديلاتك وسُجّلت.', doneReject: 'رُفض الاقتراح وسُجّل.',
    empty: 'لا توجد إجراءات معلقة.', by: 'من', approve: 'موافقة', override: 'تعديل وموافقة', reject: 'رفض',
    note: 'ملاحظة لسجل التدقيق', folder: 'المجلد', department: 'القسم', owner: 'المسؤول', level: 'التصنيف', tags: 'الوسوم (مفصولة بفواصل)',
    notReviewer: 'تظهر لك اقتراحاتك فقط. يوافق عليها الأدمن أو مدير القسم المعني.',
    showDone: 'عرض ما تمت مراجعته', reviewedBy: 'راجعه',
    statuses: { pending: 'معلق', approved: 'تمت الموافقة', rejected: 'مرفوض', overridden: 'تمت الموافقة مع تعديل' },
    stays: 'يبقى في الديوان (بلا قسم)',
  },
  au: {
    eyebrow: 'المساءلة', subtitle: 'كل دخول وسؤال واقتراح وقرار، مع أزمنة الاستجابة الحية.',
    metrics: 'الأداء المباشر', answers: 'إجابة', p50: 'الوسيط', p95: 'p95', max: 'الأقصى', users: 'مستخدمين',
    log: 'سجل التدقيق', filterUser: 'المستخدم', filterAction: 'الإجراء', refresh: 'تحديث', at: 'الوقت', user: 'المستخدم', action: 'الإجراء', details: 'التفاصيل',
  },
  pt: {
    eyebrow: 'الحالة 02', span: 'الفترة',
    title: 'الشركاء والاتفاقات', hint: 'كل الكتب والمحاضر المتبادلة مع الشريك، من الأقدم إلى الأحدث. تظهر فقط الوثائق المسموح لك برؤيتها.',
    search: 'ابحث عن شريك…', docs: 'وثائق', letters: 'كتب', minutes: 'محاضر', awaiting: 'بانتظار الرد', last: 'آخر',
    none: 'لا توجد مراسلات شركاء ضمن صلاحياتك.', pick: 'اختر شريكاً لعرض سلسلة المراسلات.', alsoKnown: 'يرد أيضاً باسم',
    ask: 'اسأل المساعد عمّا تم الاتفاق عليه', askQ: 'ما الذي تم الاتفاق عليه مع {name}؟ اذكر آخر موقف والوثائق التي يستند إليها.',
    incoming: 'وارد', outgoing: 'صادر', noExcerpt: 'لم يُفهرس نص بعد.', evidenceNote: 'هذه الصفحة تعرض الوثائق فقط. المساعد يكتب الملخص مع الإحالات.',
    types: { letter: 'كتاب', minutes: 'محضر', report: 'تقرير', procedure: 'إجراء', guide: 'دليل', form: 'نموذج', circular: 'تعميم' },
  },
  ad: {
    eyebrow: 'الإدارة', subtitle: 'المستخدمون والأدوار والأقسام تحدد ما يراه كل شخص. التغييرات تُطبق فوراً.',
    users: 'المستخدمون والأدوار', add: 'إضافة مستخدم', username: 'اسم المستخدم', name: 'الاسم الظاهر', role: 'الدور', department: 'القسم', password: 'كلمة المرور',
    newPassword: 'كلمة مرور جديدة (اتركها فارغة للإبقاء)', lastLogin: 'آخر دخول', never: 'لم يدخل', edit: 'تعديل', save: 'حفظ', cancel: 'إلغاء', create: 'إنشاء',
    saved: 'تم الحفظ. تنتهي جلسات المستخدم المفتوحة الآن وتُطبق الصلاحيات الجديدة عند الدخول التالي.', created: 'تم إنشاء المستخدم.',
    none: '—', system: 'حالة النظام', aiService: 'خدمة الذكاء الاصطناعي', up: 'متصلة', down: 'غير متصلة', documents: 'وثيقة مفهرسة', unclassified: 'غير مصنفة (للمسؤول فقط)',
    chunks: 'مقطع نصي', embedded: 'بمتجهات', pending: 'اقتراحات حفظ معلقة', logins: 'عمليات دخول (24 ساعة)', failed: 'محاولات دخول فاشلة (24 ساعة)', questions: 'أسئلة (24 ساعة)',
    rules: 'من يرى ماذا', ruleList: [
      'المسؤول: كل الوثائق.', 'المستوى 0 · عام: الجميع بمن فيهم الطلبة.', 'المستوى 1 · داخلي: كل الموظفين (المدراء والموظفون).',
      'المستوى 2 · سري: موظفو القسم المالك.', 'المستوى 3 · مقيّد: مدير القسم المالك.',
      'المسودات: القسم المالك فقط.', 'غير المصنفة: المسؤول فقط إلى أن يصنفها مراجع.',
    ],
    noDept: 'المسؤول والطالب بلا قسم.',
  },
  depts: {
    Procurement: 'المشتريات', HR: 'الموارد البشرية', Finance: 'المالية', Programs: 'البرامج والشراكات', Training: 'التدريب',
    StudentAffairs: 'شؤون الطلبة', QualityAssurance: 'ضمان الجودة', IT: 'تقنية المعلومات', DirectorGeneralOffice: 'مكتب المدير العام',
  },
}

export type Strings = typeof en
const strings: Record<Lang, Strings> = { en, ar }
export const DEPARTMENTS = Object.keys(en.depts)

const Ctx = createContext<{ lang: Lang; t: Strings; setLang: (l: Lang) => void }>({ lang: 'ar', t: ar, setLang: () => {} })

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem('lang') as Lang) || 'ar')
  useEffect(() => {
    localStorage.setItem('lang', lang)
    document.documentElement.lang = lang
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr'
  }, [lang])
  return <Ctx.Provider value={{ lang, t: strings[lang], setLang }}>{children}</Ctx.Provider>
}

export const useLang = () => useContext(Ctx)

export function LangToggle({ tone = 'light' }: { tone?: 'light' | 'dark' }) {
  const { lang, setLang } = useLang()
  return (
    <button onClick={() => setLang(lang === 'ar' ? 'en' : 'ar')} lang={lang === 'ar' ? 'en' : 'ar'}
      className={`rounded-lg px-2.5 py-1.5 text-sm transition ${tone === 'dark' ? 'text-white/85 ring-1 ring-white/15 hover:bg-white/10 hover:text-white' : 'bg-white/60 ring-1 ring-brand-800/10 hover:bg-white'}`}>
      {lang === 'ar' ? 'English' : 'العربية'}
    </button>
  )
}
