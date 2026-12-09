"""history.json + openfiscal_results.json -> card/index.html (전체 평가사업 목록)
Usage: python3 -I tools/build_index.py data/history.json data/openfiscal_results.json card/index.html [--from 2020] [--supabase --dump-body body.html]
--supabase: 표 없이 화면만 만든 배포본(로그인 후 Supabase app_meta.index_body를 받아 그림, 같은 폴더의 config.js·supa.js 필요)
--dump-body: 목록 본문(패널·KPI·표·각주) HTML 조각을 파일로 저장(tools/push_supabase.py 적재용)

① ’27 평가대상 사업: 선정안(’26년 기준 세부사업 162개, tools/build_targets.py로 결합한 history의 target 표식). 사업정보로 링크
② 이력카드 수록 사업: xlsx(개선필요사업 등급추이) 99개(card 표식). 등급 추이·저성과 횟수·원문 수합·이행 회신·열린재정 ’26 결과, 카드 링크
③ 열린재정 수록 중소기업지원사업평가 전체 사업: ’21~’25 중소기업지원사업평가 결과 + ’26 통합재정사업평가 중 평가유형에 '중소기업'이 포함된 사업
"""
import sys, json, re, html, collections
args = sys.argv[1:]
y_from = args.pop(args.index('--from') + 1) if '--from' in args else '2020'
if '--from' in args: args.remove('--from')
supa = '--supabase' in args
if supa: args.remove('--supabase')
dump_body = args.pop(args.index('--dump-body') + 1) if '--dump-body' in args else None
if '--dump-body' in args: args.remove('--dump-body')
hist_path, fiscal_path, out = args[:3]
H = json.load(open(hist_path, encoding='utf-8'))
F = json.load(open(fiscal_path, encoding='utf-8'))
YEARS = [str(y) for y in H['years'] if str(y) >= y_from]
esc = html.escape


def mn(m):                                   # '산업통상자원부 (기후부 이관: 26년)' -> '산업통상자원부'
    return re.sub(r'\s*\(.*?\)\s*', '', m or '').strip()


# ---------- ① 카드 수록 사업
allp = H['programs']
progs = sorted([p for p in allp if p.get('card', True)], key=lambda p: (mn(p['ministry']), p['name']))
targets = sorted([p for p in allp if p.get('target')], key=lambda p: p['t27']['seq'])
TM = H.get('targets_meta')
link_of = {}                                 # (열린재정 소관, 세부사업명) -> (사업 id, 화면)
for p in allp:
    for y, rs in p.get('fiscal', {}).items():
        for r in rs:
            link_of[(r['ministry'], r['src_name'])] = (p['id'], 'info' if p.get('target') else 'hist')

# ---------- ② 열린재정 중소기업지원사업평가 전체
uni = collections.OrderedDict()              # (ministry, name) -> {year: [result(+type)]}
for r in F['rows']:
    if r['system'] == '중소기업지원사업평가' or (r['system'] == '통합재정사업평가' and '중소기업' in (r['type'] or '')):
        k = (r['ministry'], r['name'])
        uni.setdefault(k, {'account': r['account'], 'program': r['program'], 'years': {}})
        uni[k]['years'].setdefault(r['year'], []).append(r['result'] + ('' if r['system'] == '중소기업지원사업평가' else ' · ' + (r['type'] or '')))
uni_rows = sorted(uni.items(), key=lambda kv: (kv[0][0], kv[0][1]))
UYEARS = [y for y in ['2021', '2022', '2023', '2024', '2025', '2026'] if y >= y_from]

LOW = {'미흡', '개선필요', '개선', '감액', '폐지'}
WARN = {'사업개선'}
OK = {'우수', '양호', '정상추진'}


def cls(g):
    g = (g or '').split(' · ')[0]
    return 'g-none' if not g else 'g-cut' if g == '감액' else 'g-bad' if g in LOW else 'g-warn' if g in WARN else 'g-ok' if g in OK else 'g-mid'


def chip(g):
    return f'<span class="chip {cls(g)}">{esc(g)}</span>' if g else '<span class="chip g-none">·</span>'


