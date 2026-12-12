-- 2027 성과평가 관리: 기초자료 유형 변경 · 평가보고서 입력(웹 작성)·제출(파일) 판 이력 · 권한 정리(2026.12.03)
-- 적용 시점 기준 materials·reports 0건

-- 1) 기초자료 유형 6개: 지난 평가보고서(최근 3개년)·타 평가보고서·예산설명서·국회자료·언론보도자료·기타
alter table public.materials drop constraint materials_type_check;
alter table public.materials add constraint materials_type_check
  check (type in ('지난 평가보고서','타 평가보고서','예산설명서','국회자료','언론보도자료','기타'));

-- 2) 평가보고서: 웹에서 템플릿 양식으로 작성해 제출(kind='web', content=작성 내용) 또는 파일로 제출(kind='file').
--    같은 사업·연도에 여러 번 제출하면 제출일시(uploaded_at) 순으로 n차가 되고, 판 구분(초안·수정)은 쓰지 않음
alter table public.reports drop constraint reports_version_check;
alter table public.reports drop constraint reports_check;
alter table public.reports alter column version drop not null;
alter table public.reports alter column file_path drop not null;
alter table public.reports alter column file_name drop not null;
alter table public.reports add column kind text not null default 'file' check (kind in ('file','web'));
alter table public.reports add column content jsonb;
alter table public.reports add constraint reports_file_path_check check (file_path is null or file_path like program_id || '/%');
alter table public.reports add constraint reports_kind_body_check check (
  (kind = 'file' and file_path is not null and file_name is not null and content is null)
  or (kind = 'web' and content is not null and jsonb_typeof(content) = 'object' and file_path is null));
alter table public.reports add constraint reports_content_size_check check (content is null or pg_column_size(content) < 262144);
create index reports_program_year_time on public.reports(program_id, year, uploaded_at);

-- 3) 예전 공동 초안 표(drafts)도 소관 분야 사업만(지금 화면은 쓰지 않음)
drop policy "members read drafts" on public.drafts;
drop policy "members insert drafts" on public.drafts;
drop policy "members update drafts" on public.drafts;
drop policy "members delete drafts" on public.drafts;
create policy "visible read drafts" on public.drafts for select to authenticated using (public.can_see(program_id));
create policy "visible insert drafts" on public.drafts for insert to authenticated with check (public.can_see(program_id));
create policy "visible update drafts" on public.drafts for update to authenticated using (public.can_see(program_id)) with check (public.can_see(program_id));
create policy "visible delete drafts" on public.drafts for delete to authenticated using (public.can_see(program_id));

-- 4) 보안 점검(Supabase advisor) 경고 정리: 로그인하지 않은 사용자(anon)는 어떤 함수도 호출할 수 없게,
--    로그인 사용자는 RLS 정책과 화면이 쓰는 함수만. 트리거 함수는 직접 호출 불가(트리거 실행에는 영향 없음)
revoke execute on function public.can_see(text), public.is_admin(), public.is_member(), public.my_fields(),
                           public.program_field(text), public.set_final_report(uuid, boolean) from public, anon;
grant execute on function public.can_see(text), public.is_admin(), public.is_member(), public.set_final_report(uuid, boolean) to authenticated;
revoke execute on function public.my_fields(), public.program_field(text) from authenticated;
revoke execute on function public.guard_signup(), public.stamp_draft(), public.stamp_reviewer(), public.stamp_approval(),
                           public.stamp_upload(), public.compute_base_field() from public, anon, authenticated;
