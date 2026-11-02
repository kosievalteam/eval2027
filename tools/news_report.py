"""언론보도 수집 결과(JSON) → 평가위원 제공용 개조식 요약(.md) + 기사 목록(.xlsx)

사용: python3 -I tools/news_report.py data/news/3612300_마케팅지원사업.json reports/news/3612300_마케팅지원사업_언론보도

출력
  <prefix>.md   : 종합(검토자 요약) · 수집 개요 · 논조·내역사업 분포 · 주요 긍정/부정 보도 · 전년도 지적 연계 · 월별 추이 · 한계
  <prefix>.xlsx : 보도묶음(논조·관련성·핵심내용·관련 지적) / 개별기사 / 제외기사 시트
"""
import sys, json, collections
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

TONES = ['긍정', '부정', '혼재', '중립']


def md_link(g):
    more = f' 외 {g["count"] - 1}개사' if g['count'] > 1 else ''
    return f'[{g["title"]}]({g["link"]}) ({g["press"]}{more})'


def main():
    src, prefix = sys.argv[1], sys.argv[2]
    d = json.load(open(src, encoding='utf-8'))
    P, st = d['program'], d['stats']
    G = [g for g in d['groups'] if g.get('relevance') != '제외']
    n_art = sum(len(g['articles']) for g in G)
    tone_g = collections.Counter(g['tone'] for g in G)
    tone_a = collections.Counter()
    for g in G:
        tone_a[g['tone']] += len(g['articles'])
    sub_t = collections.defaultdict(collections.Counter)
    for g in G:
        for s in g['sub']:
            sub_t[s][g['tone']] += 1
    month = collections.defaultdict(collections.Counter)
    for g in G:
        month[g['date'][:7]][g['tone']] += 1

    L = [f'# 언론보도 수집 결과: {P["name"]}({P["ministry"]}, 세부사업 {P["id"]})', '',
         f'- 수집 기간: {d["period"][0]} ~ {d["period"][1]} (수집 시점 {d["collected_at"]}) · 출처: {", ".join(d["sources"])} · 검색어 {len(d["queries"])}개',
         f'- 판정: 규칙 기반 1차 분류 + 검토자 판정 {st["reviewed"]}건 반영(검토 항목은 표에 ✔ 표시)', '']
    if d.get('review_summary'):
        L += ['## 1. 종합', ''] + d['review_summary'] + ['']
    L += ['## 2. 수집 개요', '',
          f'□ 관련 보도 {n_art}건(보도 묶음 {len(G)}건)을 확보했으며, 묶음 기준 긍정 {tone_g["긍정"]}건·부정 {tone_g["부정"]}건·혼재 {tone_g["혼재"]}건·중립 {tone_g["중립"]}건',
          f'○ 검색 결과 {st["raw"]}건 → 언론사·제목 중복 제거 {st["unique"]}건 → 관련 기사 {n_art}건(제외 {st["unique"] - n_art}건)',
          ' - 제외: 사업 고유어가 없는 기사, 다른 세부사업 기사(소상공인 온라인판로·소담스퀘어·공공구매 등), 동음이의 행사',
          ' - 보도 묶음: 같은 보도자료를 여러 언론사가 실은 기사(제목 2-gram 유사도 0.45 이상, 4일 이내)를 1건으로 집계',
          f'○ 직접 관련(내역사업명 명시) {sum(g["relevance"] == "직접" for g in G)}묶음, 간접(수행기관·제도환경) {sum(g["relevance"] == "간접" for g in G)}묶음', '',
          '| 내역사업·구분 | 긍정 | 부정 | 혼재 | 중립 | 계 |', '|---|--:|--:|--:|--:|--:|']
    for s in P['subs'] + ['수행기관·제도환경']:
        c = sub_t.get(s)
        if c:
            L.append(f'| {s} | ' + ' | '.join(str(c[t]) for t in TONES) + f' | {sum(c.values())} |')
    L += ['', '* 한 묶음이 둘 이상의 내역사업에 해당하면 각각 집계', '']

    def section(title, tones, lead):
        rows = [g for g in G if g['tone'] in tones and (g.get('reviewed') or g['relevance'] == '직접')]
        rows.sort(key=lambda g: (not g.get('reviewed'), g['date']), reverse=False)
        rows = sorted(rows, key=lambda g: (0 if g.get('issue') else 1, g['date']))
        L.extend([f'## {title}', '', lead, '', '| 일자 | 구분 | 보도 | 핵심 내용 | 관련 지적·이행 |', '|---|---|---|---|---|'])
        for g in rows:
            L.append(f'| {g["date"]} | {g["tone"]}{" ✔" if g.get("reviewed") else ""} · {", ".join(g["sub"])} | {md_link(g)} | '
                     f'{g.get("issue", "")}{" (" + g["note"] + ")" if g.get("note") else ""} | {g.get("finding", "")} |')
        L.append('')

    def lead(tones):
        c = collections.Counter(s for g in G if g['tone'] in tones for s in g['sub'])
        top = ', '.join(f'{k} {v}' for k, v in c.most_common(3))
        n = ' · '.join(f'{t} {tone_g[t]}묶음' for t in tones)
        return (f'□ {n}, 내역사업·구분별로는 {top}묶음 순\n'
                '○ 표는 검토자 판정분(✔, 핵심 내용 기재)과 직접 관련 자동 판정분이며, 간접 관련 자동 판정분은 .xlsx 참조')

    section('3. 주요 긍정 보도', ['긍정'], lead(['긍정']))
    section('4. 주요 부정·혼재 보도', ['부정', '혼재'], lead(['부정', '혼재']))

    fx = collections.defaultdict(list)
    for g in G:
        if g.get('finding'):
            fx[g['finding']].append(g)
    if fx:
        L += ['## 5. 전년도 지적·이행과 연결되는 보도', '', '□ 평가위원이 이행 실적과 대조할 수 있도록 보도를 ’25 성과평가 지적·’26 이행조치·’27 예산 조치별로 묶음', '']
        for f, gs in fx.items():
            L.append(f'○ {f}')
            for g in sorted(gs, key=lambda x: x['date']):
                L.append(f' - ({g["tone"]}) {g["date"]} {md_link(g)}')
            L.append('')
    L += ['## 6. 월별 보도 추이(묶음 수)', '', '| 월 | 긍정 | 부정 | 혼재 | 중립 | 계 |', '|---|--:|--:|--:|--:|--:|']
    for m in sorted(month):
        c = month[m]
        L.append(f'| {m} | ' + ' | '.join(str(c[t]) for t in TONES) + f' | {sum(c.values())} |')
    L += ['', '## 7. 수집 방법과 한계', '',
          '○ 수집: Google 뉴스 RSS 검색(검색어당 최대 100건, 100건 근접 시 기간 분할 재검색). 네이버 검색 오픈API는 인증키 설정 시 병행',
          '○ 분류: 제목·요약의 사업 고유어로 관련성, 긍정·부정 어휘 사전으로 논조를 1차 판정 후 주요 보도는 검토자가 원문 대조로 확정',
          ' - 중립 묶음 대부분은 동행축제·코리아 그랜드 페스티벌 할인 안내, 행복한백화점 프로모션 등 홍보성 기사',
          '○ 한계: 원문 본문 미수집(제목·요약 기준), 유료·차단 언론사 원문은 제목 기준 판정, 지역 소규모 매체 누락 가능',
          ' - 평가 연도(’26) 전체를 반영하려면 ’27.1월 초 동일 명령으로 재수집(캐시·검토 판정 재사용)', '',
          '* 기사 목록 전체: 같은 이름의 .xlsx(보도묶음·개별기사·제외기사 시트)']
    open(prefix + '.md', 'w', encoding='utf-8').write('\n'.join(L) + '\n')

    wb = Workbook()
    head_fill, bold = PatternFill('solid', fgColor='00646E'), Font(bold=True, color='FFFFFF')
    tone_fill = {'긍정': 'E3F4EC', '부정': 'FDECEA', '혼재': 'FFF6D6'}

    def sheet(ws, header, rows, widths):
        ws.append(header)
        for c in ws[1]:
            c.fill, c.font = head_fill, bold
        for r in rows:
            ws.append(r)
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.freeze_panes = 'A2'
        ws.auto_filter.ref = ws.dimensions
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical='top')

    ws = wb.active
    ws.title = '보도묶음'
    sheet(ws, ['일자', '논조', '유형', '관련성', '내역사업', '대표 제목', '대표 언론사', '언론사 수', '핵심 내용', '관련 지적·이행', '검토', '비고', '링크'],
          [[g['date'], g['tone'], g['kind'], g['relevance'], ', '.join(g['sub']), g['title'], g['press'], g['count'], g.get('issue', ''),
            g.get('finding', ''), '검토' if g.get('reviewed') else '자동', g.get('note', ''), g['link']] for g in G],
          [11, 7, 13, 7, 20, 50, 12, 8, 50, 35, 6, 25, 30])
    for row in ws.iter_rows(min_row=2):
        f = tone_fill.get(row[1].value)
        if f:
            for c in row[:6]:
                c.fill = PatternFill('solid', fgColor=f)
    ws2 = wb.create_sheet('개별기사')
    sheet(ws2, ['일자', '언론사', '제목', '묶음 논조', '내역사업', '링크'],
          [[a['date'], a['press'], a['title'], g['tone'], ', '.join(g['sub']), a['link']] for g in G for a in g['articles']],
          [11, 14, 60, 8, 22, 30])
    ws3 = wb.create_sheet('제외기사')
    rev_ex = [[g['date'], g['press'], g['title'], '검토자 제외: ' + g.get('note', '')] for g in d['groups'] if g.get('relevance') == '제외']
    sheet(ws3, ['일자', '언론사', '제목', '제외 사유'],
          rev_ex + [[x['date'], x['press'], x['title'], x['reason']] for x in d['excluded_sample']], [11, 14, 60, 30])
    wb.save(prefix + '.xlsx')
    print(f'{prefix}.md / .xlsx  묶음 {len(G)} · 기사 {n_art} · 논조 {dict(tone_g)}', file=sys.stderr)


if __name__ == '__main__':
    main()
