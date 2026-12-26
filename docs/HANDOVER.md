# 인수인계: 2027년 성과평가 관리 프로토타입 (평가이력카드)

작성 2026.11.28 · 저장소 `kosievalteam/eval2027` · 작업 브랜치 `ccr-3b9372c9-dt5anv`(이전 `claude/dazzling-turing-8xd3k3`) · 산출물 기준 커밋 430b9ef

□ 계속 평가 사업의 연도별 지적·개선 여부를 한 장으로 보여 주는 평가이력카드를 중심으로, 사업정보·사업평가(보고서 작성)·평가이력카드 3개 화면을 갖춘 웹 프로토타입이 완성되어 게시 중

○ 산출물 위치
 - 게시본: https://claude.ai/artifact/WbQUCWX9rN9hpk3MeBY95r (v2, 2026.11.28 재게시·biz_info 디자인 적용, db·user 기능 선언). 비공개이며 Share 메뉴로 평가위원에게 공유해야 열람·공동 편집 가능
  * 이전 게시본(DHms3Cyx7zpSSF9EJEZYh9, v10)은 현재 계정에서 열리지 않아 폐기. 내용은 같은 커밋(430b9ef)의 `card/eval_history_card.html`
  * 게시본은 단일 파일이라 상단 '전체 사업 목록' 링크(index.html)는 저장소 사본(`card/`)에서만 동작
 - 저장소: `card/eval_history_card.html`(99개 사업 내장 단일 파일), `card/index.html`(전체 사업 목록), `card/examples/`(단일 사업 카드 2종)
 - 데이터: `data/history.json`(등급·지적·권고·이행조치 결합), `data/openfiscal_results.json`(열린재정 재정사업평가결과 7,086행), `data/openfiscal_budget.json`(예산 시계열·분류 코드·총괄표), `data/jobs_eval_2026.json`(’26 일자리사업평가 162건)
 - 설명서: `README.md`(구성·한계·재생성 명령·적용 례), 본 문서(인수인계)

 - Supabase 로그인 배포본: `site/`(자료 없음) + Supabase 프로젝트 kosievalteam's Project(ryrhtvaeutqejdekpari, 2026.12.26 옛 eval2027 프로젝트에서 옮김, 표·함수·버킷 이름은 eval2027_로 시작). 자료 99개 사업·메타 7건 적재 완료(2026.11.28), 초안 표는 비어 있음. 구성·갱신 절차는 README 'Supabase 연동'
  * 공개 웹(같은 저장소 `kosievalteam/eval2027-web` `main`을 두 곳이 배포): Vercel https://eval2027-web.vercel.app (Vercel 프로젝트 eval2027-web, 2026.11.29 eval2027 → eval2027-web으로 Git 연결 변경, 옛 eval2027.vercel.app 은 404) · GitHub Pages https://kosievalteam.github.io/eval2027-web/
  * 이전 Vercel 배포(옛 브랜치, 자료 내장본)는 배포별 주소로 남을 수 있으므로 Vercel Deployments에서 삭제 필요
  * eval2027-web 저장소에는 `site/` 내용만 복사. 두 주소 모두 로그인 화면 → 구성원만 자료 열람. 옛 주소(kosievalteam.github.io/eval2027)는 2026.11.28 내림
  * 화면을 고치면 `site/`를 다시 만든 뒤 eval2027-web 저장소에 복사해 푸시

○ 원본 자료(저장소 미포함, 사용자 보관)
 - 「(’19~’26) 개선필요사업 등급추이」 xlsx: 99개 사업의 연도별 등급·분야 → 1·2절
 - 「(2026.10.12) 저성과 사업 개선사항 파악_부처별정리_261023수합본」 hwp: 지적·권고와 이행조치·완료일 → 3절
 - 중기부 회신 hwp(’26.9.28): 중기부 11개 사업 지적·이행, ’27년 정부안 증액·동액·폐지 → 3절·사업정보 ③
 - ’26년 재정지원 일자리사업 평가보고서 HWP 161개 → 2·4·5절
 - 열린재정(openfiscaldata.go.kr): 인증키 없이 화면 내부 JSON 엔드포인트로 수집. 서버가 연결을 자주 끊어 재시도·캐시 필수

□ 화면 3개는 왼쪽 메뉴(biz_info ‘사업돋보기’와 같은 디자인)로 전환하며, 링크 규칙은 `#p<세부사업ID>-<info|eval|hist>`

○ 사업정보: ① 기본 정보 ② 사업 분류·예산(열린재정) ③ ’27년 정부안 조치(부처 회신) ④ 사업 목적·내용
 - ②는 98/99개 사업에 예산 시계열, 62개에 분류 코드, 61개에 예산 총괄표가 반영됨. 같은 사업명 행이 여럿이면 연도별 합산하고 회계 변경 경로를 표시
 - ③은 중기부 회신만 반영. 타 부처는 '부처 회신 미수합'으로 표시
 - ④는 사업설명자료 원문이 없어 '입력 대기'로 공란
 * 미수집 1건: 중기부 지역혁신생태계구축지원(0832600). 열린재정 시계열에 동일 사업명이 없음

