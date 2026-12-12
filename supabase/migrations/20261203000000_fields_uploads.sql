-- 2027 성과평가 관리: 평가분야별 가입 승인·열람 제한, 기초자료·평가보고서 업로드(2026.12.03)
-- · 정책평가팀(관리자) = staff 표에 등록된 이메일. 모든 분야 열람, 가입 승인·분야 설정·최종본 지정
-- · 평가위원 = 구성원(@kosi.re.kr 또는 allowed_emails)으로 가입 → 담당 분야 신청(reviewers) → 정책평가팀 승인(approvals)
--   승인된 분야의 사업만 programs·materials·reports·파일(Storage)을 읽고 올릴 수 있음(RLS로 실제 차단)
-- · 평가분야 8개(eval_fields): signup_open=false 이면 새 신청에서 고를 수 없음(기존 승인은 유지)

-- ---------- 관리자 ----------
create table public.staff (
  email text primary key check (email = lower(email)),
  note text,
  added_at timestamptz not null default now()
);
alter table public.staff enable row level security;   -- 정책 없음: 브라우저에서 읽기·쓰기 불가(SQL로 관리)

create or replace function public.is_admin() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.staff s where s.email = lower(auth.jwt() ->> 'email'));
$$;
grant execute on function public.is_admin() to authenticated;

-- 관리자 이메일도 구성원으로 인정(가입 허용)
create or replace function public.is_member_email(e text) returns boolean
language sql stable security definer set search_path = '' as $$
  select coalesce(lower(e) like '%@kosi.re.kr', false)
      or exists (select 1 from public.allowed_emails a where a.email = lower(e))
      or exists (select 1 from public.staff s where s.email = lower(e));
$$;

-- 허용 명단: 정책평가팀이 화면에서 외부 평가위원 이메일을 등록·삭제
create policy "admin read allowed" on public.allowed_emails for select to authenticated using (public.is_admin());
create policy "admin add allowed" on public.allowed_emails for insert to authenticated with check (public.is_admin());
create policy "admin remove allowed" on public.allowed_emails for delete to authenticated using (public.is_admin());
grant select, insert, delete on public.allowed_emails to authenticated;

-- ---------- 평가분야 ----------
create table public.eval_fields (
  field text primary key,
  sort int not null,
  signup_open boolean not null default true
);
insert into public.eval_fields(field, sort) values
  ('창업',1),('금융',2),('기술',3),('수출',4),('판로',5),('경영',6),('인력',7),('회복',8);
alter table public.eval_fields enable row level security;
create policy "members read fields" on public.eval_fields for select to authenticated using (public.is_member() or public.is_admin());
create policy "admin update fields" on public.eval_fields for update to authenticated using (public.is_admin()) with check (public.is_admin());
grant select, update (signup_open) on public.eval_fields to authenticated;

-- 사업의 기본 분야: 자료의 최근 평가 분야(이전 분야명은 현행 8개로 환산, 8개에 없으면 미지정)
alter table public.programs add column base_field text;
create or replace function public.compute_base_field() returns trigger
language plpgsql set search_path = '' as $$
begin
  new.base_field := (
    select case when m in ('창업','금융','기술','수출','판로','경영','인력','회복') then m end
    from (select case v when 'R&D' then '기술' when 'R&D(성장)' then '기술' when 'R&D(지역)' then '기술' when '정책자금' then '금융' else v end as m
          from jsonb_each_text(coalesce(new.data -> 'field', '{}'::jsonb)) as e(y, v)
          where v is not null and v <> '' order by y desc limit 1) s);
  return new;
end $$;
create trigger compute_base_field before insert or update of data on public.programs for each row execute function public.compute_base_field();
update public.programs set data = data;   -- 기존 99개 사업에 base_field 채움

-- 정책평가팀이 지정한 분야(기본 분야보다 우선)
create table public.program_fields (
  program_id text primary key references public.programs(id) on delete cascade,
  field text not null references public.eval_fields(field),
  set_by text default (auth.jwt() ->> 'email'),
  set_at timestamptz not null default now()
);
alter table public.program_fields enable row level security;
create policy "members read program fields" on public.program_fields for select to authenticated using (public.is_member() or public.is_admin());
create policy "admin write program fields" on public.program_fields for all to authenticated using (public.is_admin()) with check (public.is_admin());
grant select, insert, update, delete on public.program_fields to authenticated;

create or replace function public.program_field(pid text) returns text
language sql stable security definer set search_path = '' as $$
  select coalesce((select f.field from public.program_fields f where f.program_id = pid),
                  (select p.base_field from public.programs p where p.id = pid));
$$;

