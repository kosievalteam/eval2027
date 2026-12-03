-- 2027 성과평가 관리: 기초자료 유형 변경 + 함수 실행 권한 정리(2026.12.03)

-- 1) 기초자료 유형 6개: 지난 평가보고서(최근 3개년)·타 평가보고서·예산설명서·국회자료·언론보도자료·기타
--    (이전: 예산설명서·국회 언급 자료·언론 보도·부처 기초조사보고서·기타. 적용 시점에 기초자료 0건)
alter table public.materials drop constraint materials_type_check;
alter table public.materials add constraint materials_type_check
  check (type in ('지난 평가보고서','타 평가보고서','예산설명서','국회자료','언론보도자료','기타'));

-- 2) 보안 점검(Supabase advisor) 경고 정리: 로그인하지 않은 사용자(anon)는 어떤 함수도 호출할 수 없게,
--    로그인 사용자는 RLS 정책과 화면이 쓰는 함수만 호출 가능하게. 트리거 함수는 직접 호출 불가(트리거 실행에는 영향 없음)
revoke execute on function public.can_see(text), public.is_admin(), public.is_member(), public.my_fields(),
                           public.program_field(text), public.set_final_report(uuid, boolean) from public, anon;
grant execute on function public.can_see(text), public.is_admin(), public.is_member(), public.set_final_report(uuid, boolean) to authenticated;
revoke execute on function public.my_fields(), public.program_field(text) from authenticated;
revoke execute on function public.guard_signup(), public.stamp_draft(), public.stamp_reviewer(), public.stamp_approval(),
                           public.stamp_upload(), public.compute_base_field() from public, anon, authenticated;
