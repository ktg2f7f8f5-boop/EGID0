-- EGID0: atomic consultation booking with resource-scoped concurrency control.
-- Additive branch migration. Apply to Staging only after schema/RLS review.
ALTER TABLE public.bookings
  ADD COLUMN IF NOT EXISTS service_type text NOT NULL DEFAULT 'consultation',
  ADD COLUMN IF NOT EXISTS resource_key text;

ALTER TABLE public.bookings
  DROP CONSTRAINT IF EXISTS bookings_service_type_nonempty,
  ADD CONSTRAINT bookings_service_type_nonempty
    CHECK (length(btrim(service_type)) BETWEEN 2 AND 120) NOT VALID;

ALTER TABLE public.bookings
  VALIDATE CONSTRAINT bookings_service_type_nonempty;

CREATE INDEX IF NOT EXISTS bookings_expert_start_active_idx
  ON public.bookings (expert_user_id, starts_at)
  WHERE expert_user_id IS NOT NULL AND booking_status NOT IN ('cancelled');

CREATE INDEX IF NOT EXISTS bookings_resource_start_active_idx
  ON public.bookings (service_type, resource_key, starts_at)
  WHERE expert_user_id IS NULL AND booking_status NOT IN ('cancelled');

CREATE OR REPLACE FUNCTION public.create_booking_atomic(
  p_starts_at timestamptz,
  p_duration_minutes integer DEFAULT 60,
  p_expert_user_id uuid DEFAULT NULL,
  p_service_type text DEFAULT 'consultation',
  p_resource_key text DEFAULT NULL,
  p_commission_rate numeric DEFAULT 15
)
RETURNS public.bookings
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, private, auth, pg_temp
AS $function$
DECLARE
  v_actor uuid := auth.uid();
  v_lock_key text;
  v_resource_key text;
  v_booking public.bookings%ROWTYPE;
BEGIN
  IF v_actor IS NULL THEN
    RAISE EXCEPTION 'Authenticated client required' USING ERRCODE = 'insufficient_privilege';
  END IF;
  IF p_starts_at IS NULL OR p_starts_at <= now() THEN
    RAISE EXCEPTION 'A future booking start time is required' USING ERRCODE = 'invalid_parameter_value';
  END IF;
  IF p_duration_minutes IS NULL OR p_duration_minutes NOT BETWEEN 15 AND 240 THEN
    RAISE EXCEPTION 'Booking duration must be between 15 and 240 minutes' USING ERRCODE = 'check_violation';
  END IF;
  IF p_service_type IS NULL OR length(btrim(p_service_type)) NOT BETWEEN 2 AND 120 THEN
    RAISE EXCEPTION 'A valid service type is required' USING ERRCODE = 'invalid_parameter_value';
  END IF;
  IF p_expert_user_id IS NOT NULL AND NOT EXISTS (
    SELECT 1 FROM public.user_roles ur
    WHERE ur.user_id = p_expert_user_id AND ur.role = 'expert'
  ) THEN
    RAISE EXCEPTION 'Selected booking expert does not have an active expert role'
      USING ERRCODE = 'check_violation';
  END IF;
  IF p_commission_rate IS NULL OR p_commission_rate NOT BETWEEN 0 AND 100 THEN
    RAISE EXCEPTION 'Commission rate must be between 0 and 100' USING ERRCODE = 'check_violation';
  END IF;

  IF p_expert_user_id IS NOT NULL THEN
    v_lock_key := 'expert:' || p_expert_user_id::text;
  ELSE
    v_resource_key := COALESCE(NULLIF(btrim(p_resource_key), ''), btrim(p_service_type));
    v_lock_key := 'egid-resource:' || lower(btrim(p_service_type)) || ':' || lower(v_resource_key);
  END IF;

  -- Serialize all bookings for the same resource; overlap is checked inside
  -- the same transaction, so concurrent requests cannot both pass the check.
  PERFORM pg_advisory_xact_lock(hashtext(v_lock_key), hashtext('egid-booking-v1'));

  IF EXISTS (
    SELECT 1
    FROM public.bookings b
    WHERE b.starts_at < p_starts_at + make_interval(mins => p_duration_minutes)
      AND b.starts_at + make_interval(mins => b.duration_minutes) > p_starts_at
      AND COALESCE(b.booking_status, 'requested') NOT IN ('cancelled', 'rejected')
      AND COALESCE(b.payment_status, '') <> 'rejected'
      AND (
        (p_expert_user_id IS NOT NULL AND b.expert_user_id = p_expert_user_id)
        OR
        (p_expert_user_id IS NULL AND b.expert_user_id IS NULL
          AND lower(b.service_type) = lower(btrim(p_service_type))
          AND COALESCE(lower(NULLIF(b.resource_key, '')), lower(b.service_type)) = lower(v_resource_key))
      )
  ) THEN
    RAISE EXCEPTION 'Requested booking time conflicts with an existing active booking'
      USING ERRCODE = 'exclusion_violation';
  END IF;

  INSERT INTO public.bookings (
    client_user_id, expert_user_id, starts_at, duration_minutes,
    commission_rate, payment_status, booking_status, service_type, resource_key
  ) VALUES (
    v_actor, p_expert_user_id, p_starts_at, p_duration_minutes,
    p_commission_rate, 'awaiting_transfer', 'requested', p_service_type,
    CASE WHEN p_expert_user_id IS NULL THEN v_resource_key ELSE NULL END
  )
  RETURNING * INTO v_booking;

  RETURN v_booking;
END;
$function$;

REVOKE ALL ON FUNCTION public.create_booking_atomic(timestamptz,integer,uuid,text,text,numeric) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.create_booking_atomic(timestamptz,integer,uuid,text,text,numeric) TO authenticated;

COMMENT ON FUNCTION public.create_booking_atomic(timestamptz,integer,uuid,text,text,numeric) IS
  'Atomic booking creation. Serializes by expert or EGID service resource and rejects overlapping active intervals.';
