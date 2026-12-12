"""2027년 평가대상 선정안 xlsx + history.json(이력카드 99) [+ openfiscal_results.json] [--jobs jobs_eval_2026.json] -> 결합 history JSON

Usage: python3 -I tools/build_targets.py 선정안.xlsx data/history.json data/openfiscal_results.json out.json [--jobs data/jobs_eval_2026.json]

- 선정안 xlsx 첫 시트: 세부연번 | 세부사업ID | 소관 | SIMS 세부_분야 | 세부사업명 | ’26 세부사업 예산 | 회계명 | 시작 | 종료 | 내역사업ID | 내역사업명 | ’26 내역사업 예산
  (내역사업 1행씩, 세부사업 정보는 행마다 반복)
- 결과 사업 = 평가대상(target) ∪ 이력카드(card). 사업마다 target·card 표식.
  · target: 사업정보·사업평가 화면 대상(2027년 평가대상)
  · card  : 평가이력카드 화면 대상(개선필요사업 등급추이 xlsx 99개)
- 평가대상에만 있는 사업: 등급은 열린재정 중소기업지원사업평가 결과(’21~’25, 사업명 정규화 일치)로 채우고,
  타 재정사업평가 결과도 같은 방식으로 결합. 지적·이행 원문은 없음.
- 평가대상 사업의 field['2027'] = 선정안 SIMS 분야(내수→판로, 8개 분야 밖은 비움)
- 모든 평가대상 사업에 t27 = {seq, field(SIMS 분야), budget26, account, start, end, subs[내역사업]} 를 붙임.
"""
import sys, json, re, openpyxl

args = sys.argv[1:]
jobs_path = None
if '--jobs' in args:
    i = args.index('--jobs'); jobs_path = args[i + 1]; del args[i:i + 2]
xlsx, hist_path, fiscal_path, out = args[:4]

ALIAS = {'통상협정국내내책추진지원': '통상협정국내대책추진지원'}
def norm(s):
    s = ALIAS.get((s or '').strip(), s or '')
    s = re.sub(r'\((중기부|산업부|고용부)\)', '', s)
    s = re.sub(r'[\s\(\)（）·ㆍ_\-]', '', s).replace('R&D', '').replace('일반', '').replace('정보화', '').replace('융자', '').replace('기금', '')
    return re.sub(r'(지원|개발|구축|강화|육성|조성|촉진|활성화|진출|운영|관리)사업$', r'\1', s)
def mnorm(m): return re.sub(r'\s*\(.*?\)\s*', '', m or '').strip()
# 부처 개편 전후 명칭(열린재정 결과는 과거 명칭)
MINI_ALIAS = {'산업통상부': ['산업통상부', '산업통상자원부'], '기후에너지환경부': ['기후에너지환경부', '환경부', '산업통상자원부'],
              '지식재산처': ['지식재산처', '특허청'], '방송미디어통신심의위원회': ['방송미디어통신심의위원회', '방송통신위원회', '과학기술정보통신부'],
              '산업통상자원부': ['산업통상자원부', '기후에너지환경부', '산업통상부'], '환경부': ['환경부', '기후에너지환경부']}
GRADE = {'개선': '개선필요'}
LOW = ('미흡', '개선필요')
s = lambda v: '' if v is None else str(v).strip()
num = lambda v: (float(v) if isinstance(v, (int, float)) else (float(str(v).replace(',', '')) if re.fullmatch(r'-?[\d,]+(\.\d+)?', s(v)) else None))

# ---- 선정안
ws = openpyxl.load_workbook(xlsx, data_only=True, read_only=True).worksheets[0]
T = {}
for r in list(ws.iter_rows(values_only=True))[1:]:
    if not r or r[1] is None: continue
    pid = s(r[1])
    t = T.setdefault(pid, {'seq': int(r[0]) if isinstance(r[0], (int, float)) else s(r[0]), 'ministry': s(r[2]), 'field': s(r[3]), 'name': s(r[4]),
                           'budget26': num(r[5]), 'account': s(r[6]), 'start': s(r[7]), 'end': s(r[8]), 'subs': []})
    if r[9] is not None:
        t['subs'].append({'id': s(r[9]), 'name': s(r[10]), 'budget26': num(r[11])})

H = json.load(open(hist_path, encoding='utf-8'))
YEARS = [str(y) for y in H['years']]
byid = {p['id']: p for p in H['programs']}
for p in H['programs']:
    p['card'] = True
    p['target'] = p['id'] in T

