"""열린재정 재정사업별 예산 시계열(UOPKOBEA05) + 재정사업별 설명자료(UOPKOBSA02) 수집 → data/openfiscal_budget.json

- 예산 시계열: POST /op/ko/be/selectSactvMainList.do, body {"dataVO":{acntFrYr, acntToYr, offcCd, sayNm, ...}}
  → dataList2[] (OFFC_NM, SAY_NM, BIZ_ID, AMT1..AMTn = acntFrYr..acntToYr 예산액, 백만원)
- 설명자료 코드: POST /op/ko/bs/cls/selectSactvSearchList.do, body {"opKoBsClsSerDVO":{acntYr, offcCd, sayNm, chk*:"Y", pageSize ...}}
  → opKoBsClsSerDVOList[] (pgmCd, actvCd, sayCd, fldNm, sectNm, pgmNm, actvNm)
- 세부사업정보 팝업: GET /op/ko/bs/cls/UOPKOBSZ01?<위 행의 필드> → 예산 총괄표(결산·본예산·추경·증감률) HTML, 설명자료 파일명

사용: python3 -I tools/fetch_openfiscal_budget.py data/history.json data/openfiscal_results.json data/openfiscal_budget.json [cache_dir]
서버가 연결을 자주 끊으므로 요청마다 재시도·캐시.
"""
import sys, os, json, re, time, html, urllib.request, urllib.parse

BASE = 'https://www.openfiscaldata.go.kr'
HDR = {'Content-Type': 'application/json;charset=UTF-8', 'X-Requested-With': 'XMLHttpRequest', 'User-Agent': 'Mozilla/5.0'}
Y0, Y1 = '2019', '2027'


def norm(s):
    s = re.sub(r'\((중기부|산업부|고용부)\)', '', s or '')
    s = re.sub(r'[\s()（）·ㆍ_\-+]', '', s).replace('R&D', '').replace('일반', '').replace('정보화', '').replace('융자', '').replace('기금', '')
    return re.sub(r'(지원|개발|구축|강화|육성|조성|촉진|활성화|진출|운영|관리)사업$', r'\1', s)


def req(url, body=None, referer=None, cache=None, tries=6, is_json=True):
    if cache and os.path.exists(cache):
        return open(cache, encoding='utf-8').read()
    last = None
    for i in range(tries):
        try:
            h = dict(HDR, Referer=referer or BASE)
            r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=h)
            with urllib.request.urlopen(r, timeout=180) as resp:
                txt = resp.read().decode('utf-8', 'ignore')
            if is_json:
                json.loads(txt)
            if cache:
                os.makedirs(os.path.dirname(cache), exist_ok=True)
                open(cache, 'w', encoding='utf-8').write(txt)
            return txt
        except Exception as e:
            last = e
            time.sleep(3 * (i + 1))
    print('  !! fail', url[-40:], last, file=sys.stderr)
    return None


def series_by_ministry(code, cache_dir):
    txt = req(BASE + '/op/ko/be/selectSactvMainList.do', {'dataVO': {'acntFrYr': Y0, 'acntToYr': Y1, 'offcCd': code, 'acntCd': '', 'fldCd': '', 'sectCd': '', 'sayNm': ''}},
              BASE + '/op/ko/be/UOPKOBEA05', cache=os.path.join(cache_dir, f'ts_{code}.json') if cache_dir else None)
    return json.loads(txt)['dataList2'] if txt else []


def series_by_name(code, name, cache_dir):
    txt = req(BASE + '/op/ko/be/selectSactvMainList.do', {'dataVO': {'acntFrYr': Y0, 'acntToYr': Y1, 'offcCd': code, 'acntCd': '', 'fldCd': '', 'sectCd': '', 'sayNm': name}},
              BASE + '/op/ko/be/UOPKOBEA05', cache=os.path.join(cache_dir, f'ts_{code}_{norm(name)}.json') if cache_dir else None)
    return json.loads(txt)['dataList2'] if txt else []


