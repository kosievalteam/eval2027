-- 대상: Supabase 프로젝트 kosievalteam's Project(ryrhtvaeutqejdekpari). 이 앱의 표·함수 이름은 모두 eval2027_ 로 시작함
-- 자료 적재용 1회성 함수. <TOKEN>을 임의의 긴 문자열로 바꿔 실행 → tools/push_supabase.py 실행 → 맨 아래 정리 구문 실행
create table public.eval2027_private_seed_token (token text primary key);
alter table public.eval2027_private_seed_token enable row level security;
revoke all on public.eval2027_private_seed_token from anon, authenticated;
insert into public.eval2027_private_seed_token values ('<TOKEN>');
create or replace function public.eval2027_seed_upload(tok text, kind text, payload jsonb) returns int
language plpgsql security definer set search_path = '' as $$
declare n int := 0; r jsonb;
begin
  if not exists (select 1 from public.eval2027_private_seed_token where token = tok) then raise exception 'denied'; end if;
  if kind = 'meta' then
    insert into public.eval2027_app_meta(key, value) select k, v from jsonb_each(payload) as e(k, v)
      on conflict (key) do update set value = excluded.value, updated_at = now();
    get diagnostics n = row_count;
  elsif kind = 'programs' then
    for r in select * from jsonb_array_elements(payload) loop
      insert into public.eval2027_programs(id, ministry, name, data) values (r->>'id', r->>'ministry', r->>'name', r)
        on conflict (id) do update set ministry = excluded.ministry, name = excluded.name, data = excluded.data, updated_at = now();
      n := n + 1;
    end loop;
  end if;
  return n;
end $$;
grant execute on function public.eval2027_seed_upload(text, text, jsonb) to anon;

-- ===== 적재가 끝나면 반드시 실행 =====
-- drop function if exists public.eval2027_seed_upload(text, text, jsonb);
-- drop table if exists public.eval2027_private_seed_token;
