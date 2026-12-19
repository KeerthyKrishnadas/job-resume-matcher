CREATE TABLE IF NOT EXISTS students (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP);
--> statement-breakpoint
CREATE TABLE IF NOT EXISTS reports (id SERIAL PRIMARY KEY, student TEXT NOT NULL REFERENCES students(id) ON DELETE CASCADE, role TEXT NOT NULL, score INTEGER NOT NULL, created TEXT NOT NULL, result TEXT NOT NULL);
--> statement-breakpoint
CREATE INDEX IF NOT EXISTS reports_student ON reports(student,id DESC);
ALTER TABLE reports ADD COLUMN IF NOT EXISTS pair_key TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS reports_by_pair ON reports(student,pair_key);