# ---------- 앱 셸 CSS: card/template.html의 '앱 셸' 블록을 그대로 사용(biz_info 디자인, 카드와 동일)
import os
_tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'card', 'template.html'), encoding='utf-8').read()
SHELL_CSS = _tpl[_tpl.index('/* ---- 앱 셸'):_tpl.index('/* ---- 사업정보 */')]
n_low = sum(1 for p in progs if any(p['grade'].get(y) in ('미흡', '개선필요') for y in YEARS))
n_find = sum(1 for p in progs if any(v and not v[0].get('sample') and y >= y_from for y, v in p['findings'].items()))
n_act = sum(1 for p in progs if any(v and not v[0].get('sample') and y >= y_from for y, v in p['actions'].items()))
n_link = sum(1 for (m, n), _ in uni_rows if (m, n) in link_of)

ministries = sorted({mn(p['ministry']) for p in allp} | {k[0] for k, _ in uni_rows})
fmtn = lambda v: '-' if v is None else f'{v:,.0f}'
rows0 = []
for p in targets:
    t = p['t27']
    lows = [y for y in YEARS if p['grade'].get(y) in ('미흡', '개선필요')]
    rows0.append(f'''<tr data-m="{esc(mn(p['ministry']))}" data-t="{esc(mn(p['ministry']) + ' ' + p['name'] + ' ' + p['id'] + ' ' + ' '.join(x['name'] for x in t['subs']))}">
<td class="c">{esc(str(t['seq']))}</td>
<td class="m">{esc(mn(p['ministry']))}</td>
<td class="n"><a href="eval_history_card.html#p{p['id']}-info">{esc(p['name'])}</a>{' <a class="tag" href="eval_history_card.html#p' + p['id'] + '-hist">이력카드</a>' if p.get('card') else ''}<br><span class="sub">{esc(t['account'] or '')} · {esc(p['id'])} · 내역 {len(t['subs'])}개</span></td>
<td>{esc(t['field'] or '-')}</td>
<td class="c r" data-s="{t['budget26'] or 0}">{fmtn(t['budget26'])}</td>
{''.join(f'<td>{chip(p["grade"].get(y))}</td>' for y in YEARS)}
<td class="c">{len(lows) if lows else '-'}</td></tr>''')
n_both = sum(1 for p in targets if p.get('card'))
bud_t = sum(p['t27']['budget26'] or 0 for p in targets)

rows1 = []
for p in progs:
    lows = [y for y in YEARS if p['grade'].get(y) in ('미흡', '개선필요')]
    fy = sorted(y for y, v in p['findings'].items() if v and not v[0].get('sample') and y >= y_from)
    ay = sorted(y for y, v in p['actions'].items() if v and not v[0].get('sample') and y >= y_from)
    f26 = [r['result'] + (' · 일자리' if r['system'] == '일자리사업평가' else (' · ' + r['type'] if r.get('type') and r['type'] != '-' else ''))
           for r in p.get('fiscal', {}).get('2026', []) if r['system'] != '중소기업지원사업평가']
    rows1.append(f'''<tr data-m="{esc(mn(p['ministry']))}" data-t="{esc(mn(p['ministry']) + ' ' + p['name'] + ' ' + p['id'])}">
<td class="m">{esc(mn(p['ministry']))}</td>
<td class="n"><a href="eval_history_card.html#p{p['id']}-hist">{esc(p['name'])}</a><br><span class="sub">{esc(p['fund'] or '')} · {esc(p['id'])} · {esc(p['budget_code'] or '-')}</span></td>
{''.join(f'<td>{chip(p["grade"].get(y))}</td>' for y in YEARS)}
<td class="c"><b>{len(lows)}</b></td>
<td class="c">{('●' if fy else '') + (' ' + '·'.join(y[2:] for y in fy) if fy else '-')}</td>
<td class="c">{('·'.join(y[2:] for y in ay)) if ay else '-'}</td>
<td>{''.join(chip(x) for x in f26) or '<span class="chip g-none">·</span>'}</td>
<td class="sub">{esc(p.get('exclude') or '')}</td></tr>''')

