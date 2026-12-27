-- Reserve with the existing atomic debit. Only a successfully played opening
-- makes it permanent. Old servers can continue inserting calls during rollout.
create table public.call_holds (
  call_id text primary key references public.calls(id),
  owner_id uuid not null references auth.users(id),
  ticket_hash bytea not null,
  state text not null default 'held' check (state in ('held','played','refunded')),
  expires_at timestamptz not null default (clock_timestamp() + interval '3 minutes')
);
create index on public.call_holds(owner_id, expires_at) where state='held';
alter table public.call_holds enable row level security;
revoke all on public.call_holds from public, anon, authenticated;

-- Changing the payment on an unfinished reservation must not finish the call.
create or replace trigger stamp_call before insert or update of data on public.calls
  for each row execute function public.stamp_call();

create function public.refund_hold(held_id text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  update public.call_holds set state='refunded'
    where call_id=held_id and owner_id=auth.uid() and state='held';
  if found then
    update public.calls set play_tokens=0 where id=held_id and tester=auth.uid() and play_tokens=1;
    if found then
      update public.players set tokens=tokens+1 where id=auth.uid();
    end if;
  end if;
end $$;
revoke execute on function public.refund_hold(text) from public, anon, authenticated;

-- Recover holds left by crashed servers on the player's next account read,
-- including the read performed on every new call by stamp_call().
create or replace function public.my_account() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  me public.players;
  admin_name text;
  expired text;
begin
  if auth.uid() is null then
    raise exception 'Sign in with Google first.';
  end if;
  for expired in select call_id from public.call_holds
    where owner_id=auth.uid() and state='held' and expires_at <= clock_timestamp()
    order by call_id for update
  loop
    perform public.refund_hold(expired);
  end loop;
  insert into public.players (id,email,name)
    select id,lower(email),left(coalesce(nullif(trim(raw_user_meta_data->>'full_name'),''),
                                        nullif(trim(raw_user_meta_data->>'name'),''),'Player'),80)
    from auth.users where id=auth.uid() on conflict (id) do nothing;
  select * into me from public.players where id=auth.uid();
  select name into admin_name from public.admins where email=lower(auth.jwt()->>'email');
  return jsonb_build_object('id',me.id,'name',coalesce(admin_name,me.name),'admin',admin_name is not null,
                            'tokens',case when admin_name is null then me.tokens end);
end $$;

create function public.reserve_call(call_id text, scenario_id text, version_info jsonb, is_public boolean, ticket text)
returns timestamptz language plpgsql security definer set search_path = '' as $$
declare started timestamptz;
begin
  if auth.uid() is null or coalesce(length(ticket),0) < 32 then
    raise exception 'Invalid reservation';
  end if;
  insert into public.calls(id,scenario,code,public_link) values (call_id,scenario_id,version_info,is_public)
    returning started_at into started;
  insert into public.call_holds(call_id,owner_id,ticket_hash)
    values (call_id,auth.uid(),sha256(convert_to(ticket,'UTF8')));
  return started;
end $$;

-- The ticket stays on the server. Only its hash is stored. Retrying the same
-- settlement is safe and cannot refund a confirmed call or confirm a refund.
create function public.settle_call(held_id text, ticket text, played boolean) returns boolean
language plpgsql security definer set search_path = '' as $$
declare hold public.call_holds;
begin
  select * into hold from public.call_holds
    where call_id=held_id and owner_id=auth.uid() and ticket_hash=sha256(convert_to(ticket,'UTF8'))
    for update;
  if not found or played is null then return false; end if;
  if hold.state <> 'held' then return (hold.state='played')=played; end if;
  if played and hold.expires_at > clock_timestamp() then
    update public.call_holds set state='played' where call_id=held_id;
    return true;
  end if;
  perform public.refund_hold(held_id);
  return not played;
end $$;

-- Never admit a browser-written score or an unconfirmed reservation into the campaign.
create or replace function public.finish_call(call_id text, call_data jsonb, proof text default null) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if jsonb_typeof(call_data) is distinct from 'object' or octet_length(call_data::text)>3000000 then
    raise exception 'That is not a call';
  end if;
  update public.calls set data=call_data,
    verified=exists(select from public.game_servers where proof_hash=encode(sha256(convert_to(coalesce(proof,''),'UTF8')),'hex'))
      and not exists(select from public.call_holds h where h.call_id=$1 and h.state<>'played')
    where id=$1 and tester=auth.uid() and data is null;
  return found or exists(select from public.calls where id=$1 and tester=auth.uid() and data is not null);
end $$;

-- A persistent win unlocks a level. Only the latest completed call supplies its history.
create function public.my_campaign() returns table (
  id text, scenario text, started_at timestamptz, won boolean, score integer, deal integer, carry text, commitments jsonb)
language sql stable security definer set search_path = '' as $$
  select distinct on (c.scenario) c.id, c.scenario, c.started_at,
    bool_or(c.won) over (partition by c.scenario), max(c.score) over (partition by c.scenario),
    (c.data->'result'->>'deal')::integer,
    concat_ws(' ', nullif(c.data->'result'->>'carry',''), nullif(c.data->'debrief'->>'carry','')),
    coalesce(c.data->'result'->'commitments','[]'::jsonb)
  from public.calls c where c.tester=auth.uid() and c.verified and not c.public_link and c.score is not null
    and c.scenario in ('pm','founder','client','it') and c.ended not in ('harm','unverified')
    and c.data->'result'->>'practice' is distinct from 'true'
  order by c.scenario,c.started_at desc,c.id desc;
$$;

-- Keep raw scores in profiles. For old records without points, use the original
-- scenario's scoring range on read, without rewriting any historical call.
create or replace function public.leaderboard()
returns table (place bigint, name text, points bigint, won bigint, played bigint, team boolean, me boolean)
language sql stable security definer set search_path = '' as $$
  with eligible as (
    select c.*, case
      when c.scenario in ('chai','pm','founder','client','guitar','leave','kt','genshin','cafe','bank','salary') then 275
      when c.scenario='insurance' then 245
      when c.scenario in ('arrest','kyc','bijli') then 230
      when c.scenario='comingout' then 215
      when c.scenario in ('toilet','flight') then 185
      when c.scenario in ('it','hover','doodh','crush','anime','stranger','exam','kandepohe') then 195
      else 205 end as maximum
    from public.calls c where c.verified and c.score is not null and not c.public_link and c.scenario not like 'own-%'
      and coalesce(c.ended,'') not in ('harm','unverified')
      and c.data->'result'->>'practice' is distinct from 'true'
  ), best as (
    select e.tester, e.scenario, bool_or(e.won) as won, count(*) as played,
      max(least(100,greatest(0,coalesce((e.data->'result'->>'points')::integer,
          case when e.won then 50+round(50.0*greatest(0,e.score-100)/(e.maximum-100))::integer
               else least(49,round(e.score*.7)::integer) end)))) as score
    from eligible e group by e.tester,e.scenario
  ), totals as (
    select tester,sum(score)::bigint as points,count(*) filter (where best.won) as won,sum(played)::bigint as played
    from best group by tester
  ), board as (
    select rank() over (order by t.points desc,t.won desc) as place,
      coalesce(a.name,left(split_part(n.full_name,' ',1),20) || coalesce(' ' || nullif(left(split_part(n.full_name,' ',2),1),'') || '.','')) as name,
      t.points,t.won,t.played,a.name is not null as team,t.tester=auth.uid() as me
    from totals t join auth.users u on u.id=t.tester
    left join public.admins a on a.email=lower(u.email)
    left join public.players p on p.id=t.tester
    cross join lateral (select coalesce(p.name,nullif(trim(u.raw_user_meta_data->>'full_name'),''),'Player') as full_name) n
  )
  select * from board where place <= 100 or me order by place,name limit 150;
$$;

revoke execute on function public.reserve_call(text,text,jsonb,boolean,text),
  public.settle_call(text,text,boolean),public.my_campaign() from public,anon;
grant execute on function public.reserve_call(text,text,jsonb,boolean,text),
  public.settle_call(text,text,boolean),public.my_campaign() to authenticated;

-- Keep the existing my_calls contract for clients still running the previous
-- build. New profiles distinguish practice from ranked attempts, even on reload.
create function public.my_history() returns table (
  id text, scenario text, title text, caller text, started_at timestamptz, saved boolean,
  won boolean, score integer, duration_s numeric, play_tokens integer, verdict text, carry text,
  details boolean, verified boolean, practice boolean, reason text)
language sql stable security definer set search_path = '' as $$
  select m.id,m.scenario,m.title,m.caller,m.started_at,m.saved,m.won,m.score,m.duration_s,
         m.play_tokens,m.verdict,m.carry,m.details,c.verified,
         coalesce(c.data->'result'->>'practice'='true',false),
         case when h.state='refunded' then 'startup_failed' else c.ended end
  from public.my_calls() m join public.calls c on c.id=m.id
    left join public.call_holds h on h.call_id=m.id
  where c.tester=auth.uid() order by m.started_at desc,m.id desc;
$$;
revoke execute on function public.my_history() from public,anon;
grant execute on function public.my_history() to authenticated;