○ 사업평가: 평가위원이 평가등급·종합의견 4블록·본문 4단계·지적·권고·표현 점검을 입력해 개조식 초안을 생성
 - 초안은 게시본의 공유 저장소(db 기능, 문서 `drafts/<세부사업ID>`)에 저장되어 평가위원 간 공동 편집. 로컬 파일로 열면 브라우저 localStorage로 대체
 - 저장 내용 확인·삭제는 Claude Code의 ArtifactData 도구(get/list/delete, 컬렉션 `drafts`)로 가능
 * 현재 저장소는 비어 있음(시험 저장 후 삭제 완료)

○ 평가이력카드: 사업 개요 → 등급 추이(’20~’26, 타 재정사업평가제도 행 포함) → 전년도 권고 ↔ 금년도 이행실적 → 타 재정사업평가 종합의견·권고 → 반복 지적·미개선 사항
 - 반복 지적은 연도 간 문자 2-gram 유사도(0.28 이상) 또는 공통 핵심어로 자동 탐지한 후보임. 평가위원 확인이 필요

□ 재생성은 README의 명령 순서를 따르되, 열린재정 수집은 1~2시간이 걸리고 캐시는 세션 임시 폴더에 있어 새 세션에서는 처음부터 다시 수집해야 함

○ 수집이 필요 없는 변경(서식·문구·렌더링 로직)은 `card/template.html`만 고치고 아래 3개 명령으로 재생성(목록 페이지도 템플릿의 앱 셸 CSS를 읽으므로 함께 재생성)
 - `python3 -I tools/build_card.py card/template.html data/history.json card/eval_history_card.html --budget data/openfiscal_budget.json`
 - `python3 -I tools/build_card.py ... card/examples/<ID>_<사업명>.html --only <ID> --budget data/openfiscal_budget.json` (2030200, 3633100)
 - `python3 -I tools/build_index.py data/history.json data/openfiscal_results.json card/index.html`
○ 데이터 변경(새 회신·새 연도 평가)은 `tools/build_dataset.py`에 `--reply 부처=표JSON` 또는 `--jobs`로 추가한 뒤 위 명령 실행
 - hwp 원본은 `tools/hwp_tables.py`로 표 JSON을 먼저 뽑음(HWP 5.0 바이너리 전용, hwpx는 `parse_jobs_reports.py` 참고)
○ 열린재정 재수집은 `tools/fetch_openfiscal.py`(평가결과)·`tools/fetch_openfiscal_budget.py`(예산)를 백그라운드로 실행하고 캐시 폴더를 지정
 - 소관 단위 시계열 조회는 500행 상한이 있고 과기정통부는 0행을 돌려주므로, 사업명 재조회 로직을 유지해야 함
○ 검증·게시·커밋 순서: Playwright로 데스크톱 1280·모바일 400 폭에서 스크립트 오류와 가로 스크롤 확인 → Artifact 게시(같은 파일 경로로 재게시하면 URL 유지, db·user 기능 선언은 자동 승계) → 커밋·푸시
 - 커밋 메시지 끝에 공동 작성자·세션 링크 두 줄을 붙이는 규칙이 적용 중

□ 미결 과제는 자료 확보에 달린 세 가지이며, 기능 구현은 모두 준비되어 있음

○ 사업 목적·내용(사업정보 ④): 부처 사업설명자료 PDF를 받으면 CSV DB(세부사업·내역사업·예산집행·성과지표)로 정형화해 자동 반영
○ ’27년 정부안 조치(사업정보 ③)와 이행조치 미회신 10건(문체부 6, 농림부 3, 금융위 1): 부처 회신 수합 후 `--reply`로 추가
○ 열린재정 분류 코드·총괄표 미수록 사업(37개): ’26·’27 설명자료에 없는 사업이라 열린재정 측 수록 전까지 시계열만 표시

□ 운영 시 주의 사항

○ Supabase: 가입은 @kosi.re.kr·@korea.kr 이메일 또는 정책평가팀이 '가입 허용 이메일'에 등록해 승인한 이메일만 가능. 대시보드의 Redirect URLs에 배포 주소를 넣어야 가입 확인 메일 링크가 동작. 자료 갱신 시 1회성 적재 함수는 쓰고 나서 반드시 삭제

○ 게시본은 작성자만 열람 가능한 상태이므로 평가위원 초대(Contributor 이상이어야 초안 저장 가능, Viewer는 읽기 전용) 후 사용
○ 등급 추이의 첫 저성과 연도·횟수는 표시 범위(’20~)로 다시 계산되어 xlsx의 ’19년 포함 값과 다를 수 있음
○ 열린재정 '개선'은 본 평가의 '개선필요'와 같은 등급이며, 카드 각주에서 대조함
