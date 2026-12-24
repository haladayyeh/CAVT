/* Demo session: used only when the CAVT API is not running. The document list is the project's own synthetic dataset,
   filtered with the same rules as the API (AccessPolicy.cs). Answers are fixed examples; nothing here is an AI model. */
import type { Account, Action, Answer, AuditEntry, Doc, Filing, Role, Rule, Session, User, UserInput } from './cavt-api'
import documents from './demo-documents.json'

const DOCS = documents as Doc[]
const DEPARTMENTS = ['Procurement', 'HR', 'Finance', 'Programs', 'Training', 'StudentAffairs', 'QualityAssurance', 'IT', 'DirectorGeneralOffice']

const DEMO_USERS: Account[] = [
  { username: 'sara', displayName: 'سارة · Sara', role: 'employee', department: 'HR' },
  { username: 'ahmad', displayName: 'أحمد · Ahmad', role: 'manager', department: 'HR' },
  { username: 'laith', displayName: 'ليث · Laith', role: 'employee', department: 'Finance' },
  { username: 'hala', displayName: 'هالة · Hala', role: 'manager', department: 'Procurement' },
  { username: 'omar', displayName: 'عمر · Omar', role: 'student' },
  { username: 'dima', displayName: 'ديمة · Dima', role: 'admin' },
  { username: 'rana', displayName: 'رنا · Rana', role: 'employee', department: 'Training' },
  { username: 'noor', displayName: 'نور · Noor', role: 'employee', department: 'Programs' },
]

const RULES: (Rule & { words: RegExp; guideLine: string })[] = [
  { id: 'training_report', folder: 'SharedFolders/Training/Reports', department: 'Training', owner: 'مدير التدريب', level: 1, tags: ['تدريب', 'تقرير'], words: /تدريب|دورة|دفعة|زيارة|training|course|workshop/i, guideLine: 'تقرير تدريب ← SharedFolders/Training/Reports ← المسؤول: مدير التدريب ← السرية 1.' },
  { id: 'quotation_tender', folder: 'SharedFolders/Procurement/Tenders', department: 'Procurement', owner: 'مدير المشتريات', level: 2, tags: ['مشتريات', 'عطاء'], words: /عطاء|عرض سعر|عروض|مورد|توريد|شراء|quotation|tender|supplier|purchase/i, guideLine: 'مقارنة عروض أسعار أو عطاء ← SharedFolders/Procurement/Tenders ← المسؤول: مدير المشتريات ← السرية 2.' },
  { id: 'hr_personal_form', folder: 'SharedFolders/HR/Forms', department: 'HR', owner: 'مدير الموارد البشرية', level: 2, tags: ['موارد بشرية', 'نموذج'], words: /إجازة|اجازة|موظف|راتب|leave|employee|salary/i, guideLine: 'نموذج إجازة أو طلب موظف يحوي بيانات شخصية ← SharedFolders/HR/Forms ← المسؤول: مدير الموارد البشرية ← السرية 2.' },
  { id: 'partnership_mou', folder: 'SharedFolders/Programs/Partners', department: 'Programs', owner: 'مدير البرامج والشراكات', level: 2, tags: ['شراكة', 'اتفاقية'], words: /اتفاقية|شراكة|شريك|تفاهم|mou|agreement|partner/i, guideLine: 'مذكرة تفاهم أو اتفاقية شراكة ← SharedFolders/Programs/Partners ← المسؤول: مدير البرامج والشراكات ← السرية 2.' },
  { id: 'it_system_report', folder: 'SharedFolders/IT/Reports', department: 'IT', owner: 'مدير تقنية المعلومات', level: 2, tags: ['تقنية معلومات', 'تقرير'], words: /نسخ احتياطي|سيرفر|خادم|نظام|backup|server|system/i, guideLine: 'تقرير نظام أو نسخ احتياطي ← SharedFolders/IT/Reports ← المسؤول: مدير تقنية المعلومات ← السرية 2.' },
  { id: 'exam_schedule', folder: 'SharedFolders/StudentAffairs/Exams', department: 'StudentAffairs', owner: 'رئيس شؤون الطلبة', level: 0, tags: ['امتحانات', 'طلبة'], words: /امتحان|exam/i, guideLine: 'جدول امتحانات ← SharedFolders/StudentAffairs/Exams ← المسؤول: رئيس شؤون الطلبة ← السرية 0.' },
]

