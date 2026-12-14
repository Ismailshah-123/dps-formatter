BEGIN;

CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL, 
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);

-- Running upgrade  -> 0001

CREATE TABLE tenants (
    id UUID NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    slug VARCHAR(63) NOT NULL, 
    status VARCHAR(20) NOT NULL, 
    ai_mode VARCHAR(10) NOT NULL, 
    retention_hours INTEGER NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_tenants_ai_mode CHECK (ai_mode in ('off','private','managed')), 
    CONSTRAINT ck_tenants_slug CHECK (slug ~ '^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$'), 
    CONSTRAINT ck_tenants_status CHECK (status in ('active','suspended','offboarding')), 
    CONSTRAINT ck_tenants_retention CHECK (retention_hours between 1 and 720), 
    UNIQUE (slug)
);

CREATE TABLE audit_events (
    id BIGSERIAL NOT NULL, 
    tenant_id UUID NOT NULL, 
    actor_user_id UUID, 
    action VARCHAR(80) NOT NULL, 
    target_type VARCHAR(40), 
    target_id VARCHAR(64), 
    metadata_json JSONB NOT NULL, 
    prev_hash VARCHAR(64) NOT NULL, 
    hash VARCHAR(64) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_audit_events_tenant_id ON audit_events (tenant_id);

CREATE TABLE centres (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    name VARCHAR(200) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    CONSTRAINT uq_centres_tenant_name UNIQUE (tenant_id, name)
);

CREATE INDEX ix_centres_tenant_id ON centres (tenant_id);

CREATE TABLE users (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    email VARCHAR(320) NOT NULL, 
    display_name VARCHAR(200) NOT NULL, 
    password_hash TEXT, 
    status VARCHAR(20) NOT NULL, 
    mfa_enabled BOOLEAN NOT NULL, 
    failed_logins INTEGER NOT NULL, 
    locked_until TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_users_status CHECK (status in ('invited','active','disabled')), 
    CONSTRAINT ck_users_email_lower CHECK (email = lower(email)), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    CONSTRAINT uq_users_tenant_email UNIQUE (tenant_id, email)
);

CREATE INDEX ix_users_tenant_id ON users (tenant_id);

CREATE TABLE batches (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    centre_id UUID, 
    created_by UUID, 
    label VARCHAR(120) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(centre_id) REFERENCES centres (id) ON DELETE SET NULL, 
    FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_batches_tenant_id ON batches (tenant_id);

CREATE TABLE memberships (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    centre_id UUID, 
    role VARCHAR(20) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_memberships_role CHECK (role in ('org_owner','org_admin','centre_manager','formatter','approver','teacher','auditor')), 
    FOREIGN KEY(centre_id) REFERENCES centres (id) ON DELETE CASCADE, 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_memberships_centre_id ON memberships (centre_id);

CREATE INDEX ix_memberships_tenant_id ON memberships (tenant_id);

CREATE INDEX ix_memberships_user_id ON memberships (user_id);

CREATE TABLE profiles (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    centre_id UUID, 
    name VARCHAR(120) NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(centre_id) REFERENCES centres (id) ON DELETE SET NULL, 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    CONSTRAINT uq_profiles_tenant_name UNIQUE (tenant_id, name)
);

CREATE INDEX ix_profiles_tenant_id ON profiles (tenant_id);

CREATE TABLE profile_versions (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    profile_id UUID NOT NULL, 
    version INTEGER NOT NULL, 
    status VARCHAR(12) NOT NULL, 
    rules_json JSONB NOT NULL, 
    content_hash VARCHAR(64) NOT NULL, 
    created_by UUID, 
    approved_by UUID, 
    approved_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_profile_versions_approver CHECK (status = 'draft' or approved_by is not null or status = 'in_review'), 
    CONSTRAINT ck_profile_versions_status CHECK (status in ('draft','in_review','approved','active','retired')), 
    FOREIGN KEY(approved_by) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(profile_id) REFERENCES profiles (id) ON DELETE CASCADE, 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    CONSTRAINT uq_profile_versions_profile_version UNIQUE (profile_id, version)
);

CREATE INDEX ix_profile_versions_profile_id ON profile_versions (profile_id);

CREATE INDEX ix_profile_versions_tenant_id ON profile_versions (tenant_id);

CREATE TABLE jobs (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    batch_id UUID, 
    created_by UUID, 
    profile_version_id UUID, 
    status VARCHAR(24) NOT NULL, 
    label VARCHAR(120) NOT NULL, 
    source_key TEXT, 
    source_sha256 VARCHAR(64), 
    output_key TEXT, 
    output_sha256 VARCHAR(64), 
    report_json JSONB, 
    engine_version VARCHAR(20), 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE, 
    deleted_at TIMESTAMP WITH TIME ZONE, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_jobs_status CHECK (status in ('uploaded','scanning','inspecting','analyzing','awaiting_review','formatting','validating','awaiting_approval','complete','needs_manual_review','failed','expired','deleted')), 
    FOREIGN KEY(batch_id) REFERENCES batches (id) ON DELETE CASCADE, 
    FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL, 
    FOREIGN KEY(profile_version_id) REFERENCES profile_versions (id), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_jobs_batch_id ON jobs (batch_id);

CREATE INDEX ix_jobs_tenant_id ON jobs (tenant_id);

CREATE FUNCTION app_current_tenant() RETURNS uuid
        LANGUAGE sql STABLE AS
        $$ SELECT NULLIF(current_setting('app.tenant_id', true), '')::uuid $$;

CREATE FUNCTION resolve_tenant_by_slug(p_slug text) RETURNS uuid
        LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS
        $$ SELECT id FROM tenants WHERE slug = p_slug AND status = 'active' $$;

REVOKE ALL ON FUNCTION resolve_tenant_by_slug(text) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION resolve_tenant_by_slug(text) TO exam_app;

GRANT EXECUTE ON FUNCTION app_current_tenant() TO exam_app;

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON tenants
           USING (id = app_current_tenant()) WITH CHECK (id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE ON tenants TO exam_app;

ALTER TABLE centres ENABLE ROW LEVEL SECURITY;

ALTER TABLE centres FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON centres
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON centres TO exam_app;

ALTER TABLE users ENABLE ROW LEVEL SECURITY;

ALTER TABLE users FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON users
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON users TO exam_app;

ALTER TABLE memberships ENABLE ROW LEVEL SECURITY;

ALTER TABLE memberships FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON memberships
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON memberships TO exam_app;

ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;

ALTER TABLE profiles FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON profiles
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON profiles TO exam_app;

ALTER TABLE profile_versions ENABLE ROW LEVEL SECURITY;

ALTER TABLE profile_versions FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON profile_versions
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON profile_versions TO exam_app;

ALTER TABLE batches ENABLE ROW LEVEL SECURITY;

ALTER TABLE batches FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON batches
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON batches TO exam_app;

ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;

ALTER TABLE jobs FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON jobs
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON jobs TO exam_app;

ALTER TABLE queue_outbox ENABLE ROW LEVEL SECURITY;

ALTER TABLE queue_outbox FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON queue_outbox
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON queue_outbox TO exam_app;

ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;

ALTER TABLE audit_events FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON audit_events
                USING (tenant_id = app_current_tenant())
                WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT ON audit_events TO exam_app;

GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO exam_app;

CREATE FUNCTION forbid_mutation() RETURNS trigger LANGUAGE plpgsql AS
        $$ BEGIN RAISE EXCEPTION 'table %% is append-only', TG_TABLE_NAME; END $$;

CREATE TRIGGER audit_events_append_only BEFORE UPDATE OR DELETE ON audit_events
                     FOR EACH ROW EXECUTE FUNCTION forbid_mutation();

CREATE FUNCTION profile_version_guard() RETURNS trigger LANGUAGE plpgsql AS
        $$ BEGIN
          IF OLD.status <> 'draft' AND
             (NEW.rules_json IS DISTINCT FROM OLD.rules_json
              OR NEW.content_hash IS DISTINCT FROM OLD.content_hash
              OR NEW.version IS DISTINCT FROM OLD.version) THEN
            RAISE EXCEPTION 'profile version %% is immutable once it leaves draft', OLD.id;
          END IF;
          RETURN NEW;
        END $$;

CREATE TRIGGER profile_versions_immutable BEFORE UPDATE ON profile_versions
           FOR EACH ROW EXECUTE FUNCTION profile_version_guard();

INSERT INTO alembic_version (version_num) VALUES ('0001') RETURNING alembic_version.version_num;

-- Running upgrade 0001 -> 0002

ALTER TABLE users ADD COLUMN mfa_secret_ciphertext TEXT;

CREATE TABLE auth_sessions (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    user_id UUID NOT NULL, 
    token_hash VARCHAR(64) NOT NULL, 
    csrf_hash VARCHAR(64) NOT NULL, 
    mfa_verified BOOLEAN DEFAULT false NOT NULL, 
    expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
    revoked_at TIMESTAMP WITH TIME ZONE, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
    UNIQUE (token_hash)
);

CREATE INDEX ix_auth_sessions_user_id ON auth_sessions (user_id);

CREATE INDEX ix_auth_sessions_expires_at ON auth_sessions (expires_at);

CREATE INDEX ix_auth_sessions_tenant_id ON auth_sessions (tenant_id);

ALTER TABLE auth_sessions ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON auth_sessions
                  USING (tenant_id = app_current_tenant())
                  WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON auth_sessions TO exam_app;

CREATE FUNCTION resolve_session_tenant(p_token_hash text) RETURNS uuid
                 LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public
                 AS $$ SELECT tenant_id FROM auth_sessions
                       WHERE token_hash = p_token_hash AND revoked_at IS NULL
                         AND expires_at > now() LIMIT 1 $$;

REVOKE ALL ON FUNCTION resolve_session_tenant(text) FROM PUBLIC;

GRANT EXECUTE ON FUNCTION resolve_session_tenant(text) TO exam_app;

UPDATE alembic_version SET version_num='0002' WHERE alembic_version.version_num = '0001';

-- Running upgrade 0002 -> 0003

CREATE TABLE tenant_ai_consents (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    mode VARCHAR(10) NOT NULL, 
    granted BOOLEAN NOT NULL, 
    terms_version VARCHAR(40) NOT NULL, 
    actor_user_id UUID NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_ai_consent_mode CHECK (mode in ('private','managed')), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    FOREIGN KEY(actor_user_id) REFERENCES users (id)
);

CREATE INDEX ix_tenant_ai_consents_tenant_id ON tenant_ai_consents (tenant_id);

ALTER TABLE tenant_ai_consents ENABLE ROW LEVEL SECURITY;

ALTER TABLE tenant_ai_consents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON tenant_ai_consents
                  USING (tenant_id = app_current_tenant())
                  WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT ON tenant_ai_consents TO exam_app;

CREATE TRIGGER tenant_ai_consents_append_only BEFORE UPDATE OR DELETE
                  ON tenant_ai_consents FOR EACH ROW EXECUTE FUNCTION forbid_mutation();

CREATE TABLE ai_usage_budgets (
    tenant_id UUID NOT NULL, 
    period_start TIMESTAMP WITH TIME ZONE NOT NULL, 
    token_limit BIGINT NOT NULL, 
    tokens_reserved BIGINT DEFAULT '0' NOT NULL, 
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (tenant_id, period_start), 
    CONSTRAINT ck_ai_budget_limit_nonnegative CHECK (token_limit >= 0), 
    CONSTRAINT ck_ai_budget_reserved_nonnegative CHECK (tokens_reserved >= 0), 
    CONSTRAINT ck_ai_budget_within_limit CHECK (tokens_reserved <= token_limit), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE
);

CREATE INDEX ix_ai_usage_budgets_tenant_id ON ai_usage_budgets (tenant_id);

ALTER TABLE ai_usage_budgets ENABLE ROW LEVEL SECURITY;

ALTER TABLE ai_usage_budgets FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON ai_usage_budgets
                  USING (tenant_id = app_current_tenant())
                  WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE ON ai_usage_budgets TO exam_app;

UPDATE alembic_version SET version_num='0003' WHERE alembic_version.version_num = '0002';

-- Running upgrade 0003 -> 0004

ALTER TABLE tenant_ai_consents ADD COLUMN event_no BIGINT;

CREATE SEQUENCE tenant_ai_consents_event_no_seq OWNED BY tenant_ai_consents.event_no;

ALTER TABLE tenant_ai_consents ALTER COLUMN event_no SET DEFAULT nextval('tenant_ai_consents_event_no_seq');

UPDATE tenant_ai_consents SET event_no = nextval('tenant_ai_consents_event_no_seq') WHERE event_no IS NULL;

ALTER TABLE tenant_ai_consents ALTER COLUMN event_no SET NOT NULL;

ALTER TABLE tenant_ai_consents ADD CONSTRAINT uq_tenant_ai_consents_event_no UNIQUE (event_no);

GRANT USAGE, SELECT ON SEQUENCE tenant_ai_consents_event_no_seq TO exam_app;

UPDATE alembic_version SET version_num='0004' WHERE alembic_version.version_num = '0003';

-- Running upgrade 0004 -> 0005

CREATE TABLE queue_outbox (
    id UUID NOT NULL, 
    tenant_id UUID NOT NULL, 
    job_id UUID NOT NULL, 
    event_type VARCHAR(40) DEFAULT 'job.process' NOT NULL, 
    published_at TIMESTAMP WITH TIME ZONE, 
    attempts INTEGER DEFAULT '0' NOT NULL, 
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
    PRIMARY KEY (id), 
    CONSTRAINT ck_queue_outbox_event_type CHECK (event_type = 'job.process'), 
    FOREIGN KEY(tenant_id) REFERENCES tenants (id) ON DELETE CASCADE, 
    FOREIGN KEY(job_id) REFERENCES jobs (id) ON DELETE CASCADE
);

CREATE INDEX ix_queue_outbox_tenant_id ON queue_outbox (tenant_id);

CREATE INDEX ix_queue_outbox_job_id ON queue_outbox (job_id);

ALTER TABLE queue_outbox ENABLE ROW LEVEL SECURITY;

ALTER TABLE queue_outbox FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON queue_outbox USING (tenant_id = app_current_tenant()) WITH CHECK (tenant_id = app_current_tenant());

GRANT SELECT, INSERT, UPDATE, DELETE ON queue_outbox TO exam_app;

UPDATE alembic_version SET version_num='0005' WHERE alembic_version.version_num = '0004';

-- Running upgrade 0005 -> 0006

ALTER TABLE queue_outbox ADD COLUMN next_attempt_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE queue_outbox ADD COLUMN last_error_code VARCHAR(64);

CREATE INDEX ix_queue_outbox_pending_due ON queue_outbox (tenant_id, published_at, next_attempt_at, created_at);

ALTER TABLE queue_outbox ADD CONSTRAINT ck_queue_outbox_attempts_nonnegative CHECK (attempts >= 0);

UPDATE alembic_version SET version_num='0006' WHERE alembic_version.version_num = '0005';

-- Running upgrade 0006 -> 0007

ALTER TABLE jobs ADD COLUMN processing_lease_owner VARCHAR(80);

ALTER TABLE jobs ADD COLUMN processing_lease_expires_at TIMESTAMP WITH TIME ZONE;

ALTER TABLE jobs ADD COLUMN processing_attempts INTEGER DEFAULT '0' NOT NULL;

ALTER TABLE jobs ADD CONSTRAINT ck_jobs_processing_attempts_nonnegative CHECK (processing_attempts >= 0);

CREATE INDEX ix_jobs_expired_processing_leases ON jobs (tenant_id, status, processing_lease_expires_at);

UPDATE alembic_version SET version_num='0007' WHERE alembic_version.version_num = '0006';

-- Running upgrade 0007 -> 0008

ALTER TABLE jobs ADD COLUMN processing_output_key TEXT;

UPDATE alembic_version SET version_num='0008' WHERE alembic_version.version_num = '0007';

COMMIT;

