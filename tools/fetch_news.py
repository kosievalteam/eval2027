"""사업별 언론보도 수집·1차 분류 (성과평가 기초자료용)

Google 뉴스 RSS 검색(공식 피드, 인증키 불필요)을 내역사업별 검색어로 호출해 평가대상 연도 기사를 모으고,
① 관련성(직접·간접·제외) ② 논조(긍정·부정·중립) ③ 유형(성과·문제제기·안내홍보 등)을 규칙으로 1차 분류한 뒤
같은 보도자료를 여러 언론사가 실은 기사는 하나의 '보도 묶음'으로 합친다.
검토자 판정 파일(review)이 있으면 자동 분류보다 우선 적용한다.

사용:
  python3 -I tools/fetch_news.py data/news/config.json 3612300 data/news/3612300_마케팅지원사업.json \
      [--from 2026-01-01] [--to 2026-12-31] [--cache /tmp/news_cache] [--review data/news/review/3612300.json]

선택: 환경변수 NAVER_CLIENT_ID·NAVER_CLIENT_SECRET 가 있으면 네이버 검색 오픈API(뉴스)도 함께 호출
  (https://developers.naver.com 에서 애플리케이션 등록 후 발급, 일 25,000건)

검색 한계: Google 뉴스 RSS 는 검색어당 최대 100건을 반환하므로 100건에 가까우면 기간을 반으로 나눠 다시 요청한다.
링크는 Google 뉴스 경유 주소(원문으로 이동)이며, 원문 본문은 수집하지 않는다(제목·언론사·일자·요약 기준 분류).
"""
import sys, os, re, json, time, hashlib, argparse, datetime as dt
import urllib.request, urllib.parse, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html import unescape

GN = 'https://news.google.com/rss/search?'
NAVER = 'https://openapi.naver.com/v1/search/news.json?'
UA = {'User-Agent': 'Mozilla/5.0 (eval2027 news collector)'}

# ── 논조·유형 사전(제목+요약 기준). 사업별 config 의 tone_extra 로 보강 가능 ──
NEG = ['부실', '방만', '지적', '비판', '논란', '특혜', '저조', '미흡', '실효성', '중복', '낭비', '급감', '꺾', '적자',
       '불공정', '반발', '의혹', '부진', '외면', '무용지물', '실패', '우려', '사각지대', '혈세', '갑질', '하락', '감소',
       '삭감', '폐지', '묻지마', '허술', '도마', '질타', '문제점', '빈축', '먹튀', '반짝', '헛돈', '퍼줬', '부정수급',
       '감사원', '시험대', '난항', '불만', '형평성', '쏠림', '중복지원', '전시성', '보여주기']
POS = ['성과', '달성', '돌파', '성황', '호평', '역대 최대', '최대 실적', '최대 규모', '기록', '성공', '효과', '우수', '수상', '날개', '흥행', '인기',
       '완판', '증가', '도약', '교두보', '활짝', '훈풍', '견인', '역대', '성장', '매출 늘', '매출↑', '입증',
       '호응', '북적', '톡톡', '쑥', '껑충', '만족']
INFO = ['모집', '공고', '신청', '접수', '설명회', '개최', '개막', '연다', '열린다', '운영', '선정', '참가', '안내',
        '시작', '총정리', '혜택', '할인', '출범', '협약', '업무협약', 'MOU', '맞손', '개소', '오픈', '게시판']
NEUTRALIZE = ['동반성장', '성장지원', '감사의 달', '감사 이벤트', '할인 효과', '최대 할인']
POLICY = ['국감', '국정감사', '예산안', '예산', '감사', '개편', '통합', '구조조정', '법안', '개정', '의원']


def norm_title(t):
    t = re.sub(r'\s+-\s+[^-]+$', '', t)          # 말미 ' - 언론사' 제거
    t = re.sub(r'\[[^\]]{1,12}\]', '', t)          # [단독] [국감] 등 머리표
    return re.sub(r'[^0-9A-Za-z가-힣]', '', t)


def grams(s):
    return {s[i:i + 2] for i in range(len(s) - 1)}


