-- Enforce the booking/payment release gate at the database boundary.
-- Admin UI checks are useful feedback, but must not be the only guard.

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
