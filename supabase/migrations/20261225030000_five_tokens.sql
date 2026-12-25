-- A new player gets 5 tokens instead of 15. A call still costs one.
alter table public.players alter column tokens set default 5;
update public.players set tokens = greatest(tokens - 10, 0);      -- those who already joined: 5, less the calls they have made