def jacc(a, b):
    return len(a & b) / max(1, len(a | b))


def strip_html(s):
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()


def http_get(url, headers=None, tries=4, cache_dir=None):
    key = hashlib.sha1(url.encode()).hexdigest()
    path = os.path.join(cache_dir, key) if cache_dir else None
    if path and os.path.exists(path):
        return open(path, 'rb').read()
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or UA), timeout=40) as r:
                body = r.read()
            if path:
                os.makedirs(cache_dir, exist_ok=True)
                open(path, 'wb').write(body)
            time.sleep(1.0)
            return body
        except Exception as e:  # 네트워크 일시 오류 재시도
            last = e
            time.sleep(2 ** (i + 1))
    raise last


def google_news(q, d0, d1, cache_dir, depth=0):
    """기간 [d0, d1) 검색. 100건에 근접하면 기간을 둘로 나눠 재귀 호출."""
    full = f'{q} after:{d0:%Y-%m-%d} before:{d1:%Y-%m-%d}'
    url = GN + urllib.parse.urlencode({'q': full, 'hl': 'ko', 'gl': 'KR', 'ceid': 'KR:ko'})
    root = ET.fromstring(http_get(url, cache_dir=cache_dir))
    items = root.findall('.//item')
    if len(items) >= 95 and (d1 - d0).days > 7 and depth < 5:
        mid = d0 + (d1 - d0) / 2
        mid = dt.date(mid.year, mid.month, mid.day)
        return google_news(q, d0, mid, cache_dir, depth + 1) + google_news(q, mid, d1, cache_dir, depth + 1)
    out = []
    for it in items:
        src = it.find('source')
        try:
            pub = parsedate_to_datetime(it.findtext('pubDate')).astimezone(dt.timezone(dt.timedelta(hours=9)))
        except Exception:
            continue
        title = unescape(it.findtext('title') or '')
        press = (src.text or '').strip() if src is not None else ''
        if press and title.endswith(' - ' + press):
            title = title[: -len(press) - 3]
        title = re.sub(r'\s+-\s+머니투데이$', '', title)
        out.append({'title': title.strip(), 'press': press, 'date': pub.strftime('%Y-%m-%d'),
                    'link': it.findtext('link'), 'press_url': src.get('url') if src is not None else '',
                    'summary': strip_html(it.findtext('description'))[:300], 'via': 'google'})
    return out


def naver_news(q, d0, d1):
    cid, sec = os.environ.get('NAVER_CLIENT_ID'), os.environ.get('NAVER_CLIENT_SECRET')
    if not (cid and sec):
        return []
    hdr = {'X-Naver-Client-Id': cid, 'X-Naver-Client-Secret': sec}
    out = []
    for start in range(1, 1000, 100):
        url = NAVER + urllib.parse.urlencode({'query': q, 'display': 100, 'start': start, 'sort': 'date'})
        js = json.loads(http_get(url, headers=hdr))
        stop = False
        for it in js.get('items', []):
            pub = parsedate_to_datetime(it['pubDate']).date()
            if pub < d0:
                stop = True
                break
            if pub >= d1:
                continue
            out.append({'title': strip_html(it['title']), 'press': urllib.parse.urlparse(it.get('originallink') or it['link']).netloc,
                        'date': pub.isoformat(), 'link': it.get('originallink') or it['link'], 'press_url': '',
                        'summary': strip_html(it['description'])[:300], 'via': 'naver'})
        if stop or len(js.get('items', [])) < 100:
            break
    return out


def has(text, words):
    return [w for w in words if w in text]


