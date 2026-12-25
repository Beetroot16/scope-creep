-- Who talked, when, and on exactly which code.
-- Testers can start a call and finish it once. Nobody can edit or delete one through the API.

create table public.testers (
  email  text primary key check (email = lower(email)),
  name   text not null,
  github text
);

create table public.calls (
  id           text primary key,
  tester       uuid not null references auth.users (id),
  tester_name  text not null,
  started_at   timestamptz not null,          -- the database's clock, not the tester's
  finished_at  timestamptz,
  commit_sha   text not null check (commit_sha ~ '^[0-9a-f]{40}$'),
  code         jsonb not null,                -- commit, branch, message, repo
  scenario     text not null,
  public_link  boolean not null default false, -- the player was a guest of the tester
  ended        text,
  won          boolean,
  score        integer,
  duration_s   numeric,
  cost_rs      numeric,
  tokens       integer,
  data         jsonb                           -- the whole call: turns, result, coaching note, usage
);
create index on public.calls (finished_at);
create index on public.calls (commit_sha);
create index on public.calls (tester);

create function public.is_tester() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.testers where email = lower(auth.jwt() ->> 'email'));
$$;

-- Identity and times come from the database, whatever the client sends.
create function public.stamp_call() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    new.tester := auth.uid();
    select name into new.tester_name from public.testers where email = lower(auth.jwt() ->> 'email');
    new.started_at := now();
    new.commit_sha := new.code ->> 'commit';
    return new;
  end if;
  if old.data is not null then
    raise exception 'A finished call cannot be changed';
  end if;
  new.finished_at := now();
  new.ended       := new.data ->> 'ended';
  new.won         := (new.data -> 'result' ->> 'won')::boolean;
  new.score       := (new.data -> 'result' ->> 'score')::integer;
  new.duration_s  := (new.data ->> 'duration_s')::numeric;
  new.cost_rs     := (new.data -> 'totals' ->> 'cost_rs')::numeric;
  new.tokens      := (new.data -> 'totals' ->> 'tokens')::integer;
  return new;
end $$;
create trigger stamp_call before insert or update on public.calls for each row execute function public.stamp_call();

-- One row per turn, for SQL questions. Read from calls.data, so the two cannot disagree.
create view public.turns with (security_invoker = true) as
  select c.id as call_id, c.tester_name, c.commit_sha, c.scenario, c.started_at,
         (t ->> 'turn')::integer as turn, t ->> 'heard' as player_said, t -> 'lines' as character_said,
         (t ->> 'mood_change')::integer as mood_change, (t ->> 'meter')::integer as meter,
         t -> 'offer' as offer, (t ->> 'reply_delay_s')::numeric as reply_delay_s
  from public.calls c cross join lateral jsonb_array_elements(c.data -> 'turns') t;

alter table public.testers enable row level security;
alter table public.calls enable row level security;
revoke all on public.testers, public.calls, public.turns from anon, authenticated;
grant select on public.testers, public.calls, public.turns to authenticated;
grant insert (id, scenario, code, public_link) on public.calls to authenticated;
grant update (data) on public.calls to authenticated;

create policy "testers see the team" on public.testers for select to authenticated using (public.is_tester());
create policy "testers see every call" on public.calls for select to authenticated using (public.is_tester());
create policy "testers start their own calls" on public.calls for insert to authenticated
  with check (public.is_tester() and tester = auth.uid());
create policy "testers finish their own calls" on public.calls for update to authenticated
  using (public.is_tester() and tester = auth.uid()) with check (tester = auth.uid());

-- Audio: a private bucket. Files are <tester id>/<call id>.ogg and are never replaced.
insert into storage.buckets (id, name, public, file_size_limit) values ('calls', 'calls', false, 52428800);
create policy "testers hear every call" on storage.objects for select to authenticated
  using (bucket_id = 'calls' and public.is_tester());
create policy "testers upload audio of their own calls" on storage.objects for insert to authenticated
  with check (bucket_id = 'calls' and exists (
    select 1 from public.calls c where c.tester = auth.uid() and storage.objects.name = auth.uid()::text || '/' || c.id || '.ogg'));
