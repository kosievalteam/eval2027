-- 2027 성과평가 관리: 기초자료 유형에 '대면평가 추가 제출자료' 추가, 기초자료는 정책평가팀만 등록·삭제(2026.12.03)
-- 화면에서 평가위원의 기초자료 올리기를 없앰(정책평가팀 일괄 등록). 평가위원은 소관 분야 기초자료 열람만

-- 1) 유형 7개
alter table public.materials drop constraint materials_type_check;
alter table public.materials add constraint materials_type_check
  check (type in ('지난 평가보고서','타 평가보고서','예산설명서','국회자료','언론보도자료','대면평가 추가 제출자료','기타'));

-- 2) 등록·삭제는 정책평가팀만(읽기는 그대로 소관 분야)
drop policy "add visible materials" on public.materials;
drop policy "delete own or admin materials" on public.materials;
create policy "admin add materials" on public.materials for insert to authenticated with check (public.is_admin());
create policy "admin delete materials" on public.materials for delete to authenticated using (public.is_admin());
