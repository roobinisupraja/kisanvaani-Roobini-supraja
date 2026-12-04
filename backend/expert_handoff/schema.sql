-- Apply with the dataset owner after provisioning kisanvaani_assistant.
CREATE TABLE IF NOT EXISTS public.escalation_tickets (
    ticket_id uuid PRIMARY KEY,
    farmer_id text NOT NULL REFERENCES public.farmers(farmer_id),
    district text NOT NULL,
    question text NOT NULL CHECK (length(btrim(question)) BETWEEN 1 AND 1500),
    language text NOT NULL CHECK (language IN ('en','hi','mr','te','ta','hi-en')),
    category text NOT NULL,
    assigned_expert_id text REFERENCES public.staff(staff_id),
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence) = 'array'),
    safety_reason text NOT NULL,
    priority text NOT NULL CHECK (priority IN ('NORMAL','HIGH')),
    status text NOT NULL CHECK (status IN ('PENDING','ASSIGNED','IN_REVIEW','ANSWERED','CLOSED')),
    created_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    expert_response text CHECK (length(btrim(expert_response)) BETWEEN 1 AND 3000),
    resolved_at timestamptz,
    CONSTRAINT escalation_assignment_consistent CHECK (
        (status = 'PENDING') = (assigned_expert_id IS NULL)
    ),
    CONSTRAINT escalation_resolution_consistent CHECK (
        (status IN ('ANSWERED','CLOSED')) = (expert_response IS NOT NULL)
        AND (expert_response IS NULL) = (resolved_at IS NULL)
    )
);

CREATE INDEX IF NOT EXISTS escalation_farmer_recent ON public.escalation_tickets(farmer_id, created_at DESC);
CREATE INDEX IF NOT EXISTS escalation_district_recent ON public.escalation_tickets(district, created_at DESC);
CREATE INDEX IF NOT EXISTS escalation_expert_recent ON public.escalation_tickets(assigned_expert_id, created_at DESC);

CREATE TABLE IF NOT EXISTS public.escalation_events (
    event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id uuid NOT NULL REFERENCES public.escalation_tickets(ticket_id) ON DELETE CASCADE,
    actor_id text NOT NULL,
    old_status text,
    new_status text NOT NULL,
    assigned_expert_id text,
    occurred_at timestamptz NOT NULL DEFAULT statement_timestamp()
);
CREATE INDEX IF NOT EXISTS escalation_event_ticket ON public.escalation_events(ticket_id,event_id);

ALTER TABLE public.escalation_tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.escalation_events ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS ticket_read ON public.escalation_tickets;
CREATE POLICY ticket_read ON public.escalation_tickets FOR SELECT TO kisanvaani_assistant USING (
    (current_setting('kisanvaani.role', true) = 'farmer'
        AND farmer_id = current_setting('kisanvaani.subject', true))
    OR (current_setting('kisanvaani.role', true) = 'field_officer'
        AND district = current_setting('kisanvaani.district', true))
    OR (current_setting('kisanvaani.role', true) = 'expert'
        AND assigned_expert_id = current_setting('kisanvaani.subject', true)
        AND EXISTS (SELECT FROM public.staff s WHERE s.staff_id = assigned_expert_id
             AND s.role = 'expert' AND category = ANY(s.domains)
             AND (s.district IS NULL OR s.district = escalation_tickets.district)))
    OR current_setting('kisanvaani.role', true) = 'admin'
);
DROP POLICY IF EXISTS ticket_insert ON public.escalation_tickets;
CREATE POLICY ticket_insert ON public.escalation_tickets FOR INSERT TO kisanvaani_assistant WITH CHECK (
    current_setting('kisanvaani.role', true) = 'farmer'
    AND farmer_id = current_setting('kisanvaani.subject', true)
    AND district = current_setting('kisanvaani.district', true)
    AND status IN ('PENDING', 'ASSIGNED')
);
DROP POLICY IF EXISTS ticket_update ON public.escalation_tickets;
CREATE POLICY ticket_update ON public.escalation_tickets FOR UPDATE TO kisanvaani_assistant USING (
    current_setting('kisanvaani.role', true) = 'admin'
    OR (current_setting('kisanvaani.role', true) = 'expert'
        AND assigned_expert_id = current_setting('kisanvaani.subject', true))
) WITH CHECK (
    current_setting('kisanvaani.role', true) = 'admin'
    OR (current_setting('kisanvaani.role', true) = 'expert'
        AND assigned_expert_id = current_setting('kisanvaani.subject', true))
);
DROP POLICY IF EXISTS event_read ON public.escalation_events;
CREATE POLICY event_read ON public.escalation_events FOR SELECT TO kisanvaani_assistant USING (
    EXISTS (SELECT FROM public.escalation_tickets t WHERE t.ticket_id = escalation_events.ticket_id)
);