rows2 = []
for (m, n), v in uni_rows:
    pid = link_of.get((m, n))
    name = f'<a href="eval_history_card.html#p{pid[0]}-{pid[1]}">{esc(n)}</a> <span class="tag">{"평가대상" if pid[1] == "info" else "이력카드"}</span>' if pid else esc(n)
    rows2.append(f'''<tr data-m="{esc(m)}" data-t="{esc(m + ' ' + n + ' ' + (v['program'] or ''))}" data-c="{1 if pid else 0}">
<td class="m">{esc(m)}</td>
<td class="n">{name}<br><span class="sub">{esc(v['account'] or '')} · {esc(v['program'] or '')}</span></td>
{''.join('<td>' + (''.join(chip(x) for x in v['years'].get(y, [])) or '<span class="chip g-none">·</span>') + '</td>' for y in UYEARS)}
</tr>''')

BOOT_SB = '''SB.ready().then(async user => {
  const who = document.querySelector('.hero .who');
  if(who){ const s = document.createElement('span'); s.textContent = user.email || ''; const b = document.createElement('button'); b.type = 'button'; b.textContent = '로그아웃'; b.onclick = () => SB.logout(); who.prepend(s); who.append(b); }
  const r = await SB.rest('app_meta?key=eq.index_body&select=value');
  if(!r.length) throw new Error('이 계정으로 읽을 수 있는 자료가 없습니다(구성원 이메일인지 확인)');
  document.getElementById('idxbody').outerHTML = r[0].value; init();
}).catch(e => { document.getElementById('idxbody').textContent = '자료를 불러오지 못했습니다: ' + (e && e.message || e); });'''
HEAD = f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>2027년 성과평가 관리 · 전체 사업 목록</title>
<style>
:root{{--paper:#f4f7f9;--sheet:#fff;--head:#f8fafc;--ink:#1f2a37;--ink-2:#63707e;--ink-3:#8a8d8f;--line:#e3e8ee;--line-2:#eef5f5;--teal:#00646e;--teal-deep:#004a52;--green:#00a56e;--teal-soft:#e2f0f0;--navy:#173a6d;--navy-soft:#e2f0f0;
--bad:#b45309;--bad-soft:#fbeee2;--warn:#8a6100;--warn-soft:#fde68a;--ok:#1e7d3c;--ok-soft:#e8f7ee;--mid:#004a52;--mid-soft:#e2f0f0;--none:#b6bcc6;--row-hover:#f8fbff;--dim-bg:#f6f7f9;--dim-ink:#b6bcc6;
--display:"KoPubWorldDotum","Pretendard","Malgun Gothic","맑은 고딕",system-ui,sans-serif;--body:"KoPubWorldDotum","Pretendard","Malgun Gothic","맑은 고딕",system-ui,sans-serif;--mono:"KoPubWorldDotum","Pretendard","Malgun Gothic","맑은 고딕",system-ui,sans-serif}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--paper);color:var(--ink);font-family:var(--body);font-size:13.5px;line-height:1.5}}
.wrap{{max-width:1280px;margin:0 auto;display:flex;flex-direction:column;gap:16px}}
html,body{{height:100%}}
{SHELL_CSS}
.rail a.ghead{{display:block;text-decoration:none}}
.head2{{border-bottom:2px solid var(--teal);padding-bottom:12px;margin-bottom:12px}}
.eyebrow{{font-size:11.5px;color:var(--teal);font-weight:700}}
h1{{font-family:var(--display);font-size:28px;font-weight:900;letter-spacing:-0.5px;line-height:1.15;margin:4px 0 0}}
h1 small{{display:block;font-family:var(--body);font-size:13px;font-weight:400;color:var(--ink-2);margin-top:4px}}
.ctl{{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;color:var(--ink-2);font-size:13px}}
.ctl input,.ctl select{{font:inherit;padding:9px 11px;border:1px solid var(--line);border-radius:9px;background:var(--sheet);color:var(--ink)}}
.ctl input:focus,.ctl select:focus{{outline:none;border-color:var(--teal);box-shadow:0 0 0 3px var(--teal-soft)}}
.ctl input[type=checkbox]{{accent-color:var(--teal)}}
.ctl input{{flex:1 1 240px;min-width:0}}
.ctl label{{display:flex;gap:6px;align-items:center;white-space:nowrap}}
.ctl .cnt{{margin-left:auto;font-size:12px;font-weight:700;color:var(--teal);font-variant-numeric:tabular-nums}}
h2{{font-size:16px;font-weight:800;margin:8px 0 0;display:flex;gap:10px;align-items:baseline}}
h2 .n{{font-size:12px;color:var(--teal);font-weight:800}}
h2 .hint{{font-size:12px;font-weight:400;color:var(--ink-3);margin-left:auto}}
.box{{background:var(--sheet);border:1px solid var(--line);border-radius:12px;overflow:auto}}
table{{border-collapse:collapse;width:100%;min-width:980px}}
th,td{{padding:6px 6px;border-bottom:1px solid var(--line-2);text-align:center;vertical-align:top;font-size:12.5px}}
td:last-child{{max-width:9em}}
th{{position:sticky;top:0;background:var(--dim-bg);color:var(--ink-2);font-weight:700;font-size:12px;cursor:pointer;white-space:nowrap;z-index:1;box-shadow:inset 0 -2px 0 var(--line)}}
th:hover{{color:var(--teal)}}
tbody tr:hover td{{background:var(--line-2)}}
th.n,td.n,th.m,td.m{{text-align:left}}
td.m{{white-space:nowrap;color:var(--ink-2)}}
td.n{{min-width:16em}}
td.c{{font-variant-numeric:tabular-nums;font-weight:700}}
td.r{{text-align:right}}
.sub{{font-size:11px;color:var(--ink-3)}}
a{{color:var(--teal);text-decoration:none;font-weight:700}} a:hover{{text-decoration:underline}}
.chip{{display:inline-block;min-width:3.6em;padding:2px 8px;border-radius:999px;font-size:11.5px;font-weight:700;line-height:1.3;border:1px solid transparent;margin:1px 0;white-space:nowrap}}
.g-bad{{background:var(--bad-soft);color:var(--bad)}} .g-ok{{background:var(--ok-soft);color:var(--ok)}} .g-mid{{background:var(--mid-soft);color:var(--mid)}}
.g-warn{{background:var(--warn-soft);color:var(--ink)}} .g-cut{{background:var(--bad);color:#fff}} .g-none{{color:var(--dim-ink);border:1px dashed var(--dim-ink);min-width:0;font-weight:400}}
.tag{{font-size:10.5px;padding:1px 6px;border-radius:6px;background:var(--teal-soft);color:var(--teal-deep);font-weight:700;vertical-align:1px}}
.note{{font-size:12px;color:var(--ink-3);line-height:1.6}}
tr.hide{{display:none}}
footer{{border-top:1px solid var(--line);padding-top:10px;font-size:11.5px;color:var(--ink-3);line-height:1.7}}
</style></head><body><div class="app">
<div class="hero">
  <div class="htitle"><span class="tagline">중소기업 지원사업 성과평가</span><h1>2027년 성과평가 관리</h1></div>
  <div class="who"><span>PROTOTYPE · 2026-10-25</span></div>
</div>
<div class="frame">
<nav class="rail" id="nav" aria-label="기본 메뉴">
  <div class="railgrp on" data-g="info"><a class="ghead on" data-view="info" href="#" onclick="return false">사업정보</a>
    <div class="subs"><a class="rs on" href="#" onclick="return false">전체 사업 목록</a>
      <button class="rs" data-sec="0">① ’27 평가대상</button>
      <button class="rs" data-sec="1">② 이력카드 수록 사업</button>
      <button class="rs" data-sec="2">③ 열린재정 중소기업평가</button>
      <a class="rs" href="eval_history_card.html#p3612300-info">기본 정보</a></div></div>
  <div class="railgrp" data-g="eval"><a class="ghead" data-view="eval" href="eval_history_card.html#p3612300-eval">사업평가</a></div>
  <div class="railgrp" data-g="hist"><a class="ghead" data-view="hist" href="eval_history_card.html#p3612300-hist">평가이력카드</a></div>
</nav>
<div class="main">
'''
BODY = f'''<div class="panel">
<div class="head2"><div class="eyebrow">사업정보 › 전체 사업 목록 · 계속평가 사업 평가이력제(안)</div>
<h1>전체 평가사업 목록<small>① 2027년 평가대상 {len(targets)}개(’26년 기준 세부사업) · ② 평가이력카드 수록 사업 {len(progs)}개(’{YEARS[0][2:]}~’{YEARS[-1][2:]} 개선필요사업 등급추이) · ③ 열린재정 수록 중소기업지원사업평가 전체 사업 {len(uni_rows)}개(’21~’26)</small></h1></div>
<div class="ctl">
<input id="q" type="search" placeholder="부처·사업명·세부사업ID 검색" aria-label="검색">
<select id="m" aria-label="부처"><option value="">전체 부처</option>{''.join(f'<option>{esc(m)}</option>' for m in ministries)}</select>
<label><input type="checkbox" id="onlycard"> ③에서 앱 수록 사업만</label>
<span class="cnt" id="cnt"></span>
</div>
</div>
<div class="kpis">
<div class="kpi"><b>{len(targets)}<small> 개</small></b><span>’27 평가대상 (’26 예산 {bud_t/1e6:.1f}조원)</span></div>
<div class="kpi"><b>{len(progs)}<small> 개</small></b><span>이력카드 수록 (평가대상 {n_both})</span></div>
<div class="kpi alert"><b>{n_low}<small> 개</small></b><span>저성과 이력 ’{YEARS[0][2:]}~’{YEARS[-1][2:]}</span></div>
<div class="kpi"><b>{n_find}<small> / {n_act}</small></b><span>지적 원문 / 이행 회신 사업</span></div>
<div class="kpi"><b>{len(uni_rows)}<small> 개</small></b><span>열린재정 중소기업평가 사업 (앱 수록 {n_link})</span></div>
</div>

<h2 id="sec0"><span class="n">①</span>2027년 평가대상 사업<span class="hint">선정안 연번순 · 사업명을 누르면 사업정보, ‘이력카드’ 표시는 평가이력카드로 이동</span></h2>
<div class="box"><table id="t0"><thead><tr><th>연번</th><th class="m">부처</th><th class="n">세부사업</th><th>SIMS 분야</th><th>’26 예산(백만원)</th>{''.join(f'<th>{y[2:]}</th>' for y in YEARS)}<th>저성과</th></tr></thead>
<tbody>{''.join(rows0)}</tbody></table></div>
<p class="note">{esc(TM['source']) if TM else '평가대상 선정안'} · 세부사업 {len(targets)}개, 내역사업 {TM['subs'] if TM else '-'}개. 등급은 평가이력카드 수록 사업은 등급추이 xlsx, 그 밖의 사업은 열린재정 중소기업지원사업평가 결과(’21~’25, 사업명 일치분 {TM['new_with_grade'] if TM else '-'}개)이며 ’26 등급은 이력카드 수록 사업만 있음.</p>

<h2 id="sec1"><span class="n">②</span>평가이력카드 수록 사업<span class="hint">열 머리글을 누르면 정렬 · 등급은 중소기업지원사업평가, ’26 열린재정은 통합재정사업평가 결과</span></h2>
<div class="box"><table id="t1"><thead><tr><th class="m">부처</th><th class="n">세부사업</th>{''.join(f'<th>{y[2:]}</th>' for y in YEARS)}<th>저성과</th><th>지적 원문</th><th>이행 회신</th><th>’26 타 제도</th><th>비고</th></tr></thead>
<tbody>{''.join(rows1)}</tbody></table></div>
<p class="note">저성과 = 미흡(~’21)·개선필요(’22~) 횟수(표시 연도 {YEARS[0]}~{YEARS[-1]} 기준). 지적 원문·이행 회신은 수합본(’26.10.23)에 실린 평가연도(● 표시, 예시 문안 제외). ’26 타 제도는 열린재정 통합재정사업평가 결과(평가유형 병기)와 일자리사업 평가보고서의 일자리사업평가 등급.</p>

<h2 id="sec2"><span class="n">③</span>열린재정 수록 중소기업지원사업평가 전체 사업<span class="hint">’21~’25 중소기업지원사업평가 결과 · ’26 통합재정사업평가 중 평가유형에 중소기업이 포함된 사업</span></h2>
<div class="box"><table id="t2"><thead><tr><th class="m">소관</th><th class="n">세부사업</th>{''.join(f'<th>{y[2:]}</th>' for y in UYEARS)}</tr></thead>
<tbody>{''.join(rows2)}</tbody></table></div>
<p class="note">열린재정 재정사업평가결과(openfiscaldata.go.kr, {esc(F['meta']['fetched_at'])} 수집) 중 중소기업지원사업평가 {len([r for r in F['rows'] if r['system']=='중소기업지원사업평가'])}행과 ’26년 통합재정사업평가 중소기업 유형 {len([r for r in F['rows'] if r['system']=='통합재정사업평가' and '중소기업' in (r['type'] or '')])}행을 소관·세부사업명으로 묶음. '개선'은 '개선필요'와 같은 등급. 한 연도에 복수 표기는 내역사업 또는 사업명 변경 전후 수록분. '카드' 표식은 ①의 사업과 결합된 행.</p>

<div class="foot"><b>자료</b> ① ’27년 중소기업지원사업 성과평가 대상사업 선정안(9월말, 162ver) ② (’19~’26년) 개선필요사업 등급추이 xlsx, (2026.10.12) 저성과 사업 개선사항 파악 수합본 hwp ③ 열린재정 재정사업평가결과 API(POST /op/ko/br/selectPgrvRsltList.do). 생성 tools/build_index.py</div>
'''
TAIL = f'''</div></div></div>
{'<script src="config.js"></script><script src="supa.js"></script>' if supa else ''}
<script>
function init(){{
const q=document.getElementById('q'), m=document.getElementById('m'), oc=document.getElementById('onlycard'), cnt=document.getElementById('cnt');
function norm(s){{return (s||'').toLowerCase().replace(/\\s/g,'');}}
function apply(){{
  const t=norm(q.value), mm=m.value; let n0=0,n1=0,n2=0;
  document.querySelectorAll('#t0 tbody tr').forEach(r=>{{const ok=(!mm||r.dataset.m===mm)&&(!t||norm(r.dataset.t).includes(t)); r.classList.toggle('hide',!ok); if(ok)n0++;}});
  document.querySelectorAll('#t1 tbody tr').forEach(r=>{{const ok=(!mm||r.dataset.m===mm)&&(!t||norm(r.dataset.t).includes(t)); r.classList.toggle('hide',!ok); if(ok)n1++;}});
  document.querySelectorAll('#t2 tbody tr').forEach(r=>{{const ok=(!mm||r.dataset.m===mm)&&(!t||norm(r.dataset.t).includes(t))&&(!oc.checked||r.dataset.c==='1'); r.classList.toggle('hide',!ok); if(ok)n2++;}});
  cnt.textContent=`① ${{n0}}개 · ② ${{n1}}개 · ③ ${{n2}}개`;
}}
[q,m,oc].forEach(e=>e.addEventListener('input',apply)); apply();
document.querySelectorAll('#nav .rs[data-sec]').forEach(b=>b.addEventListener('click',()=>{{const h=document.getElementById('sec'+b.dataset.sec); if(h) h.scrollIntoView({{behavior:'smooth',block:'start'}});}}));
// 열 정렬(문자 기준, 칩은 텍스트)
document.querySelectorAll('th').forEach((th,i)=>th.addEventListener('click',()=>{{
  const tb=th.closest('table').tBodies[0], rows=[...tb.rows], idx=[...th.parentNode.children].indexOf(th), asc=th.dataset.asc!=='1';
  th.parentNode.querySelectorAll('th').forEach(h=>delete h.dataset.asc); th.dataset.asc=asc?'1':'0';
  const key=c=>c.dataset.s!==undefined?Number(c.dataset.s):c.textContent.trim();
  rows.sort((a,b)=>{{const x=key(a.cells[idx]),y=key(b.cells[idx]); return (typeof x==='number'?x-y:String(x).localeCompare(String(y),'ko',{{numeric:true}}))*(asc?1:-1);}});
  rows.forEach(r=>tb.appendChild(r));
}}));
}}
{BOOT_SB if supa else 'init();'}
</script></body></html>'''
if dump_body:
    open(dump_body, 'w', encoding='utf-8').write(BODY)
page = HEAD + ('<div class="panel" id="idxbody">자료를 불러오는 중…</div>\n' if supa else BODY) + TAIL
open(out, 'w', encoding='utf-8').write(page)
print(out, len(page.encode()) // 1024, 'KB', '| 평가대상', len(targets), '| 카드 수록', len(progs), '| 열린재정 중소기업 전체', len(uni_rows), '| 그중 앱 수록 결합', sum(1 for (m, n), _ in uni_rows if (m, n) in link_of))
