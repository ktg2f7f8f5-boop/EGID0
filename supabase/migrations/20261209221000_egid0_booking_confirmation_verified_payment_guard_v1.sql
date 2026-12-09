-- Enforce the booking/payment release gate at the database boundary.
-- Admin UI checks are useful feedback, but must not be the only guard.
--
-- The booking-side FOR SHARE lock serializes confirmation against payment
-- status changes. This companion trigger prevents a verified payment from
-- being downgraded or detached after its booking has been confirmed.

create or replace function private.enforce_booking_confirmation_requires_verified_payment()
returns trigger
language plpgsql
security invoker
set search_path = pg_catalog
as $$
begin
  if new.booking_status = 'confirmed' then
    if new.payment_status is distinct from 'verified' then
      raise exception 'booking_requires_verified_payment'
        using errcode = '23514';
    end if;

    perform 1
      from public.payments p
     where p.booking_id = new.id
       and p.status = 'verified'
     for share;

    if not found then
      raise exception 'booking_requires_verified_payment'
        using errcode = '23514';
    end if;
  end if;

  return new;
end;
$$;

revoke all on function private.enforce_booking_confirmation_requires_verified_payment() from public, anon, authenticated;

drop trigger if exists bookings_require_verified_payment_before_confirmation on public.bookings;
create trigger bookings_require_verified_payment_before_confirmation
before update of booking_status, payment_status
on public.bookings
for each row
execute function private.enforce_booking_confirmation_requires_verified_payment();

create or replace function private.prevent_verified_payment_revocation_for_confirmed_booking()
returns trigger
language plpgsql
security invoker
set search_path = pg_catalog
as $$
begin
  if old.booking_id is not null
     and exists (
       select 1
         from public.bookings b
        where b.id = old.booking_id
          and b.booking_status = 'confirmed'
     )
     and (
       new.status is distinct from 'verified'
       or new.booking_id is distinct from old.booking_id
     )
  then
    raise exception 'confirmed_booking_requires_verified_payment'
      using errcode = '23514';
  end if;

  return new;
end;
$$;

revoke all on function private.prevent_verified_payment_revocation_for_confirmed_booking() from public, anon, authenticated;

drop trigger if exists payments_preserve_confirmed_booking_verification on public.payments;
create trigger payments_preserve_confirmed_booking_verification
before update of status, booking_id
on public.payments
for each row
execute function private.prevent_verified_payment_revocation_for_confirmed_booking();


create or replace function private.prevent_verified_payment_deletion_for_confirmed_booking()
returns trigger
language plpgsql
security invoker
set search_path = pg_catalog
as $$
begin
  if old.booking_id is not null
     and old.status = 'verified'
     and exists (
       select 1
         from public.bookings b
        where b.id = old.booking_id
          and b.booking_status = 'confirmed'
     )
  then
    raise exception 'confirmed_booking_requires_verified_payment'
      using errcode = '23514';
  end if;

  return old;
end;
$$;

revoke all on function private.prevent_verified_payment_deletion_for_confirmed_booking() from public, anon, authenticated;

drop trigger if exists payments_preserve_confirmed_booking_verification_on_delete on public.payments;
create trigger payments_preserve_confirmed_booking_verification_on_delete
before delete
on public.payments
for each row
execute function private.prevent_verified_payment_deletion_for_confirmed_booking();
