-- Work from the same signed-in, server-verified results on every device.
-- Only compact evidence for the six skills crosses the wire, never call text.
create function public.my_recent_skills() returns table (
  id text, scenario text, started_at timestamptz, kind text, won boolean,
  meter integer, turns integer, words integer, ask_words integer, recognised boolean)
language sql stable security definer set search_path = '' as $$
  select c.id, c.scenario, c.started_at, c.data #>> '{shown,kind}', c.won,
         (c.data #>> '{result,meter}')::integer, (c.data #>> '{result,turns}')::integer,
         (c.data #>> '{result,words}')::integer, (c.data #>> '{result,ask,words}')::integer,
         (c.data #>> '{result,skills,recognised}')::boolean
    from public.calls c
    where c.tester=auth.uid() and c.verified and not c.public_link and c.score is not null
      and c.ended not in ('harm','unverified','startup_failed','error')
      and c.data #>> '{result,practice}' is distinct from 'true'
      and c.data #>> '{shown,kind}' in ('number','persuade','refuse','stall')
    order by c.started_at desc, c.id desc limit 30;
$$;
revoke execute on function public.my_recent_skills() from public, anon;
grant execute on function public.my_recent_skills() to authenticated;
