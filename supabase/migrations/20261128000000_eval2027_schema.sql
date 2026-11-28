-- 2027년 성과평가 관리(Supabase 프로젝트 eval2027, 2026.11.28 적용분과 같음)
-- 자료(app_meta·programs)와 평가보고서 초안(drafts). 로그인한 구성원(@kosi.re.kr 또는 allowed_emails)만 읽기·초안 쓰기
create table public.allowed_emails (
  email text primary key check (email = lower(email)),
  note text,
  added_at timestamptz not null default now()
);
alter table public.allowed_emails enable row level security;   -- 정책 없음: 브라우저에서 읽기·쓰기 불가(관리자는 SQL로 관리)

create or replace function public.is_member_email(e text) returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce(lower(e) like '%@kosi.re.kr', false)
      or exists (select 1 from public.allowed_emails a where a.email = lower(e));
$$;
create or replace function public.is_member() returns boolean
language sql stable security definer set search_path = '' as $$
  select public.is_member_email(auth.jwt() ->> 'email');
$$;
revoke all on function public.is_member_email(text) from public, anon;
grant execute on function public.is_member() to authenticated;

-- 가입 제한: 구성원이 아닌 이메일은 가입 자체를 거부
create or replace function public.guard_signup() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_member_email(new.email) then
    raise exception '가입할 수 없는 이메일입니다(@kosi.re.kr 또는 등록된 이메일만 가능)';
  end if;
  return new;
end $$;
create trigger guard_signup before insert on auth.users for each row execute function public.guard_signup();

create table public.app_meta (key text primary key, value jsonb not null, updated_at timestamptz not null default now());
create table public.programs (
  id text primary key, ministry text not null, name text not null, data jsonb not null,
  updated_at timestamptz not null default now()
);
create table public.drafts (
  program_id text primary key references public.programs(id) on delete cascade,
  data jsonb not null,
  grade text generated always as (data ->> 'grade') stored,
  updated_at timestamptz not null default now(),
  updated_by uuid default auth.uid(),
  updated_by_email text default (auth.jwt() ->> 'email')
);

alter table public.app_meta enable row level security;
alter table public.programs enable row level security;
alter table public.drafts enable row level security;

create policy "members read meta" on public.app_meta for select to authenticated using (public.is_member());
create policy "members read programs" on public.programs for select to authenticated using (public.is_member());
create policy "members read drafts" on public.drafts for select to authenticated using (public.is_member());
create policy "members insert drafts" on public.drafts for insert to authenticated with check (public.is_member());
create policy "members update drafts" on public.drafts for update to authenticated using (public.is_member()) with check (public.is_member());
create policy "members delete drafts" on public.drafts for delete to authenticated using (public.is_member());

-- 초안 저장 시 수정자·시각을 서버가 기록(브라우저 값 무시)
create or replace function public.stamp_draft() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  new.updated_at := now();
  new.updated_by := auth.uid();
  new.updated_by_email := auth.jwt() ->> 'email';
  return new;
end $$;
create trigger stamp_draft before insert or update on public.drafts for each row execute function public.stamp_draft();

revoke all on public.app_meta, public.programs, public.drafts from anon;
grant select on public.app_meta, public.programs to authenticated;
grant select, insert, update, delete on public.drafts to authenticated;
