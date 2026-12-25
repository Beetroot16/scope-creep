-- The global leaderboard: each player's best score on every call, added up. Calls players made up do not count.

-- A player's own sign-in may save a call, so a score counts only when a game server of ours sent it. A server proves
-- itself with a secret made from its Sarvam key (backend/team.py); only the secret's hash is kept here.
create table public.game_servers (proof_hash text primary key, note text not null);
insert into public.game_servers values ('3eb11f8351b23fc1ddd00eb26d5e2427d9a2627bb7fec100d203987f5df0889b', 'The team''s Sarvam key');
alter table public.game_servers enable row level security;
revoke all on public.game_servers from anon, authenticated;

alter table public.calls add column verified boolean not null default false;
alter table public.calls disable trigger stamp_call;
update public.calls set verified = true where data is not null;      -- all played before there was anything to win
alter table public.calls enable trigger stamp_call;

drop function public.finish_call(text, jsonb);
-- Save how a call went, once. True if it is saved, now or by an earlier try.
create function public.finish_call(call_id text, call_data jsonb, proof text default null) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if jsonb_typeof(call_data) is distinct from 'object' or octet_length(call_data::text) > 3000000 then
    raise exception 'That is not a call';
  end if;
  update public.calls set data = call_data,
    verified = exists (select 1 from public.game_servers where proof_hash = encode(sha256(convert_to(coalesce(proof, ''), 'UTF8')), 'hex'))
    where id = call_id and tester = auth.uid() and data is null;
  return found or exists (select 1 from public.calls where id = call_id and tester = auth.uid() and data is not null);
end $$;

-- The best 100, and the person asking wherever they stand. Others see a first name and an initial, never an email.
create function public.leaderboard() returns table (place bigint, name text, points bigint, won bigint, played bigint, team boolean, me boolean)
language sql stable security definer set search_path = '' as $$
  with best as (
    select tester, scenario, max(score) as score, bool_or(won) as won, count(*) as played
    from public.calls where verified and score is not null and not public_link and scenario not like 'own-%' group by tester, scenario
  ), totals as (
    select tester, sum(score)::bigint as points, count(*) filter (where best.won) as won, sum(played)::bigint as played from best group by tester
  ), board as (
    select rank() over (order by t.points desc, t.won desc) as place,
           coalesce(a.name, left(split_part(n.full_name, ' ', 1), 20) || coalesce(' ' || nullif(left(split_part(n.full_name, ' ', 2), 1), '') || '.', '')) as name,
           t.points, t.won, t.played, a.name is not null as team, t.tester = auth.uid() as me
    from totals t join auth.users u on u.id = t.tester
    left join public.admins a on a.email = lower(u.email)
    left join public.players p on p.id = t.tester
    cross join lateral (select coalesce(p.name, nullif(trim(u.raw_user_meta_data ->> 'full_name'), ''), 'Player') as full_name) n
  )
  select * from board where place <= 100 or me order by place, name limit 150;
$$;

revoke execute on function public.finish_call(text, jsonb, text), public.leaderboard() from public, anon;
grant execute on function public.finish_call(text, jsonb, text), public.leaderboard() to authenticated;
