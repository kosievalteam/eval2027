# CLAUDE.md — 2027년 성과평가 관리 웹앱

중소벤처기업연구원(KOSI) 정책평가팀의 성과평가 관리 웹앱. 사용자와는 **한국어**로 대화한다.
사용자는 화면을 보며 짧게 수정 요청을 이어서 보내므로, 고친 뒤에는 빌드 → 확인 → 커밋 → 배포까지 한 번에 끝낸다.
상세 이력·데이터 출처는 `README.md`, `docs/HANDOVER.md`(11.28 기준, 이후 변경은 아래가 최신).

## 구성 한눈에

- 원본: 이 저장소(`kosievalteam/eval2027`), 작업 브랜치 `web-menu3-supabase`
  * 2026-12-12 확인: 저장소가 **공개** 상태. 평가대상 선정안에서 만든 `data/history_2027.json`과 그것을 내장한 `card/` 빌드는 커밋하지 않음(.gitignore)
- 배포: 공개 저장소 `kosievalteam/eval2027-web`의 `main` 루트 → Vercel(https://eval2027-web.vercel.app)과 GitHub Pages(https://kosievalteam.github.io/eval2027-web/)에 자동 반영
- 자료·권한: Supabase 프로젝트 `kosievalteam's Project`(id `ryrhtvaeutqejdekpari`, 2026-12-26 옛 `eval2027` 프로젝트에서 옮기고 옛것은 삭제). 화면에는 자료가 없고 로그인 후 RLS가 허용한 것만 받음
  * HR앱·biz_info와 같은 프로젝트를 쓰므로 이 앱의 표·함수·버킷은 DB에서 모두 `eval2027_`로 시작함(`eval2027_programs`, `eval2027_is_admin()`, 버킷 `eval2027_evalfiles`). 화면 코드와 이 문서는 짧은 이름을 쓰고 `supa.js`가 `config.js`의 `prefix`를 붙임. **SQL을 직접 쓸 때는 반드시 `eval2027_`를 붙일 것**
  * `supabase/migrations/`는 옛 프로젝트용 기록이라 접두어가 없음. 지금 프로젝트에서 실행하지 말 것(12월 14~15일에 추가된 배정·채점 구조도 들어 있지 않음)
- 화면 틀 하나(`card/template.html`)에서 두 판을 만든다
  - `site/`(Supabase판, 자료 없음): `--supabase`로 빌드. 배포 대상
  - `card/`(자료 내장판): Claude 웹앱 게시용. 저장소는 Claude 웹앱 db/assets. 로컬 파일로 열면 기초자료·보고서는 동작 안 함

## 화면(대메뉴 → 두 번째 줄 화면)

| 대메뉴 | 화면 | 주소 |
|---|---|---|
| 홈 | 소개·평가 절차·평가 대시보드(KPI·분야별 진행·최근 제출) | `#home` |
| (전체 사업 목록) | 검색·평가분야·부처·등급·보고서 상태 필터 | `#list` |
| 평가기초자료 | 1 기초자료 목록 / 2 대면평가 추가 제출자료 (위에 평가분야·평가사업 선택) | `#p<ID>-info`, `-f2f` |
| 평가보고서관리 | 1 평가보고서 입력(’27년 작성 양식(붙임 4) 순서) / 2 평가보고서 제출(파일) / 3 제출 이력 | `-write`, `-report`, `-subs` |
| 평가이력카드 | 사업 개요·등급 추이·권고↔이행·타 재정사업평가·반복 지적 | `-hist` |
| 회원·분야 관리(정책평가팀만) | 기초자료 일괄 등록, 평가분야 가입 허용, 가입 승인, 사업별 분야 지정, 허용 이메일 | `#admin` |

- 사업 선택 상자·'전체 사업 목록' 버튼은 **평가이력카드에서만** 보인다. 홈·목록·가입·관리 화면에서는 두 번째 줄 전체를 숨긴다
- 기초자료 유형 8개: 기초조사보고서, 지난 평가보고서(최근 3개년), 타 평가보고서, 예산설명서, 국회자료, 언론보도자료, 대면평가 추가 제출자료(2번 화면에 따로), 기타
- 평가보고서 입력 = ’27년 작성 양식(붙임 4): 사업주요내용 6항목 → 정성평가 4영역 23지표(템플릿 `QUAL`) → 정량평가(중기연 작성) → 최종평가(등급·종합의견). 제출 `content.form='2027'`, 그 밖은 예전 양식(`reportDocHtmlV1`)으로 보기
- 기초자료는 정책평가팀만 일괄 등록(평가위원 화면에 올리기 없음). 평가보고서는 제출일시 순 n차, 최종본은 정책평가팀이 지정
- 평가분야 8개: 창업·금융·기술·수출·판로·경영·인력·회복. 사업 분야 = 정책평가팀 지정(`program_fields`) 우선, 없으면 자료의 최근 분야(R&D→기술, 정책자금→금융, 8개 밖이면 미지정)

## 역할과 권한(Supabase RLS가 실제로 막음)

- 정책평가팀(관리자) = `staff` 표의 이메일. 전 사업 열람, 승인·분야 설정·최종본 지정·기초자료 등록/삭제
- 평가위원 = 구성원(`@kosi.re.kr`·`@korea.kr` 또는 승인되어 `allowed_emails`에 등록된 이메일)으로 가입 → `reviewers`에 담당 분야 신청 → 관리자가 `approvals`에 승인 → **승인 분야 사업만** `programs`·`materials`·`reports`·Storage(`evalfiles` 버킷) 접근
- 핵심 함수: `is_admin()`, `is_member()`, `can_see(program_id)`, `program_field(pid)`, `set_final_report(rid, make_final)`
- 첫 관리자 추가·변경은 SQL: `insert into public.eval2027_staff(email, note) values ('이름@kosi.re.kr', '정책평가팀');`

## 사업 범위(2026-12)

- 평가기초자료·평가보고서관리·목록·홈 = 2027년 평가대상 162개(`target`), 평가이력카드 = 등급추이 99개(`card`). 템플릿의 `isTarget`·`isCard`·`scopeNote`
- 결합 자료: `python -I tools/build_targets.py <선정안.xlsx> data/history.json data/openfiscal_results.json data/history_2027.json --jobs data/jobs_eval_2026.json` (xlsx는 사용자 보관)
- 자료를 바꾸면 Supabase `eval2027_programs`에 다시 적재: `supabase/seed_upload.sql`(1회용 함수) → `tools/push_supabase.py` → 함수 삭제. `app_meta.index_body`(옛 목록 본문)는 쓰지 않음

## 빌드

```bash
python -I tools/build_card.py card/template.html data/history_2027.json card/eval_history_card.html --budget data/openfiscal_budget.json
python -I tools/build_card.py card/template.html data/history_2027.json "card/examples/2030200_고용유지지원금.html" --only 2030200 --budget data/openfiscal_budget.json
python -I tools/build_card.py card/template.html data/history_2027.json "card/examples/3633100_소상공인재기지원.html" --only 3633100 --budget data/openfiscal_budget.json
python -I tools/build_card.py card/template.html data/history_2027.json site/eval_history_card.html --budget data/openfiscal_budget.json --supabase
cp site/eval_history_card.html site/index.html      # index.html = 앱과 같은 파일
```

- `site/`에 자료가 섞이지 않았는지: `grep -c '"programs":\[' site/index.html` → 0 이어야 함
- 템플릿은 `function main(D){…}` 안에서 동작. `D.supabase`면 Supabase 분기(`SUPA`), 아니면 Claude 웹앱 분기
- `card/index.html`·`tools/build_index.py`는 예전 목록 페이지용(지금 화면은 앱 안의 `#list`를 씀)

## 배포

1. 이 저장소에서 커밋 → `git push origin web-menu3-supabase`
2. `../eval2027-web`(옆 폴더 클론)에 `site/`의 `index.html`·`eval_history_card.html`(바뀌었으면 `supa.js`·`config.js`·로고 PNG)를 복사 → 커밋 → `git push origin main`
3. 반영 확인: `curl -s --ssl-no-revoke "https://eval2027-web.vercel.app/?v=$RANDOM" | grep -c '<바뀐 문자열>'`
- eval2027-web은 **공개 저장소**: 자료 JSON·비밀 키를 넣지 않는다. `config.js`의 publishable 키는 공개 값

## Supabase 변경

- 스키마 변경은 `supabase/migrations/<YYYYMMDDhhmmss>_<이름>.sql`로 작성하고 **사용자가 SQL Editor에서 직접 실행**한다(이 환경에서 MCP `apply_migration`은 거절됨). 실행했다고 하면 `execute_sql`로 제약·정책·컬럼을 조회해 확인
- 읽기 확인·RLS 시험은 `execute_sql`에서 `begin; select set_config('request.jwt.claims', '{"email":…,"sub":…,"role":"authenticated"}', true); set local role authenticated; … rollback;`으로 사용자를 흉내 내어 한다(쓰기 없이)
- 적용된 마이그레이션: `20261128000000`(초기), `20261203000000`(분야·가입·자료·버킷), `20261203010000`(유형·보고서 kind/content·권한 정리), `20261203020000`(기초자료 관리자 전용), `20261204000000`(기초자료보고서 유형), `20261204010000`(→ 기초조사보고서 이름 변경)

## 화면 규칙

- 디자인: KOSI CI 청록(`--teal #00646e`, `--teal-deep #004a52`), 상단·본문·하단 모두 폭 1100px 정렬, 한국어 줄바꿈 `word-break:keep-all`
- 상단 브랜드는 KOSI 동그라미 심볼(템플릿에 data URI로 내장), 하단은 `site/logo_mss.png`(중소벤처기업부)·`site/logo_kosi.png`
- 화면 요소 id와 주소 해시(`#home`·`#list` 등)가 겹치면 브라우저가 그 요소로 스크롤하므로 뷰 id는 `homeView`·`listView`처럼 다르게
- 외부 입력값은 `esc()`로 이스케이프, 링크는 `https://`만 허용

## 확인 방법

- Playwright(Python)로 1280·400px에서 스크립트 오류·가로 스크롤 확인. Supabase판은 `config.js`·`supa.js` 요청을 가짜 `window.SB`(메모리 표·Storage)로 가로채 관리자·승인 전·승인된 평가위원 흐름을 시험
- 시험 스크립트는 저장소에 없음(세션 임시 폴더). 긴 시험은 Playwright 드라이버 연결이 가끔 끊기므로 '끝까지 돌았는지'를 보고 재시도

## 이 PC(Windows) 작업 메모

- git: 폴더 소유권 경고 → `git -c safe.directory=*`, 작성자 미설정 → `-c user.name=Claude -c user.email=noreply@anthropic.com`(사용자 이메일 쓰지 않음)
- curl: 인증서 폐기 확인 실패 → `--ssl-no-revoke`
- 콘솔이 cp949라 한글 출력이 깨짐 → `PYTHONIOENCODING=utf-8` 또는 결과를 UTF-8 파일로 저장해 읽기
- 커밋 메시지 끝에 `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`
