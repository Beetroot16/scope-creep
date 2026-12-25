-- The Sarvam balance, as somebody read it off Sarvam's billing page. Sarvam has no way to ask for it.
-- The dashboard subtracts the cost of calls made since the latest entry for the same key.
create table public.balances (
  id          bigint generated always as identity primary key,
  credits_rs  numeric not null check (credits_rs >= 0 and credits_rs < 100000000),
  key_id      text not null check (key_id ~ '^[0-9a-f]{12}$'),   -- a fingerprint, never the key
  entered_by  text not null,
  entered_at  timestamptz not null
);

create function public.stamp_balance() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  select name into new.entered_by from public.testers where email = lower(auth.jwt() ->> 'email');
  new.entered_at := now();
  return new;
end $$;
create trigger stamp_balance before insert on public.balances for each row execute function public.stamp_balance();

alter table public.balances enable row level security;
revoke all on public.balances from anon, authenticated;
grant select on public.balances to authenticated;
grant insert (credits_rs, key_id) on public.balances to authenticated;
create policy "testers see balances" on public.balances for select to authenticated using (public.is_tester());
create policy "testers enter balances" on public.balances for insert to authenticated with check (public.is_tester());