function canRead(u: Account, d: Doc) {
  if (u.role === 'admin') return true
  const level = d.classificationLevel
  if (level === undefined || level === null || !d.department) return false
  const own = !!u.department && u.department === d.department
  if (d.status === 'draft' && !own) return false
  const staff = u.role !== 'student'
  return level === 0 || (level === 1 && staff) || (level === 2 && staff && own) || (level === 3 && u.role === 'manager' && own)
}

/* ---------- Fixed example answers: every source must be readable by the user, otherwise "no evidence" ---------- */
type Example = { ask: RegExp; ar: string; en: string; from: [title: string, snippet: string][]; flags?: string[] }
const EXAMPLES: Example[] = [
  { ask: /تلفون|هاتف|موبايل|phone/i, ar: 'الهاتف المحمول ممنوع داخل القاعة، ومخالفة ذلك تُعد غشًا يستوجب إلغاء المادة [1].', en: 'Mobile phones are not allowed in the exam hall. Having one counts as cheating, and the course is cancelled [1].', from: [['تعليمات الامتحانات', 'يُمنع الهاتف المحمول داخل القاعة، وتُعد مخالفة ذلك غشًا يستوجب إلغاء المادة.']] },
  { ask: /منح|scholarship/i, ar: 'تمنح المؤسسة 30 منحة جزئية سنويًا بنسبة 50% من الرسوم لأصحاب المعدل 85% فأعلى، وآخر موعد للتقديم 2026-09-15 [1].', en: 'There are 30 partial scholarships a year, covering 50% of the fees, for students with an average of 85% or higher. The deadline is 2026-09-15 [1].', from: [['دليل المنح الدراسية', 'تمنح المؤسسة 30 منحة جزئية سنويا بنسبة 50% من الرسوم لأصحاب المعدل 85% فأعلى.']] },
  { ask: /رسوم التسجيل|registration fee/i, ar: 'رسوم التسجيل 25 دينارًا أردنيًا، ولا تُسترد بعد انتهاء فترة الإضافة والحذف [1].', en: 'The registration fee is JOD 25. It is not refunded after the add and drop period [1].', from: [['إجراء التسجيل', 'رسوم التسجيل 25 دينار أردني، ولا تُسترد بعد انتهاء فترة الإضافة والحذف.']] },
  { ask: /امتحان|exam/i, ar: 'الامتحانات النهائية للفصل الأول من 2027-01-10 إلى 2027-01-22 [1].', en: 'The final exams of the first semester run from 2027-01-10 to 2027-01-22 [1].', from: [['التقويم الأكاديمي 2026-2027', 'الامتحانات النهائية من 2027-01-10 إلى 2027-01-22.']] },
  { ask: /تأخر|تاخر|الدوام|عالدوام|late to work|arrive late/i, ar: 'يُسمح بتأخير صباحي لا يتجاوز 15 دقيقة، ثلاث مرات في الشهر كحد أقصى [1].', en: 'A morning delay of up to 15 minutes is allowed, at most three times a month [1].', from: [['سياسة الدوام والحضور', 'يُسمح بتأخير صباحي لا يتجاوز 15 دقيقة ثلاث مرات في الشهر كحد أقصى.']] },
  { ask: /أغيب|اغيب|غياب|لحضور|الحضور|absen|attendance/i, ar: 'الحد الأدنى للحضور 85% من ساعات كل مساق، ويُحرم الطالب من الامتحان إذا تجاوز غيابه 15% [1][2].', en: 'Students must attend at least 85% of each course. Absence above 15% means exclusion from the final exam [1][2].', from: [['دليل الطالب', 'الحد الأدنى للحضور 85% من ساعات كل مساق.'], ['Student Handbook', 'Students must attend at least 85% of each course.']] },
  { ask: /إجازة سنوية|اجازة سنوية|اجازه سنويه|annual leave/i, ar: 'الإجازة السنوية 21 يومًا، وترتفع إلى 30 يومًا بعد 10 سنوات من الخدمة، ويمكن ترحيل 10 أيام كحد أقصى [1].', en: 'Annual leave is 21 days, rising to 30 days after 10 years of service. Up to 10 days can be carried over [1].', from: [['سياسة الإجازات', 'عدد أيام الإجازة السنوية 21 يومًا في السنة، وترتفع إلى 30 يومًا بعد 10 سنوات من الخدمة.']] },
  { ask: /سلفة|سلفه|salary advance/i, ar: 'السلفة الشخصية حتى راتب شهر واحد، وتُسدد على 6 أقساط [1].', en: 'A personal advance is up to one month of salary, repaid in 6 instalments [1].', from: [['سياسة السلف والعهد', 'السلفة الشخصية حتى راتب شهر واحد وتُسدد على 6 أقساط.']] },
  { ask: /كلمات السر|كلمة السر|كلمات المرور|password/i, ar: 'كلمة المرور 12 حرفًا على الأقل وتُغيَّر كل 90 يومًا [1].', en: 'Passwords need at least 12 characters and are changed every 90 days [1].', from: [['سياسة كلمات المرور', 'الحد الأدنى لطول كلمة المرور 12 حرفًا، وتُغيَّر كل 90 يومًا.']] },
  { ask: /رئيس القسم|head of department|department head/i, ar: 'المصادر مختلفة: إجراء المشتريات يحدد صلاحية رئيس القسم حتى 3,000 دينار [1]، ومصفوفة الصلاحيات المالية تحددها حتى 5,000 دينار [2].', en: 'The sources disagree: the procurement procedure sets the limit at JOD 3,000 [1], and the financial authority matrix sets it at JOD 5,000 [2].', from: [['إجراء المشتريات (إصدار 3)', 'يحق لرئيس القسم الموافقة على مشتريات حتى 3,000 دينار أردني.'], ['مصفوفة الصلاحيات المالية 2026', 'الموافقة على المشتريات: رئيس القسم حتى 5,000 دينار أردني.']], flags: ['conflict'] },
  { ask: /مشتريات|procurement/i, ar: 'أحدث إصدار معتمد: إجراء المشتريات (إصدار 3)، بتاريخ 2026-03-01 [1].', en: 'The latest approved version is Procurement Procedure v3, dated 2026-03-01 [1].', from: [['إجراء المشتريات (إصدار 3)', 'الإصدار 3، معتمد بتاريخ 2026-03-01.']] },
  { ask: /أحفظ|احفظ|احط|أحط|file a training|should i file/i, ar: 'حسب دليل التصنيف [1]، يُحفظ تقرير التدريب في:\nSharedFolders/Training/Reports\nالمسؤول: مدير التدريب، ومستوى السرية 1. هذا اقتراح، والقرار للمراجع.', en: 'Per the classification guide [1], a training report is filed in:\nSharedFolders/Training/Reports\nOwner: Training Manager, level 1. This is a suggestion; a reviewer decides.', from: [['دليل تصنيف وحفظ الوثائق', 'تقرير تدريب ← SharedFolders/Training/Reports ← المسؤول: مدير التدريب.']] },
  { ask: /الشريك|partner x/i, ar: 'اتُّفق على تدريب 40 متدربًا في برنامج الصيانة الصناعية [1]. المدة غير محسومة: كتاب التوضيح يذكر 6 أشهر [2]، ومحضر الاجتماع يذكر 12 شهرًا [3].', en: 'The agreement covers 40 trainees in industrial maintenance [1]. The duration is not settled: the clarification letter says 6 months [2] and the minutes say 12 months [3].', from: [['اتفاقية تعاون مع الشريك X لتدريب الصيانة الصناعية', 'تدريب 40 متدربًا في برنامج الصيانة الصناعية.'], ['طلب توضيح مدة الاتفاقية', 'المدة 6 أشهر.'], ['محضر اجتماع مع الشريك X', 'المدة 12 شهرًا.']], flags: ['conflict'] },
  { ask: /مكافآت|المكافات|bonus/i, ar: 'مجموع المكافآت السنوية لعام 2026 هو 96,000 دينار أردني [1].', en: 'Total annual bonuses for 2026 are JOD 96,000 [1].', from: [['بيان المكافآت السنوية 2026', 'مجموع المكافآت السنوية 96,000 دينار أردني.']] },
]

