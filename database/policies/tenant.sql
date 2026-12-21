-- FastAPI and Celery set transaction-local context, never from a request body.
-- These tables must live in a server-only schema unreachable by PostgREST.
DO $$
DECLARE
    tbl text;
    field text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['profiles','sessions','projects','authorization_records','scans',
        'analysis_artifacts','scan_events','tool_runs','findings','finding_evidence',
        'finding_reviews','reports','report_findings','report_exports','ai_usage_records',
        'audit_logs','notifications']
    LOOP
        field := CASE WHEN tbl = 'profiles' THEN 'id' ELSE 'owner_id' END;
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tbl);
        EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',tbl);
        EXECUTE format('CREATE POLICY tenant ON %I USING (current_setting(''vx.service'',true) = ''yes'' OR %I = nullif(current_setting(''vx.owner'',true),'''')::uuid)',tbl,field);
    END LOOP;
END $$;
