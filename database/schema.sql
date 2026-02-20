-- TaskPilot: начальная схема БД (PostgreSQL)
-- Выполнить один раз: psql -U user -d taskpilot -f database/schema.sql
-- Или через клиент: создать БД taskpilot, затем выполнить этот файл.

CREATE TABLE IF NOT EXISTS tasks (
    id          BIGSERIAL PRIMARY KEY,
    creator_id  BIGINT NOT NULL,
    text        TEXT NOT NULL,
    deadline    TIMESTAMPTZ,
    is_recurring BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_tasks_creator_id ON tasks (creator_id);
CREATE INDEX IF NOT EXISTS idx_tasks_deadline ON tasks (deadline) WHERE deadline IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_tasks_creator_recurring ON tasks (creator_id, is_recurring);

COMMENT ON TABLE tasks IS 'Задачи: creator_id = Telegram user id';

-- Коды входа на веб-дашборд (бот выдаёт код, пользователь вводит на сайте)
CREATE TABLE IF NOT EXISTS link_codes (
    code       VARCHAR(10) PRIMARY KEY,
    creator_id BIGINT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_link_codes_expires ON link_codes (expires_at);