def desc_rows(code, name, year, cache_dir):
    body = {'opKoBsClsSerDVO': {'pageIndex': '1', 'pageSize': '100', 'totalCnt': '0', 'acntYr': year, 'bdgCfmtnDivCd': '', 'offcCd': code, 'acntCd': '', 'fldCd': '', 'sectCd': '',
                                'sayNm': name, 'chkoffcNm': 'Y', 'chkacntNm': 'Y', 'chkfldNm': 'Y', 'chksectNm': 'Y', 'chkpgmNm': 'Y', 'chkactvNm': 'Y'}}
    txt = req(BASE + '/op/ko/bs/cls/selectSactvSearchList.do', body, BASE + '/op/ko/bs/UOPKOBSA02',
              cache=os.path.join(cache_dir, f'desc_{year}_{code}_{norm(name)}.json') if cache_dir else None)
    return (json.loads(txt).get('opKoBsClsSerDVOList') or []) if txt else []


def detail(row, cache_dir):
    q = {k: ('' if v is None else v) for k, v in row.items()}
    url = BASE + '/op/ko/bs/cls/UOPKOBSZ01?' + urllib.parse.urlencode(q)
    txt = req(url, None, BASE + '/op/ko/bs/UOPKOBSA02', cache=os.path.join(cache_dir, f"detail_{row['acntYr']}_{row['offcCd']}_{row['pgmCd']}{row['actvCd']}{row['sayCd']}.html") if cache_dir else None, is_json=False)
    return parse_detail(txt) if txt else None


