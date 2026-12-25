-- Anyone with a Google account may play. A new player gets 15 tokens and a call costs one. Admins play free
-- and see every call; players see only their own, and only what the game showed them: never cost or model usage.

drop policy "testers see the team" on public.testers;
drop policy "testers see every call" on public.calls;
drop policy "testers start their own calls" on public.calls;
drop policy "testers finish their own calls" on public.calls;
drop policy "testers hear every call" on storage.objects;
drop policy "testers upload audio of their own calls" on storage.objects;
drop policy "testers see balances" on public.balances;
drop policy "testers enter balances" on public.balances;
drop function public.is_tester();

alter table public.testers rename to admins;
delete from public.admins where name not in ('Vishrut', 'Ria', 'Dhruv');      -- everyone else is a player now

create function public.is_admin() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.admins where email = lower(auth.jwt() ->> 'email'));
$$;

create table public.players (
  id        uuid primary key references auth.users (id) on delete cascade,
  email     text not null,
  name      text not null,
  tokens    integer not null default 15 check (tokens >= 0),
  joined_at timestamptz not null default now()
);

alter table public.calls add column play_tokens integer not null default 0;      -- what the player paid. calls.tokens is model usage

-- Who is signed in. The first time, this opens their account.
create function public.my_account() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  me public.players;
  admin_name text;
begin
  if auth.uid() is null then
    raise exception 'Sign in with Google first.';
  end if;
  insert into public.players (id, email, name)
    select id, lower(email), left(coalesce(nullif(trim(raw_user_meta_data ->> 'full_name'), ''), nullif(trim(raw_user_meta_data ->> 'name'), ''), 'Player'), 80)
    from auth.users where id = auth.uid()
    on conflict (id) do nothing;
  select * into me from public.players where id = auth.uid();
  select name into admin_name from public.admins where email = lower(auth.jwt() ->> 'email');
  return jsonb_build_object('id', me.id, 'name', coalesce(admin_name, me.name), 'admin', admin_name is not null,
                            'tokens', case when admin_name is null then me.tokens end);      -- null: no limit
end $$;

-- Identity, times and the price come from the database, whatever the client sends.
create or replace function public.stamp_call() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  me jsonb;
begin
  if tg_op = 'INSERT' then
    if new.id !~ '^[A-Za-z0-9_-]{1,120}$' or octet_length(new.scenario) > 100 or octet_length(new.code::text) > 5000 then
      raise exception 'That is not a call';
    end if;
    me := public.my_account();
    new.tester := auth.uid();
    new.tester_name := me ->> 'name';
    new.started_at := now();
    new.commit_sha := new.code ->> 'commit';
    new.play_tokens := 0;
    if not (me ->> 'admin')::boolean then
      new.public_link := false;
      new.play_tokens := 1;
      update public.players set tokens = tokens - 1 where id = auth.uid() and tokens > 0;      -- one step, so two calls cannot share a token
      if not found then
        raise exception 'You have no tokens left.';
      end if;
    end if;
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

-- Save how a call went, once. True if it is saved, now or by an earlier try.
create function public.finish_call(call_id text, call_data jsonb) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if jsonb_typeof(call_data) is distinct from 'object' or octet_length(call_data::text) > 3000000 then
    raise exception 'That is not a call';
  end if;
  update public.calls set data = call_data where id = call_id and tester = auth.uid() and data is null;
  return found or exists (select 1 from public.calls where id = call_id and tester = auth.uid() and data is not null);
end $$;

-- The signed-in player's calls, newest first. data.shown is what the page showed them (backend/server.py).
create function public.my_calls() returns table (id text, scenario text, title text, caller text, started_at timestamptz, saved boolean,
                                                 won boolean, score integer, duration_s numeric, play_tokens integer, verdict text, carry text, details boolean)
language sql stable security definer set search_path = '' as $$
  select c.id, c.scenario, c.data -> 'shown' ->> 'title', c.data -> 'shown' ->> 'caller', c.started_at, c.data is not null,
         c.won, c.score, c.duration_s, c.play_tokens, c.data -> 'result' ->> 'verdict',
         concat_ws(' ', nullif(c.data -> 'shown' -> 'result' ->> 'carry', ''), nullif(c.data -> 'shown' -> 'debrief' ->> 'carry', '')),
         coalesce(jsonb_typeof(c.data -> 'shown') = 'object', false)
  from public.calls c where c.tester = auth.uid() and not c.public_link order by c.started_at desc limit 500;
$$;

create function public.my_call(call_id text) returns jsonb
language sql stable security definer set search_path = '' as $$
  select data -> 'shown' from public.calls where id = call_id and tester = auth.uid();
$$;

create function public.is_my_recording(path text) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.calls where tester = auth.uid() and path = auth.uid()::text || '/' || id || '.ogg');
$$;

create or replace function public.stamp_balance() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  select name into new.entered_by from public.admins where email = lower(auth.jwt() ->> 'email');
  new.entered_at := now();
  return new;
end $$;

alter table public.players enable row level security;
revoke all on public.players from anon, authenticated;
grant select on public.players to authenticated;
revoke update on public.calls from authenticated;
revoke update (data) on public.calls from authenticated;      -- only through finish_call

revoke execute on function public.my_account(), public.finish_call(text, jsonb), public.my_calls(), public.my_call(text), public.is_my_recording(text), public.is_admin() from public, anon;
grant execute on function public.my_account(), public.finish_call(text, jsonb), public.my_calls(), public.my_call(text), public.is_my_recording(text), public.is_admin() to authenticated;

create policy "admins see the admins" on public.admins for select to authenticated using (public.is_admin());
create policy "admins see players" on public.players for select to authenticated using (public.is_admin());
create policy "admins see every call" on public.calls for select to authenticated using (public.is_admin());
create policy "players start their own calls" on public.calls for insert to authenticated with check (tester = auth.uid());
create policy "admins see balances" on public.balances for select to authenticated using (public.is_admin());
create policy "admins enter balances" on public.balances for insert to authenticated with check (public.is_admin());
create policy "admins hear every call, players their own" on storage.objects for select to authenticated
  using (bucket_id = 'calls' and (public.is_admin() or public.is_my_recording(name)));
create policy "players upload audio of their own calls" on storage.objects for insert to authenticated
  with check (bucket_id = 'calls' and public.is_my_recording(name));