def classify(art, cfg):
    text = art['title'] + ' ' + art['summary']
    flat = text.replace(' ', '')
    tone_text = re.sub('|'.join(map(re.escape, NEUTRALIZE)), ' ', text)   # 고유명사 속 긍정·부정어 무력화
    # 관련성: 제외어 → 제외 / 내역사업 고유어 → 직접 / 수행기관·제도어 → 간접
    for w in cfg.get('exclude', []):
        if all(x in flat for x in w.replace(' ', '').split('+')):
            return dict(relevance='제외', reason=f'제외어:{w}', sub=[])
    sub = [s['label'] for s in cfg['subs'] if any(all(x in flat for x in a.replace(' ', '').split('+')) for a in s['anchors'])]
    if sub:
        rel = '직접'
    elif any(all(x in flat for x in a.replace(' ', '').split('+')) for a in cfg.get('context', [])):
        hit = [w for w in cfg.get('context_exclude', []) if all(x in flat for x in w.replace(' ', '').split('+'))]
        if hit:   # 수행기관 기사이나 다른 세부사업(소상공인·창업·공공구매 등) 소관인 경우
            return dict(relevance='제외', reason=f'타 사업(수행기관 동일):{hit[0]}', sub=[])
        rel, sub = '간접', ['수행기관·제도환경']
    else:
        return dict(relevance='제외', reason='사업 고유어 없음', sub=[])
    neg, pos = has(tone_text, NEG + cfg.get('neg_extra', [])), has(tone_text, POS + cfg.get('pos_extra', []))
    info, pol = has(art['title'], INFO), has(tone_text, POLICY)
    if len(neg) > len(pos):
        tone, kind = '부정', '문제제기·비판'
    elif pos and not neg:
        tone, kind = '긍정', '성과·호평'
    elif pos and neg:
        tone, kind = '혼재', '성과·과제 병기'
    else:
        tone, kind = '중립', ('정책·제도 동향' if pol else '안내·홍보')
    if tone == '긍정' and info and not has(re.sub('|'.join(map(re.escape, NEUTRALIZE)), ' ', art['title']), POS):
        tone, kind = '중립', '안내·홍보'          # 제목이 모집·개최 안내이고 요약에만 긍정어가 있는 경우
    return dict(relevance=rel, sub=sub, tone=tone, kind=kind, cues={'neg': neg, 'pos': pos, 'info': info})


def cluster(arts, thr=0.45, days=4):
    """같은 보도자료 기사 묶음: 제목 2-gram 유사도 ≥ thr 이고 일자 차 ≤ days"""
    arts.sort(key=lambda a: a['date'])
    groups = []
    for a in arts:
        g_a = grams(norm_title(a['title']))
        d_a = dt.date.fromisoformat(a['date'])
        best = None
        for g in groups[::-1]:
            if (d_a - g['_d']).days > days:
                break
            if jacc(g_a, g['_g']) >= thr:
                best = g
                break
        if best:
            best['articles'].append(a)
        else:
            groups.append({'_g': g_a, '_d': d_a, 'articles': [a]})
    out = []
    for g in groups:
        arts_g = g['articles']
        rep = max(arts_g, key=lambda x: (x['press'] in MAJOR, len(x['summary'])))
        cid = hashlib.sha1(norm_title(arts_g[0]['title']).encode()).hexdigest()[:10]
        out.append({'id': cid, 'date': arts_g[0]['date'], 'title': rep['title'], 'press': rep['press'], 'link': rep['link'],
                    'count': len({x['press'] for x in arts_g}), 'presses': sorted({x['press'] for x in arts_g}),
                    'queries': sorted({q for x in arts_g for q in x['_q']}),
                    'articles': [{k: x[k] for k in ('date', 'press', 'title', 'link', 'via')} for x in arts_g]})
    return out


MAJOR = {'연합뉴스', '조선일보', '중앙일보', '동아일보', '한겨레', '경향신문', '한국일보', '매일경제', '한국경제', '서울경제',
         '머니투데이', '이데일리', '아시아경제', '헤럴드경제', '파이낸셜뉴스', '뉴시스', '뉴스1', 'KBS', 'MBC', 'SBS',
         'Chosunbiz', '전자신문', '세계일보', '국민일보', '서울신문', '대한민국 정책브리핑', '중소기업뉴스'}