CREATE OR REPLACE FUNCTION public.enforce_escalation_transition() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog AS $$
DECLARE
    actor_role text := current_setting('kisanvaani.role', true);
BEGIN
    IF NEW.assigned_expert_id IS NOT NULL AND NOT EXISTS (
        SELECT FROM public.staff s WHERE s.staff_id = NEW.assigned_expert_id AND s.role = 'expert'
            AND NEW.category = ANY(s.domains) AND (s.district IS NULL OR s.district = NEW.district)
            AND (CASE WHEN NEW.language = 'hi-en' THEN 'hi' ELSE NEW.language END) = ANY(s.languages)
    ) THEN
        RAISE EXCEPTION 'Expert scope or language mismatch' USING ERRCODE = '23514';
    END IF;
    IF TG_OP = 'INSERT' THEN
        RETURN NEW;
    END IF;

    IF actor_role = 'admin' AND OLD.status IN ('PENDING','ASSIGNED','IN_REVIEW')
        AND NEW.status = 'ASSIGNED' AND NEW.assigned_expert_id IS DISTINCT FROM OLD.assigned_expert_id THEN
        NULL;
    ELSIF NEW.assigned_expert_id IS NOT DISTINCT FROM OLD.assigned_expert_id AND (
        (actor_role = 'expert' AND OLD.status = 'ASSIGNED' AND NEW.status = 'IN_REVIEW')
        OR (actor_role = 'expert' AND OLD.status IN ('ASSIGNED','IN_REVIEW') AND NEW.status = 'ANSWERED')
        OR (actor_role IN ('expert','admin') AND OLD.status = 'ANSWERED' AND NEW.status = 'CLOSED')
    ) THEN
        NULL;
    ELSE
        RAISE EXCEPTION 'Invalid ticket transition' USING ERRCODE = '23514';
    END IF;
    IF NEW.status = 'ANSWERED' THEN
        NEW.resolved_at := statement_timestamp();
    ELSE
        NEW.resolved_at := OLD.resolved_at;
        IF NEW.expert_response IS DISTINCT FROM OLD.expert_response THEN
            RAISE EXCEPTION 'Expert response is immutable' USING ERRCODE = '23514';
        END IF;
    END IF;
    NEW.updated_at := statement_timestamp();
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.audit_escalation_transition() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
BEGIN
    INSERT INTO public.escalation_events(ticket_id, actor_id, old_status, new_status, assigned_expert_id)
    VALUES (NEW.ticket_id, current_setting('kisanvaani.subject', true),
            CASE WHEN TG_OP = 'UPDATE' THEN OLD.status END, NEW.status, NEW.assigned_expert_id);
    RETURN NULL;
END;
$$;
REVOKE ALL ON FUNCTION public.audit_escalation_transition() FROM PUBLIC;

DROP TRIGGER IF EXISTS escalation_transition ON public.escalation_tickets;
CREATE TRIGGER escalation_transition BEFORE INSERT OR UPDATE ON public.escalation_tickets
FOR EACH ROW EXECUTE FUNCTION public.enforce_escalation_transition();
DROP TRIGGER IF EXISTS escalation_audit ON public.escalation_tickets;
CREATE TRIGGER escalation_audit AFTER INSERT OR UPDATE ON public.escalation_tickets
FOR EACH ROW EXECUTE FUNCTION public.audit_escalation_transition();

GRANT SELECT ON public.escalation_tickets, public.escalation_events TO kisanvaani_assistant;
GRANT INSERT (ticket_id, farmer_id, district, question, language, category, assigned_expert_id,
    evidence, safety_reason, priority, status) ON public.escalation_tickets TO kisanvaani_assistant;
GRANT UPDATE (assigned_expert_id, status, expert_response) ON public.escalation_tickets TO kisanvaani_assistant;
