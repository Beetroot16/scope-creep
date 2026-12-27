-- Run against a disposable, migrated Supabase test database. Rolls back every fixture.
begin;
insert into auth.users (id, email, raw_user_meta_data) values
 ('11111111-1100-4400-8100-100000000001','caller1@example.test','{"full_name":"Caller One"}'),
 ('11111111-1100-4400-8100-100000000002','caller2@example.test','{"full_name":"Caller Two"}');
insert into public.game_servers values (encode(sha256(convert_to('local-test-only','UTF8')), 'hex'), 'temporary test server');
set local role authenticated;
set local request.jwt.claim.sub = '11111111-1100-4400-8100-100000000001';
set local request.jwt.claim.email = 'caller1@example.test';
do $$
declare
  code jsonb = jsonb_build_object('commit', repeat('a',40));
  ticket text = repeat('x', 48);
begin
  assert (public.my_account()->>'tokens')::int = 5;
  perform public.reserve_call('opening', 'pm', code, false, ticket);
  assert (public.my_account()->>'tokens')::int = 4;
  assert not public.settle_call('opening', repeat('y',48), false);
  assert public.settle_call('opening',ticket,false);
  assert public.settle_call('opening',ticket,false);
  assert not public.settle_call('opening',ticket,true);
  assert (public.my_account()->>'tokens')::int = 5;
  assert (select play_tokens = 0 from public.my_calls() where id='opening');
  perform public.reserve_call('real', 'pm', code, false, ticket);
  assert public.settle_call('real',ticket,true);
  assert public.settle_call('real',ticket,true);
  assert not public.settle_call('real',ticket,false);
  assert (public.my_account()->>'tokens')::int = 4;
  assert public.finish_call('real','{"ended":"deal","shown":{"kind":"number"},"result":{"meter":69,"turns":5,"words":54,"ask":{"words":12},"score":200,"points":79,"won":true,"deal":42,"carry":"42 days"}}', 'local-test-only');
  assert (select points=79 and won=1 from public.leaderboard() where me);
  assert (select won and deal=42 from public.my_campaign() where scenario='pm');
  perform public.reserve_call('practice','pm',code,false,ticket);
  assert public.settle_call('practice',ticket,true);
  assert public.finish_call('practice','{"ended":"deal","shown":{"kind":"number"},"result":{"score":270,"points":100,"practice":true,"won":true}}','local-test-only');
  assert (select points=79 and played=1 from public.leaderboard() where me);
  assert (select practice and verified and reason='deal' and score=270 from public.my_history() where id='practice');
  assert (select not practice and verified and score=200 from public.my_history() where id='real');
  assert (select reason='startup_failed' and play_tokens=0 from public.my_history() where id='opening');
  perform public.reserve_call('fake','founder',code,false,ticket);
  assert public.settle_call('fake',ticket,true);
  assert public.finish_call('fake','{"ended":"deal","shown":{"kind":"number"},"result":{"score":275,"points":100,"won":true}}');
  assert (select count(*)=1 from public.my_campaign());
  assert (select not verified from public.my_history() where id='fake');
  assert (select points=79 from public.leaderboard() where me);
  assert (select count(*)=1 from public.my_recent_skills());
  assert (select id='real' and turns=5 and meter=69 and words=54 and ask_words=12 and recognised is null
          from public.my_recent_skills());
  perform public.reserve_call('crash','pm',code,false,ticket);
end $$;
reset role;
update public.call_holds set expires_at=now()-interval '1 second' where call_id='crash';
set local role authenticated;
do $$
begin
  assert (public.my_account()->>'tokens')::int=2;
  assert (public.my_account()->>'tokens')::int=2;
  assert not public.settle_call('crash',repeat('x',48),true);
end $$;
set local request.jwt.claim.sub = '11111111-1100-4400-8100-100000000002';
set local request.jwt.claim.email = 'caller2@example.test';
do $$
begin
  assert (public.my_account()->>'tokens')::int=5;
  assert not public.settle_call('real',repeat('x',48),true);
  assert not exists (select from public.my_campaign());
  assert not exists (select from public.my_calls());
  assert not exists (select from public.my_history());
  assert not exists (select from public.my_recent_skills());
  perform public.reserve_call('classic','guitar',jsonb_build_object('commit', repeat('b',40)),false,repeat('z',48));
  assert public.settle_call('classic',repeat('z',48),true);
  assert public.finish_call('classic','{"ended":"deal","shown":{"kind":"number"},"result":{"score":275,"won":true}}','local-test-only');
  assert (select points=100 and won=1 and played=1 from public.leaderboard() where me);
  perform public.reserve_call('safety','it',jsonb_build_object('commit',repeat('c',40)),false,repeat('z',48));
  assert public.settle_call('safety',repeat('z',48),true);
  assert public.finish_call('safety','{"ended":"harm","result":{"score":0,"won":false}}','local-test-only');
  assert (select points=100 and played=1 from public.leaderboard() where me);
  assert not exists (select from public.my_campaign());
  perform public.reserve_call('scam','kyc',jsonb_build_object('commit',repeat('c',40)),false,repeat('z',48));
  assert public.settle_call('scam',repeat('z',48),true);
  assert public.finish_call('scam','{"ended":"hung_up","shown":{"kind":"refuse"},"result":{"score":100,"won":true,"skills":{"recognised":false,"refused":true}}}','local-test-only');
  assert (select recognised=false and won=true from public.my_recent_skills() where id='scam');
  assert (select count(*)=2 from public.my_recent_skills());
end $$;
rollback;
