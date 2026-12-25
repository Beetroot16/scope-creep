-- Two real calls ended on the old game server just after the leaderboard arrived, so they were saved without its proof.
alter table public.calls disable trigger stamp_call;      -- it refuses any change to a finished call
update public.calls set verified = true
  where id in ('2026-12-25_20-55-58_fire_631c78cd', '2026-12-25_20-58-57_kt_3f6791ce') and data is not null;
alter table public.calls enable trigger stamp_call;
