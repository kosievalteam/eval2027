"""카드 자료(slim JSON)와 목록 본문(HTML 조각)을 Supabase(eval2027_app_meta·eval2027_programs)에 적재.
Usage:
  SEED_TOKEN=<1회용 토큰> python3 -I tools/push_supabase.py card/config.js slim.json index_body.html

· 적재는 1회용 함수 public.eval2027_seed_upload(토큰 확인, security definer)를 부름. 평소에는 이 함수가 없음
  1) Supabase SQL 편집기(또는 MCP)에서 supabase/seed_upload.sql 의 <TOKEN>을 임의 문자열로 바꿔 실행
  2) 같은 토큰을 SEED_TOKEN 으로 주고 이 스크립트 실행
  3) supabase/seed_upload.sql 맨 아래 정리 구문(drop)을 실행해 함수·토큰 삭제
· slim.json: tools/build_card.py ... --budget data/openfiscal_budget.json --dump-json slim.json
· index_body.html: tools/build_index.py ... --supabase --dump-body index_body.html
· 초안(drafts)은 건드리지 않음. 사업이 빠지면 그 사업의 programs 행은 남으므로 필요하면 SQL로 지움"""
import json, os, re, sys, urllib.request

cfg_path, slim_path, body_path = sys.argv[1:4]
cfg = open(cfg_path, encoding='utf-8').read()
URL = re.search(r'url:\s*"([^"]+)"', cfg).group(1)
KEY = re.search(r'key:\s*"([^"]+)"', cfg).group(1)
PREFIX = re.search(r'prefix:\s*"([^"]*)"', cfg).group(1)   # 표·함수 이름 앞에 붙는 말(eval2027_)
TOKEN = os.environ['SEED_TOKEN']
slim = json.load(open(slim_path, encoding='utf-8'))
body = open(body_path, encoding='utf-8').read()


def rpc(kind, payload):
    req = urllib.request.Request(URL + '/rest/v1/rpc/' + PREFIX + 'seed_upload', method='POST',
                                 data=json.dumps({'tok': TOKEN, 'kind': kind, 'payload': payload}, ensure_ascii=False).encode('utf-8'),
                                 headers={'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json'})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read() or b'0')
        except urllib.error.HTTPError as e:
            raise SystemExit(f'{kind}: HTTP {e.code} {e.read().decode("utf-8", "replace")[:300]}')
        except OSError as e:
            if attempt == 3:
                raise
            print('  재시도', kind, e)


meta = {k: slim.get(k) for k in ('years', 'fiscal_meta', 'fiscal_rows', 'coverage', 'jobs_meta', 'budget_meta', 'targets_meta')}
meta['index_body'] = body
print('app_meta', rpc('meta', meta), '행')
P = slim['programs']
n = 0
for i in range(0, len(P), 20):
    n += rpc('programs', P[i:i + 20])
print('programs', n, '행 /', len(P))