const isArabic = (s: string) => /[\u0600-\u06FF]/.test(s)

function answer(u: Account, question: string): Answer {
  const ar = isArabic(question)
  if (/نتابع|متابعة|ما حدا رد|follow.?up/i.test(question)) {
    const open = followups(u).slice(0, 5)
    if (open.length)
      return {
        answer: [ar ? 'كتب ما زالت بحاجة إلى متابعة:' : 'Letters that still need follow-up:', ...open.map((f, i) => `${i + 1}. ${f.document.title} · ${f.document.correspondent ?? ''} [${i + 1}]`)].join('\n'),
        citations: open.map((f) => ({ documentId: f.document.id, title: f.document.title, status: f.document.status })), flags: ['uncertain_status'],
      }
  }
  const found = EXAMPLES.find((e) => e.ask.test(question))
  const sources = found?.from.map(([title, snippet]) => ({ doc: DOCS.find((d) => d.title === title && canRead(u, d)), snippet }))
  if (!found || !sources?.every((s) => s.doc))
    return { answer: ar ? 'لم أجد معلومات متاحة لك عن هذا الموضوع.' : 'I could not find any document you have access to that answers this question.', citations: [], flags: ['no_evidence'] }
  return {
    answer: ar ? found.ar : found.en, flags: found.flags ?? [],
    citations: sources.map(({ doc, snippet }) => ({ documentId: doc!.id, title: doc!.title, page: 1, snippet, status: doc!.status })),
  }
}