new = []
for pid, t in T.items():
    if pid in byid:
        byid[pid]['t27'] = t
        continue
    p = {'id': pid, 'ministry': t['ministry'], 'fund': t['account'], 'name': t['name'], 'start': t['start'], 'end': t['end'], 'budget_code': None,
         'field': {}, 'grade': {}, 'first_low': None, 'low_count': 0, 'exclude': None,
         'findings': {}, 'actions': {}, 'fiscal': {}, 'other_findings': {}, 't27': t, 'card': False, 'target': True}
    new.append(p)

# ---- 열린재정 재정사업평가 결과 → 신규 사업(등급·타 제도 결과)
F = json.load(open(fiscal_path, encoding='utf-8'))
by_name = {}
for p in new:
    by_name.setdefault(norm(p['name']), []).append(p)
    m = re.match(r'(.+?)_\(과거\)(.+)', p['name'])
    if m:
        for part in m.groups(): by_name.setdefault(norm(part), []).append(p)
matched = set()
for r in F['rows']:
    cands = by_name.get(norm(r['name'])) or []
    if len(cands) > 1:
        same = [p for p in cands if mnorm(r['ministry']) in MINI_ALIAS.get(mnorm(p['ministry']), [mnorm(p['ministry'])])]
        cands = same or cands
    if not cands: continue
    p = cands[0]
    res = GRADE.get(r['result'], r['result'])
    p['fiscal'].setdefault(r['year'], []).append({'system': r['system'], 'result': r['result'], 'type': r['type'], 'ministry': r['ministry'],
                                                  'account': r['account'], 'program': r['program'], 'src_name': r['name']})
    if r['system'] == '중소기업지원사업평가' and r['year'] in YEARS:
        p['grade'][r['year']] = res
    matched.add(p['id'])

# ---- 일자리사업 평가보고서(열린재정 미공개 연도)
if jobs_path:
    JB = json.load(open(jobs_path, encoding='utf-8'))
    JALIAS = {'산업통상부': '산업통상자원부', '기후에너지환경부': '환경부', '성평등가족부': '여성가족부'}
    for r in JB['records']:
        if not r['grade']: continue
        cands = by_name.get(norm(r['name'])) or []
        cands = [p for p in cands if mnorm(p['ministry']) in (r['ministry'], JALIAS.get(r['ministry'], ''))] or cands
        if not cands: continue
        p = cands[0]
        p['fiscal'].setdefault(r['year'], []).append({'system': '일자리사업평가', 'result': r['grade'], 'type': r['job_type'] + ('/' + r['sub_type'] if r['sub_type'] else ''),
            'ministry': r['ministry'], 'account': '평가보고서', 'program': r['category'], 'src_name': r['name'] + (f"({r['sub']})" if r['sub'] else '')})
        p['other_findings'].setdefault(r['year'], []).append({'system': '일자리사업평가', 'grade': r['grade'], 'grade_raw': r['grade_raw'], 'sub': r['sub'],
            'job_type': r['job_type'], 'sub_type': r['sub_type'], 'summary': r['summary'], 'items': r['items'], 'file': r['file']})

for p in new:
    p['grade'] = {y: p['grade'].get(y) for y in YEARS}
    p['field'] = {y: None for y in YEARS}
    lows = [y for y in YEARS if p['grade'][y] in LOW]
    p['first_low'] = int(lows[0]) if lows else None
    p['low_count'] = len(lows)

H['programs'] = H['programs'] + new
# ’27 평가분야 = 선정안 SIMS 분야(현행 8개 분야로 환산: 내수→판로, 기타는 미지정). Supabase base_field·화면 fieldOf가 최근 연도 분야를 쓰므로 field['2027']에 둠
SIMS2FIELD = {'내수': '판로'}
FIELDS8 = ('창업', '금융', '기술', '수출', '판로', '경영', '인력', '회복')
for p in H['programs']:
    t = p.get('t27')
    if t:
        m = SIMS2FIELD.get(t['field'], t['field'])
        if m in FIELDS8:
            p['field']['2027'] = m
H['targets_meta'] = {'source': '’27년 중소기업지원사업 성과평가 대상사업 선정안(9월말, 162ver)', 'base_year': '2026',
                     'count': len(T), 'subs': sum(len(t['subs']) for t in T.values()), 'budget26': sum(t['budget26'] or 0 for t in T.values()),
                     'card_overlap': sum(1 for p in H['programs'] if p['card'] and p['target']), 'new': len(new), 'new_with_grade': sum(1 for p in new if any(p['grade'].values()))}
json.dump(H, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('programs', len(H['programs']), '| targets_meta', H['targets_meta'])