def apply_review(groups, review):
    """검토자 판정: id 또는 제목 일부(match)로 지정. 지정 필드(relevance·tone·kind·sub·issue·finding·note)를 덮어씀"""
    hit = 0
    for r in review:
        if not any(g['id'] == r.get('id') or (r.get('match') and r['match'] in g['title'] + ' '.join(a['title'] for a in g['articles'])) for g in groups):
            print(f'  [검토] 대응 묶음 없음: {r.get("match") or r.get("id")}', file=sys.stderr)
        for g in groups:
            if g['id'] == r.get('id') or (r.get('match') and r['match'] in g['title'] + ' '.join(a['title'] for a in g['articles'])):
                for k in ('relevance', 'tone', 'kind', 'sub', 'issue', 'finding', 'note'):
                    if k in r:
                        g[k] = r[k]
                g['reviewed'] = True
                hit += 1
    return hit


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('config'); ap.add_argument('program'); ap.add_argument('out')
    ap.add_argument('--from', dest='d0', default='2026-01-01'); ap.add_argument('--to', dest='d1', default='2026-12-31')
    ap.add_argument('--cache'); ap.add_argument('--review')
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding='utf-8'))['programs'][a.program]
    d0 = dt.date.fromisoformat(a.d0)
    d1 = dt.date.fromisoformat(a.d1) + dt.timedelta(days=1)
    raw = []
    for q in cfg['queries']:
        got = google_news(q, d0, d1, a.cache) + naver_news(q, d0, d1)
        print(f'  {len(got):4d}  {q}', file=sys.stderr)
        for x in got:
            x['_q'] = [q]
        raw += got
    # 동일 기사(언론사+정규화 제목) 병합
    uniq = {}
    for x in raw:
        if not (a.d0 <= x['date'] <= a.d1):
            continue
        k = (x['press'], norm_title(x['title']))
        if k in uniq:
            uniq[k]['_q'] = sorted(set(uniq[k]['_q'] + x['_q']))
        else:
            uniq[k] = x
    arts = list(uniq.values())
    for x in arts:
        x.update(classify(x, cfg))
    keep = [x for x in arts if x['relevance'] != '제외']
    groups = cluster(keep)
    # 묶음 단위 분류: 대표 기사 기준 + 묶음 내 부정 기사 존재 시 부정 우선
    by = {(x['press'], norm_title(x['title'])): x for x in keep}
    for g in groups:
        members = [by[(m['press'], norm_title(m['title']))] for m in g['articles']]
        tones = [m['tone'] for m in members]
        rep = members[0] if '부정' not in tones else next(m for m in members if m['tone'] == '부정')
        g.update(relevance='직접' if any(m['relevance'] == '직접' for m in members) else '간접',
                 sub=sorted({s for m in members for s in m['sub']}), tone=rep['tone'], kind=rep['kind'], cues=rep['cues'])
    nrev, review_summary = 0, []
    if a.review and os.path.exists(a.review):
        rv = json.load(open(a.review, encoding='utf-8'))
        nrev = apply_review(groups, rv['items'] if isinstance(rv, dict) else rv)
        review_summary = rv.get('summary', []) if isinstance(rv, dict) else []
    groups.sort(key=lambda g: g['date'], reverse=True)
    res = {'program': {'id': a.program, 'name': cfg['name'], 'ministry': cfg['ministry'], 'subs': [s['label'] for s in cfg['subs']]},
           'period': [a.d0, a.d1], 'collected_at': dt.datetime.now().strftime('%Y-%m-%d %H:%M'),
           'sources': ['Google 뉴스 RSS'] + (['네이버 검색 오픈API'] if os.environ.get('NAVER_CLIENT_ID') else []),
           'queries': cfg['queries'],
           'stats': {'raw': len(raw), 'unique': len(arts), 'excluded': len(arts) - len(keep), 'kept': len(keep),
                     'groups': len(groups), 'reviewed': nrev},
           'excluded_sample': sorted([{'date': x['date'], 'press': x['press'], 'title': x['title'], 'reason': x['reason']}
                                      for x in arts if x['relevance'] == '제외'], key=lambda x: x['date'], reverse=True),
           'review_summary': review_summary, 'groups': groups}
    os.makedirs(os.path.dirname(a.out) or '.', exist_ok=True)
    json.dump(res, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(res['stats'], ensure_ascii=False), file=sys.stderr)


if __name__ == '__main__':
    main()