def parse_detail(h):
    """예산 총괄표: 사업명 | (y-2) 결산 | (y-1) 본예산 | 추경 | y 본예산 | 추경 | 증감률 | 사업구조"""
    out = {'file': None, 'summary': None}
    m = re.search(r'sayBrkdFileNm\s*:\s*com\.nb_getRemoveExtension\("([^"]*)"\)', h)
    if m and m.group(1):
        out['file'] = m.group(1)
    t = re.search(r'<table class="tbl list total">(.*?)</table>', h, re.S)
    if t:
        ym = re.search(r'var acntYr = "(\d{4})"', h)            # 머리글 연도는 로드 시 JS가 acntYr-2/-1/0으로 바꿔 씀
        yrs = [str(int(ym.group(1)) - 2), str(int(ym.group(1)) - 1), ym.group(1)] if ym else re.findall(r'id="yrMiner(?:Two|One|Zero)">(\d{4})년', t.group(1))
        cells = [html.unescape(re.sub(r'<[^>]+>', '', c)).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', t.group(1), re.S)]
        if len(cells) >= 8 and len(yrs) == 3:
            num = lambda s: float(s.replace(',', '')) if re.fullmatch(r'-?[\d,]+(\.\d+)?', s) else None
            out['summary'] = {'name': cells[0], 'settled': {yrs[0]: num(cells[1])}, 'budget': {yrs[1]: num(cells[2]), yrs[2]: num(cells[4])},
                              'supp': {yrs[1]: num(cells[3]), yrs[2]: num(cells[5])}, 'growth': num(cells[6]), 'structure': cells[7]}
    return out


def main(hist_path, fiscal_path, out_path, cache_dir=None):
    H = json.load(open(hist_path, encoding='utf-8'))
    F = json.load(open(fiscal_path, encoding='utf-8'))
    # 소관명 → 열린재정 소관코드 (재정사업평가결과의 ministry_code)
    m2c = {}
    for r in F['rows']:
        if r.get('ministry') and r.get('ministry_code'):
            m2c.setdefault(r['ministry'], r['ministry_code'])
    mn = lambda m: re.sub(r'\s*\(.*?\)\s*', '', m or '').strip()
    ALIAS = {'산업통상자원부': ['산업통상자원부', '산업통상부', '기후에너지환경부'], '환경부': ['환경부', '기후에너지환경부']}
    out = {'meta': {'source': BASE + '/op/ko/be/UOPKOBEA05 (예산 시계열), /op/ko/bs/UOPKOBSA02 (설명자료)', 'fetched_at': time.strftime('%Y-%m-%d'), 'years': [str(y) for y in range(int(Y0), int(Y1) + 1)], 'unit': '백만원'}, 'programs': {}}
    series_cache = {}
    for p in H['programs']:
        names = [mn(p['ministry'])] + ALIAS.get(mn(p['ministry']), [])
        # 열린재정에서 쓰는 사업명(결합된 행의 src_name)과 소관을 우선
        cands = []
        for y, rs in (p.get('fiscal') or {}).items():
            for r in rs:
                if r.get('src_name') and (r.get('ministry'), r['src_name']) not in cands:
                    cands.append((r.get('ministry'), r['src_name']))
        if not cands:
            cands = [(nm, p['name']) for nm in names]
        rec = {'series': None, 'biz_id': None, 'codes': None, 'summary': None, 'file': None, 'src': None, 'accounts': [], 'rows': 0}
        for minis, nm in cands:
            code = m2c.get(minis) or next((m2c[k] for k in m2c if k.startswith(minis[:4])), None)
            if not code:
                continue
            if code not in series_cache:
                series_cache[code] = series_by_ministry(code, cache_dir)
                print(f'  소관 {minis}({code}) 시계열 {len(series_cache[code])}행', file=sys.stderr)
            rows = [r for r in series_cache[code] if norm(r.get('SAY_NM')) == norm(nm)]
            if not rows:        # 소관 단위 500행 상한·일부 소관(과기정통부) 0행 → 사업명(원문 표기)으로 재조회
                rows = [r for r in series_by_name(code, nm, cache_dir) if norm(r.get('SAY_NM')) == norm(nm)]
            if rows:
                # 같은 사업명 행이 여럿(회계 변경·사업코드 재부여로 연도 구간이 나뉨) → 연도별 합산
                ys = [str(int(Y0) + i) for i in range(int(Y1) - int(Y0) + 1)]
                rec['series'] = {y: (sum((r.get(f'AMT{i+1}') or 0) for r in rows) if any(r.get(f'AMT{i+1}') is not None for r in rows) else None) for i, y in enumerate(ys)}
                last = lambda r: max([i for i in range(len(ys)) if r.get(f'AMT{i+1}')] or [-1])
                r = max(rows, key=last)                          # 최근 연도 예산이 있는 행을 대표로
                rec['biz_id'] = r.get('BIZ_ID'); rec['src'] = {'ministry': r.get('OFFC_NM'), 'name': r.get('SAY_NM'), 'account': r.get('ACNT_NM'), 'field': r.get('FLD_NM'), 'sector': r.get('SECT_NM'), 'program': r.get('PGM_NM'), 'unit': r.get('ACTV_NM')}
                accts = []
                for x in rows:
                    if x.get('ACNT_NM') and x['ACNT_NM'] not in accts: accts.append(x['ACNT_NM'])
                rec['accounts'] = accts; rec['rows'] = len(rows)
                for y in ('2026', '2027'):
                    drows = [d for d in desc_rows(code, nm, y, cache_dir) if norm(d.get('sayNm')) == norm(nm)]
                    if drows:
                        d = drows[0]
                        rec['codes'] = {'pgm': d['pgmCd'], 'actv': d['actvCd'], 'say': d['sayCd'], 'fld': d['fldCd'], 'sect': d['sectCd'], 'acnt': d['acntCd']}
                        det = detail(d, cache_dir)
                        if det:
                            rec.setdefault('details', {})[y] = det
                            if det.get('summary'): rec['summary'] = det['summary']
                            if det.get('file'): rec['file'] = det['file']
                break
        out['programs'][p['id']] = rec
        print(p['id'], p['name'], 'OK' if rec['series'] else '--', file=sys.stderr)
    json.dump(out, open(out_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    n = sum(1 for v in out['programs'].values() if v['series'])
    print(f'series matched {n}/{len(out["programs"])} -> {out_path}')


if __name__ == '__main__':
    main(*sys.argv[1:5])