-- ---------- 평가위원 가입 신청·승인 ----------
create table public.reviewers (
  user_id uuid primary key references auth.users(id) on delete cascade,
  email text not null,
  name text not null check (length(name) between 1 and 40),
  org text not null check (length(org) between 1 and 80),
  contact text check (contact is null or length(contact) <= 80),
  fields text[] not null,
  requested_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table public.approvals (
  user_id uuid primary key references auth.users(id) on delete cascade,
  status text not null check (status in ('approved','rejected','revoked')),
  fields text[] not null default '{}',
  note text,
  decided_by text,
  decided_at timestamptz not null default now()
);
alter table public.reviewers enable row level security;
alter table public.approvals enable row level security;

create or replace function public.my_fields() returns text[]
language sql stable security definer set search_path = '' as $$
  select coalesce((select a.fields from public.approvals a where a.user_id = auth.uid() and a.status = 'approved'), '{}');
$$;
create or replace function public.can_see(pid text) returns boolean
language sql stable security definer set search_path = '' as $$
  select public.is_admin() or (public.is_member() and public.program_field(pid) = any(public.my_fields()));
$$;
grant execute on function public.my_fields(), public.can_see(text) to authenticated;

-- 신청서: 작성자·이메일·시각은 서버가 기록, 분야는 8개 중 가입 허용 분야(이미 승인된 분야는 예외)만
create or replace function public.stamp_reviewer() returns trigger
language plpgsql security definer set search_path = '' as $$
declare bad text; approved text[];
begin
  new.user_id := auth.uid();
  new.email := lower(auth.jwt() ->> 'email');
  new.updated_at := now();
  if tg_op = 'INSERT' then new.requested_at := now(); else new.requested_at := old.requested_at; end if;
  if new.fields is null or cardinality(new.fields) = 0 then raise exception '담당 평가분야를 하나 이상 고르세요'; end if;
  approved := public.my_fields();
  select f into bad from unnest(new.fields) f
   where not exists (select 1 from public.eval_fields e where e.field = f and (e.signup_open or f = any(approved))) limit 1;
  if bad is not null then raise exception '신청할 수 없는 평가분야입니다: %', bad; end if;
  return new;
end $$;
create trigger stamp_reviewer before insert or update on public.reviewers for each row execute function public.stamp_reviewer();

create or replace function public.stamp_approval() returns trigger
language plpgsql security definer set search_path = '' as $$
declare bad text;
begin
  new.decided_by := auth.jwt() ->> 'email';
  new.decided_at := now();
  if new.status <> 'approved' then new.fields := '{}'; end if;
  if new.status = 'approved' and cardinality(new.fields) = 0 then raise exception '승인할 분야를 하나 이상 고르세요'; end if;
  select f into bad from unnest(new.fields) f where not exists (select 1 from public.eval_fields e where e.field = f) limit 1;
  if bad is not null then raise exception '없는 평가분야입니다: %', bad; end if;
  return new;
end $$;
create trigger stamp_approval before insert or update on public.approvals for each row execute function public.stamp_approval();

create policy "own or admin read reviewers" on public.reviewers for select to authenticated using (user_id = auth.uid() or public.is_admin());
create policy "members apply" on public.reviewers for insert to authenticated with check (user_id = auth.uid() and public.is_member());
create policy "own update reviewers" on public.reviewers for update to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
create policy "admin delete reviewers" on public.reviewers for delete to authenticated using (public.is_admin());
create policy "own or admin read approvals" on public.approvals for select to authenticated using (user_id = auth.uid() or public.is_admin());
create policy "admin write approvals" on public.approvals for all to authenticated using (public.is_admin()) with check (public.is_admin());
grant select, insert, update, delete on public.reviewers, public.approvals to authenticated;

-- ---------- 사업 자료: 소관 분야(또는 관리자)만 ----------
drop policy "members read programs" on public.programs;
create policy "read visible programs" on public.programs for select to authenticated using (public.can_see(id));
delete from public.app_meta where key = 'index_body';   -- 옛 목록 본문(전 사업 이름 포함)은 새 화면에서 쓰지 않음

-- ---------- 기초자료·평가보고서 ----------
create table public.materials (
  id uuid primary key default gen_random_uuid(),
  program_id text not null references public.programs(id) on delete cascade,
  type text not null check (type in ('예산설명서','국회 언급 자료','언론 보도','부처 기초조사보고서','기타')),
  year text check (year is null or year ~ '^\d{4}$'),
  title text not null check (length(title) between 1 and 200),
  source text check (source is null or length(source) <= 100),
  doc_date date,
  memo text check (memo is null or length(memo) <= 500),
  url text check (url is null or url ~* '^https://[^\s"''<>]+$'),
  file_path text check (file_path is null or file_path like program_id || '/%'),
  file_name text, file_size bigint, content_type text,
  uploaded_by uuid, uploaded_by_email text, uploaded_at timestamptz not null default now(),
  check (url is not null or file_path is not null)
);
create table public.reports (
  id uuid primary key default gen_random_uuid(),
  program_id text not null references public.programs(id) on delete cascade,
  year text not null check (year ~ '^\d{4}$'),
  version text not null check (version in ('초안','수정')),
  author text check (author is null or length(author) <= 60),
  memo text check (memo is null or length(memo) <= 500),
  is_final boolean not null default false,
  final_by text, final_at timestamptz,
  file_path text not null check (file_path like program_id || '/%'),
  file_name text not null, file_size bigint, content_type text,
  uploaded_by uuid, uploaded_by_email text, uploaded_at timestamptz not null default now()
);
create unique index reports_one_final on public.reports(program_id, year) where is_final;
create index materials_program on public.materials(program_id);
create index reports_program on public.reports(program_id);

create or replace function public.stamp_upload() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  new.uploaded_by := auth.uid();
  new.uploaded_by_email := auth.jwt() ->> 'email';
  new.uploaded_at := now();
  if tg_table_name = 'reports' then new.is_final := false; new.final_by := null; new.final_at := null; end if;
  return new;
end $$;
create trigger stamp_material before insert on public.materials for each row execute function public.stamp_upload();
create trigger stamp_report before insert on public.reports for each row execute function public.stamp_upload();

alter table public.materials enable row level security;
alter table public.reports enable row level security;
create policy "read visible materials" on public.materials for select to authenticated using (public.can_see(program_id));
create policy "add visible materials" on public.materials for insert to authenticated with check (public.can_see(program_id));
create policy "delete own or admin materials" on public.materials for delete to authenticated using (public.is_admin() or (uploaded_by = auth.uid() and public.can_see(program_id)));
create policy "read visible reports" on public.reports for select to authenticated using (public.can_see(program_id));
create policy "add visible reports" on public.reports for insert to authenticated with check (public.can_see(program_id));
create policy "delete own draft or admin reports" on public.reports for delete to authenticated using (public.is_admin() or (uploaded_by = auth.uid() and not is_final and public.can_see(program_id)));
grant select, insert, delete on public.materials, public.reports to authenticated;   -- 수정(최종본 지정)은 아래 함수로만

create or replace function public.set_final_report(rid uuid, make_final boolean) returns void
language plpgsql security definer set search_path = '' as $$
declare r public.reports;
begin
  if not public.is_admin() then raise exception '정책평가팀만 최종본을 지정할 수 있습니다'; end if;
  select * into r from public.reports where id = rid;
  if not found then raise exception '보고서를 찾을 수 없습니다'; end if;
  if make_final then
    update public.reports set is_final = false, final_by = null, final_at = null
     where program_id = r.program_id and year = r.year and is_final and id <> rid;
    update public.reports set is_final = true, final_by = auth.jwt() ->> 'email', final_at = now() where id = rid;
  else
    update public.reports set is_final = false, final_by = null, final_at = null where id = rid;
  end if;
end $$;
revoke all on function public.set_final_report(uuid, boolean) from public, anon;
grant execute on function public.set_final_report(uuid, boolean) to authenticated;

revoke all on public.staff, public.eval_fields, public.program_fields, public.reviewers, public.approvals, public.materials, public.reports from anon;

-- ---------- 파일(Storage): 비공개 버킷, 경로 <세부사업ID>/<uuid>.<확장자> ----------
insert into storage.buckets(id, name, public, file_size_limit) values ('evalfiles', 'evalfiles', false, 52428800)
  on conflict (id) do nothing;
create policy "evalfiles read visible" on storage.objects for select to authenticated
  using (bucket_id = 'evalfiles' and public.can_see((storage.foldername(name))[1]));
create policy "evalfiles upload visible" on storage.objects for insert to authenticated
  with check (bucket_id = 'evalfiles' and public.can_see((storage.foldername(name))[1]));
create policy "evalfiles delete own or admin" on storage.objects for delete to authenticated
  using (bucket_id = 'evalfiles' and (public.is_admin()
         or (owner_id = (select auth.uid())::text
             and not exists (select 1 from public.reports r where r.file_path = name and r.is_final))));

-- ---------- 첫 관리자: 현재 가입된 @kosi.re.kr 계정(바꾸려면 staff 표를 SQL로 수정) ----------
insert into public.staff(email, note)
  select lower(email), '첫 관리자(2026.11.28 가입 계정)' from auth.users where email like '%@kosi.re.kr'
  on conflict do nothing;