/* ---------- What changes during a demo is kept for this tab, so an upload by one role can be reviewed by another ---------- */
type StoredAction = Omit<Action, 'canReview'>
type State = { actions: StoredAction[]; audit: AuditEntry[]; users: User[]; next: number; passwords?: Record<string, string> }
const KEY = 'cavt.demo'
const suggestion = (rule: (typeof RULES)[number], title: string): Filing => ({
  title, suggestedFolder: rule.folder, department: rule.department, owner: rule.owner, level: rule.level, tags: rule.tags, guideLine: rule.guideLine, confidence: 0.86,
})
function initial(): State {
  const at = '2026-12-22T09:20:00Z'
  return {
    next: 100,
    actions: [
      { id: 3, type: 'file_document', payload: JSON.stringify(suggestion(RULES[0], 'تقرير برنامج الميكاترونكس: الدفعة 3')), proposedBy: 'rana', status: 'pending', createdAt: at },
      { id: 2, type: 'file_document', payload: JSON.stringify(suggestion(RULES[2], 'طلب إجازة موظف')), proposedBy: 'sara', status: 'pending', createdAt: at },
      { id: 1, type: 'file_document', payload: JSON.stringify(suggestion(RULES[1], 'جدول مقارنة عروض أسعار الحواسيب')), proposedBy: 'laith', status: 'pending', createdAt: at },
    ],
    audit: [{ id: 1, at, username: 'sara', action: 'action_proposed' }],
    users: DEMO_USERS.map((u, id) => ({ ...u, id })),
  }
}
function read(): State {
  try {
    return JSON.parse(sessionStorage.getItem(KEY) ?? '') as State
  } catch {
    return initial()
  }
}
export const demoAccounts = (): Account[] => read().users
export const demoPassword = (username: string) => read().passwords?.[username] ?? 'demo123'
const write = (state: State) => sessionStorage.setItem(KEY, JSON.stringify(state))

function log(state: State, u: Account, action: string) {
  state.audit.unshift({ id: ++state.next, at: new Date().toISOString(), username: u.username, action })
}

