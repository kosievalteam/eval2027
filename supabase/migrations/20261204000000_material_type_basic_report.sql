-- 2027 성과평가 관리: 기초자료 유형에 '기초자료보고서' 추가(2026.12.04). 유형 8개
alter table public.materials drop constraint materials_type_check;
alter table public.materials add constraint materials_type_check
  check (type in ('기초자료보고서','지난 평가보고서','타 평가보고서','예산설명서','국회자료','언론보도자료','대면평가 추가 제출자료','기타'));
