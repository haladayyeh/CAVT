-- هيكل قاعدة بيانات CAVT (SQLite). كل جدول معه شرح بسيط.
PRAGMA foreign_keys = ON;

-- 1) المستخدمون: مين بيسجل دخول ودوره وقسمه. الصلاحيات بتجي من هون، مش من نص السؤال.
CREATE TABLE users (
    id          TEXT PRIMARY KEY,                         -- U1 ... U8
    name        TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('موظف', 'مدير', 'طالب', 'أدمن')),
    department  TEXT                                      -- فاضي للطالب والأدمن
);

-- 2) الوثائق: صف واحد لكل وثيقة، فيه معلوماتها (مش نصها).
--    قسم أو مستوى فاضي (NULL) = وثيقة غير مصنّفة: ممنوعة على الكل ما عدا الأدمن.
CREATE TABLE documents (
    id              TEXT PRIMARY KEY,                     -- D01 ... / F01 ...
    title           TEXT NOT NULL,
    source_system   TEXT NOT NULL CHECK (source_system IN ('DIWAN', 'SharedFolders')),
    department      TEXT,
    level           INTEGER CHECK (level IS NULL OR level BETWEEN 0 AND 3),   -- 0 عام .. 3 مقيّد
    status          TEXT CHECK (status IS NULL OR status IN ('معتمد', 'مسودة', 'مُلغى', 'غير مؤكد')),
    version         INTEGER,
    supersedes      TEXT REFERENCES documents(id) DEFERRABLE INITIALLY DEFERRED,  -- الوثيقة الي بتلغيها
    doc_date        TEXT,
    owner           TEXT,
    language        TEXT NOT NULL CHECK (language IN ('ar', 'en')),
    format          TEXT NOT NULL CHECK (format IN ('docx', 'pdf-text', 'pdf-scan')),
    doc_type        TEXT,
    file_path       TEXT NOT NULL UNIQUE,
    tags            TEXT,
    -- للديوان فقط:
    direction       TEXT,                                 -- وارد / صادر / محضر / تعميم
    counterparty    TEXT,                                 -- الجهة
    ref_no          TEXT,                                 -- رقم الكتاب مثل IN/2026/0046
    in_reply_to     TEXT,                                 -- رقم الكتاب الي بيرد عليه
    in_reply_to_doc TEXT REFERENCES documents(id) DEFERRABLE INITIALLY DEFERRED,  -- نفسه بس كرقم وثيقة
    -- للوثائق الي رفعها موظف على مجلد جديد:
    uploaded_by     TEXT REFERENCES users(id),
    review_state    TEXT NOT NULL DEFAULT 'approved' CHECK (review_state IN ('approved', 'pending_review'))
);
CREATE INDEX idx_documents_access ON documents (department, level, status);
CREATE INDEX idx_documents_reply  ON documents (in_reply_to_doc);

-- 3) القطع: نص كل وثيقة مقسوم لقطع صغيرة (بتتعبّى بالمرحلة 2).
--    ما بنكرر الصلاحيات هون، بنجيبها من جدول documents وقت البحث.
--    هيك لو انغيّر مستوى سرية وثيقة، قطعها كلها بتتبعه تلقائياً.
CREATE TABLE chunks (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id    TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_no  INTEGER NOT NULL,
    text      TEXT NOT NULL,
    UNIQUE (doc_id, chunk_no)
);

-- 4) سجل الأمان: كل بحث وكل محاولة وصول (مسموحة أو مرفوضة) بتنسجل.
CREATE TABLE audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    at        TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    user_id   TEXT NOT NULL REFERENCES users(id),
    action    TEXT NOT NULL,                              -- search / open / propose ...
    query     TEXT,
    doc_id    TEXT,
    allowed   INTEGER NOT NULL CHECK (allowed IN (0, 1))
);

-- 5) الطلبات المعلّقة: النظام ما بنقل ولا بصنّف شي بنفسه. بيكتب "طلب"، والأدمن بيوافق أو بيرفض.
CREATE TABLE pending_requests (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at           TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    requested_by         TEXT NOT NULL REFERENCES users(id),
    doc_id               TEXT NOT NULL REFERENCES documents(id),
    action               TEXT NOT NULL CHECK (action IN ('classify', 'move', 'approve_folder')),
    proposed_department  TEXT,
    proposed_folder      TEXT,
    proposed_level       INTEGER CHECK (proposed_level IS NULL OR proposed_level BETWEEN 0 AND 3),
    proposed_owner       TEXT,
    reason               TEXT,
    status               TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by          TEXT REFERENCES users(id),
    reviewed_at          TEXT
);