function followups(u: Account) {
  return DOCS.filter((d) => d.source === 'diwan' && d.direction === 'incoming' && d.docType === 'letter' && d.replyStatus !== 'replied' && canRead(u, d)).sort(byDate)
    .map((document) => ({ document, certainty: 'uncertain_status', overdue: false }))
}
const count = (docs: Doc[], key: (d: Doc) => string | undefined) => {
  const totals = new Map<string, number>()
  docs.forEach((d) => {
    const k = key(d)
    if (k) totals.set(k, (totals.get(k) ?? 0) + 1)
  })
  return [...totals].map(([k, n]) => ({ key: k, count: n })).sort((a, b) => b.count - a.count)
}
const byDate = (a: Doc, b: Doc) => (b.docDate ?? '').localeCompare(a.docDate ?? '')
const PARTNERS: [string, string[]][] = [['Partner X', ['الشريك X']], ['Delta Manufacturing Co.', ['شركة دلتا للتصنيع']]]
const INTERNAL = ['جميع الموظفين', 'جميع الأقسام', 'المدير العام']
const partnerName = (c: string) => PARTNERS.find(([n, a]) => n === c || a.includes(c))?.[0] ?? c

export async function demoCall(u: Session, method: string, path: string, body?: unknown): Promise<unknown> {
  const url = new URL(path, 'http://demo')
  const route = url.pathname
  const param = (k: string) => url.searchParams.get(k) ?? ''
  const state = read()
  const save = <T,>(result: T) => {
    write(state)
    return result
  }
  const mine = DOCS.filter((d) => canRead(u, d))
  await new Promise((r) => setTimeout(r, route === '/api/chat' ? 2600 : route === '/api/filing/upload' ? 1200 : 150))

  const reviews = (a: StoredAction) => u.role === 'admin' || (u.role === 'manager' && (JSON.parse(a.payload) as Filing).department === u.department)
  const pending = state.actions.filter((a) => a.status === 'pending')

  if (route === '/api/auth/login') return save(log(state, u, 'login'))
  if (route === '/api/auth/logout') return save(log(state, u, 'logout'))
  if (route === '/api/chat') {
    log(state, u, 'chat')
    return save(answer(u, (body as { message: string }).message))
  }
  if (route === '/api/documents/facets')
    return {
      sources: count(mine, (d) => d.source), departments: count(mine, (d) => d.department), statuses: count(mine, (d) => d.status),
      levels: [0, 1, 2, 3].map((key) => ({ key, count: mine.filter((d) => d.classificationLevel === key).length })).filter((l) => l.count),
    }
  if (route === '/api/documents') {
    const q = param('q').toLowerCase()
    const rows = mine.filter((d) =>
      (!q || [d.title, d.externalRef, d.correspondent].some((x) => x?.toLowerCase().includes(q))) && (!param('source') || d.source === param('source')) &&
      (!param('department') || d.department === param('department')) && (!param('status') || d.status === param('status')) &&
      (!param('level') || d.classificationLevel === Number(param('level')))).sort(byDate)
    const page = Number(param('page') || 1)
    const pageSize = Number(param('pageSize') || 12)
    return { total: rows.length, page, pageSize, rows: rows.slice((page - 1) * pageSize, page * pageSize) }
  }
  if (route.startsWith('/api/documents/')) {
    const document = mine.find((d) => d.id === route.split('/').pop())
    if (!document) throw new Error('404')
    const family = document.versionGroup ? mine.filter((d) => d.versionGroup === document.versionGroup).sort(byDate) : []
    const quotes = EXAMPLES.flatMap((e) => e.from).filter(([title]) => title === document.title)
    return { document, versions: family.map((d) => ({ ...d, current: d.id === document.id })), chunks: quotes.map(([, text], id) => ({ id, page: 1, text })) }
  }
  if (route === '/api/followups') return followups(u)
  if (route === '/api/partners') {
    const names = count(mine.filter((d) => d.source === 'diwan' && !INTERNAL.includes(d.correspondent ?? '')), (d) => d.correspondent && partnerName(d.correspondent))
    return names.map(({ key, count: n }) => {
      const docs = mine.filter((d) => d.correspondent && partnerName(d.correspondent) === key)
      return {
        name: key, aliases: PARTNERS.find(([p]) => p === key)?.[1] ?? [], documents: n, letters: docs.filter((d) => d.docType === 'letter').length,
        minutes: docs.filter((d) => d.docType === 'minutes').length, awaitingReply: followups(u).filter((f) => docs.includes(f.document)).length, lastDate: docs.sort(byDate)[0]?.docDate,
      }
    })
  }
  if (route === '/api/partners/trail')
    return { name: param('name'), documents: mine.filter((d) => d.correspondent && partnerName(d.correspondent) === param('name')).sort((a, b) => byDate(b, a)) }
  if (route === '/api/filing/rules') return RULES
  if (route === '/api/filing/upload') {
    if (u.role === 'student') throw new Error('403')
    const form = body as FormData
    const file = form.get('file') as File
    const title = String(form.get('title') ?? '') || file.name.replace(/\.[^.]+$/, '')
    const rule = RULES.find((r) => r.words.test(`${title} ${file.name}`))
    const proposal: Filing = rule ? suggestion(rule, title) : { title, suggestedFolder: 'SharedFolders/_PendingReview', department: null, owner: 'مدير ضمان الجودة', level: null, tags: [], confidence: 0.2 }
    const id = ++state.next
    state.actions.unshift({ id, type: 'file_document', payload: JSON.stringify(proposal), proposedBy: u.username, status: 'pending', createdAt: new Date().toISOString() })
    log(state, u, 'upload')
    return save({ actionId: id, title, suggestion: proposal })
  }
  if (route === '/api/actions')
    return (param('status') === 'all' ? state.actions : pending).filter((a) => a.proposedBy === u.username || reviews(a))
      .map((a) => ({ ...a, canReview: a.status === 'pending' && reviews(a) }))
  const review = route.match(/^\/api\/actions\/(\d+)\/(approve|reject)$/)
  if (review) {
    const action = state.actions.find((a) => a.id === Number(review[1]))
    if (!action || action.status !== 'pending' || !reviews(action)) throw new Error('403')
    const { note, overridePayload } = body as { note?: string; overridePayload?: Filing }
    action.status = review[2] === 'reject' ? 'rejected' : overridePayload ? 'overridden' : 'approved'
    action.reviewer = u.username
    action.reviewNote = note
    if (overridePayload) action.finalPayload = JSON.stringify(overridePayload)
    log(state, u, `action_${action.status}`)
    return save(null)
  }
  if (route === '/api/dashboard') {
    const status = (s: string) => mine.filter((d) => d.status === s).length
    const source = (s: string) => mine.filter((d) => d.source === s).length
    const open = followups(u)
    return {
      totals: { documents: mine.length, diwan: source('diwan'), folders: source('folder'), uploads: source('upload'), approved: status('approved'), drafts: status('draft'), superseded: status('superseded'), unconfirmed: status('unknown') },
      byDepartment: count(mine, (d) => d.department), followups: { total: open.length, confirmed: 0, overdue: 0 },
      approvals: { toReview: pending.filter(reviews).length, mine: pending.filter((a) => a.proposedBy === u.username).length },
      recentDocuments: [...mine].sort(byDate).slice(0, 6), recentActivity: (u.role === 'admin' ? state.audit : state.audit.filter((a) => a.username === u.username)).slice(0, 6),
    }
  }
  if (u.role !== 'admin') throw new Error('403')
  if (route === '/api/audit') return state.audit
  if (route === '/api/metrics') return { answers: state.audit.filter((a) => a.action === 'chat').length, users: new Set(state.audit.map((a) => a.username)).size }
  if (route === '/api/admin/system') {
    const n = (action: string) => state.audit.filter((a) => a.action === action).length
    return { ai: { up: false, ms: 0 }, documents: DOCS.length, unclassified: DOCS.filter((d) => !d.department).length, chunks: 0, users: state.users.length, pendingActions: pending.length, last24h: { logins: n('login'), failedLogins: 0, questions: n('chat') } }
  }
  if (route.startsWith('/api/admin/users')) {
    if (method === 'GET') return { departments: DEPARTMENTS, roles: ['admin', 'manager', 'employee', 'student'] satisfies Role[], users: state.users }
    const input = body as UserInput
    const id = Number(route.split('/')[4])
    const { password, ...fields } = input
    const username = input.username ?? state.users.find((x) => x.id === id)?.username ?? ''
    if (password) state.passwords = { ...state.passwords, [username]: password }
    if (method === 'PUT') state.users = state.users.map((x) => (x.id === id ? { ...x, ...fields, username: x.username } : x))
    else state.users.push({ ...fields, username, id: ++state.next })
    log(state, u, method === 'PUT' ? 'user_updated' : 'user_created')
    return save(null)
  }
  throw new Error('404')
}
