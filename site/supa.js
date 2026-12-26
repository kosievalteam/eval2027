/* supa.js — Supabase 로그인·REST (외부 라이브러리 없음, biz_info와 같은 방식)
   · config.js 의 window.SUPA = {url, key} 를 씀(publishable 키: 공개되어도 되는 값, 접근 통제는 RLS)
   · 로그인 화면은 이 파일이 그려 넣음. 로그인하면 SB.ready() 가 풀리고 앱이 자료를 불러옴
   · 가입은 @kosi.re.kr 또는 허용 명단(allowed_emails) 이메일만 가능(서버 트리거가 거부) */
(function(){
  const C = window.SUPA || {}, KEY = 'eval2027.sb.session.v2', PRE = C.prefix || '';   // v2: 프로젝트 이전으로 옛 로그인 정보는 쓰지 않음
  // 화면 코드는 짧은 이름(programs, rpc/is_admin)을 쓰고, 요청을 보낼 때 접두어를 붙임
  const named = path => path.startsWith('rpc/') ? 'rpc/' + PRE + path.slice(4) : PRE + path;
  let S = null;
  try{ S = JSON.parse(localStorage.getItem(KEY) || 'null'); }catch(e){}
  const save = s => { S = s; try{ s ? localStorage.setItem(KEY, JSON.stringify(s)) : localStorage.removeItem(KEY); }catch(e){} };
  const H = extra => Object.assign({apikey: C.key, 'Content-Type': 'application/json'}, extra || {});
  function msg(j){
    const m = String(j.msg || j.error_description || j.message || j.error || '요청 실패');
    if(/Invalid login credentials/i.test(m)) return '이메일 또는 비밀번호가 맞지 않습니다.';
    if(/Email not confirmed/i.test(m)) return '이메일 인증 전입니다. 가입할 때 받은 메일의 링크를 먼저 눌러 주세요.';
    if(/가입할 수 없는|Database error saving new user/i.test(m)) return '가입할 수 없는 이메일입니다(@kosi.re.kr 또는 등록된 이메일만 가능).';
    if(/already registered|already been registered/i.test(m)) return '이미 가입된 이메일입니다. 로그인해 주세요.';
    if(/Password should be/i.test(m)) return '비밀번호는 6자 이상이어야 합니다.';
    if(/rate limit/i.test(m)) return '요청이 너무 잦습니다. 잠시 후 다시 시도해 주세요.';
    return m;
  }
  async function auth(path, body){
    const r = await fetch(C.url + '/auth/v1/' + path, {method: 'POST', headers: H(), body: JSON.stringify(body)});
    const j = await r.json().catch(() => ({}));
    if(!r.ok) throw new Error(msg(j));
    return j;
  }
  function keep(j){
    save({access_token: j.access_token, refresh_token: j.refresh_token,
          expires_at: j.expires_at || (Date.now() / 1000 + (+j.expires_in || 3600)),
          user: {id: j.user && j.user.id, email: j.user && j.user.email}});
  }
  async function token(){
    if(!S) return null;
    if(S.expires_at - 60 < Date.now() / 1000){
      try{ keep(await auth('token?grant_type=refresh_token', {refresh_token: S.refresh_token})); }
      catch(e){ save(null); return null; }
    }
    return S.access_token;
  }
  async function rest(path, opt){
    opt = opt || {};
    const t = await token();
    if(!t) throw Object.assign(new Error('로그인이 필요합니다'), {code: 'unauthenticated'});
    const r = await fetch(C.url + '/rest/v1/' + named(path), {method: opt.method || 'GET',
      headers: H(Object.assign({Authorization: 'Bearer ' + t}, opt.headers || {})),
      body: opt.body === undefined ? undefined : JSON.stringify(opt.body)});
    if(r.status === 401){ save(null); throw Object.assign(new Error('로그인이 만료되었습니다. 새로고침 후 다시 로그인해 주세요.'), {code: 'unauthenticated'}); }
    if(!r.ok){ const j = await r.json().catch(() => ({})); throw Object.assign(new Error(msg(j)), {code: j.code || String(r.status)}); }
    const txt = await r.text();
    return txt ? JSON.parse(txt) : null;
  }
  // 가입 확인 메일의 링크로 돌아오면 주소 # 뒤에 토큰이 붙어 옴 → 세션으로 저장하고 주소 정리
  function fromHash(){
    const h = location.hash.slice(1);
    if(!/access_token=/.test(h)) return;
    const q = new URLSearchParams(h);
    const at = q.get('access_token');
    let email = '', id = '';
    try{ const p = JSON.parse(atob(at.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))); email = p.email || ''; id = p.sub || ''; }catch(e){}
    keep({access_token: at, refresh_token: q.get('refresh_token'), expires_at: +q.get('expires_at') || 0, expires_in: +q.get('expires_in') || 3600, user: {id, email}});
    try{ history.replaceState(null, '', location.pathname + location.search); }catch(e){}
  }
  const CSS = `
  html.sb-locked .app{display:none}
  .sb-login{min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;background:#f4f7f9}
  .sb-box{width:min(360px,100%);background:#fff;border:1px solid #e3e8ee;border-radius:12px;padding:26px 24px;box-shadow:0 1px 2px rgba(15,23,42,.04)}
  .sb-box h1{margin:0 0 4px;font-size:19px;font-weight:800;color:#004a52;background:none;-webkit-text-fill-color:currentColor}
  .sb-box .sb-sub{font-size:11.5px;color:#63707e;font-weight:700;margin-bottom:18px}
  .sb-box label{display:block;font-size:11.5px;font-weight:700;color:#63707e;margin:10px 0 5px}
  .sb-box input{width:100%;padding:9px 11px;border:1px solid #e3e8ee;border-radius:9px;font:inherit;font-size:16px;background:#fff;color:#1f2a37;outline:none}
  .sb-box input:focus{border-color:#00646e;box-shadow:0 0 0 3px rgba(0,100,110,.14)}
  .sb-box button{width:100%;margin-top:16px;padding:10px;border:none;border-radius:9px;background:#00646e;color:#fff;font:inherit;font-size:14px;font-weight:800;cursor:pointer}
  .sb-box button:hover{background:#004a52} .sb-box button[disabled]{opacity:.55;cursor:default}
  .sb-err{margin-top:12px;font-size:12px;color:#b45309;font-weight:700;line-height:1.55}
  .sb-msg{margin-top:12px;font-size:12px;color:#004a52;font-weight:700;line-height:1.55}
  .sb-switch{margin-top:16px;font-size:11.5px;color:#63707e;text-align:center}
  .sb-switch a{color:#004a52;font-weight:700;text-decoration:none;cursor:pointer} .sb-switch a:hover{text-decoration:underline}`;
  function ui(done){
    document.documentElement.classList.add('sb-locked');
    const st = document.createElement('style'); st.textContent = CSS; document.head.appendChild(st);
    const w = document.createElement('div'); w.className = 'sb-login';
    w.innerHTML = `
    <form class="sb-box" id="sbLogin">
      <h1>2027년 성과평가 관리</h1><div class="sb-sub">중소벤처기업연구원 정책평가팀 · 로그인한 구성원만 열람</div>
      <label for="sbEmail">이메일</label><input type="email" id="sbEmail" autocomplete="username" required>
      <label for="sbPw">비밀번호</label><input type="password" id="sbPw" autocomplete="current-password" required>
      <button type="submit">로그인</button><div class="sb-err" id="sbLoginErr"></div>
      <div class="sb-switch">계정이 없으신가요? <a id="sbToSignup">회원가입</a></div>
    </form>
    <form class="sb-box" id="sbSignup" hidden>
      <h1>회원가입</h1><div class="sb-sub">@kosi.re.kr 이메일 또는 등록된 이메일만 가입할 수 있습니다</div>
      <label for="sbSuEmail">이메일</label><input type="email" id="sbSuEmail" autocomplete="username" placeholder="이름@kosi.re.kr" required>
      <label for="sbSuPw">비밀번호</label><input type="password" id="sbSuPw" autocomplete="new-password" minlength="6" required>
      <label for="sbSuPw2">비밀번호 확인</label><input type="password" id="sbSuPw2" autocomplete="new-password" minlength="6" required>
      <button type="submit">가입하기</button><div class="sb-err" id="sbSuErr"></div><div class="sb-msg" id="sbSuMsg"></div>
      <div class="sb-switch">이미 계정이 있으신가요? <a id="sbToLogin">로그인</a></div>
    </form>`;
    document.body.insertBefore(w, document.body.firstChild);
    const $ = id => document.getElementById(id);
    $('sbToSignup').onclick = () => { $('sbLogin').hidden = true; $('sbSignup').hidden = false; };
    $('sbToLogin').onclick = () => { $('sbSignup').hidden = true; $('sbLogin').hidden = false; };
    $('sbLogin').onsubmit = async e => {
      e.preventDefault(); const b = e.target.querySelector('button'); b.disabled = true; $('sbLoginErr').textContent = '';
      try{
        keep(await auth('token?grant_type=password', {email: $('sbEmail').value.trim(), password: $('sbPw').value}));
        w.remove(); document.documentElement.classList.remove('sb-locked'); done(S.user);
      }catch(err){ $('sbLoginErr').textContent = err.message; b.disabled = false; }
    };
    $('sbSignup').onsubmit = async e => {
      e.preventDefault(); $('sbSuErr').textContent = ''; $('sbSuMsg').textContent = '';
      const email = $('sbSuEmail').value.trim().toLowerCase();
      if($('sbSuPw').value !== $('sbSuPw2').value){ $('sbSuErr').textContent = '비밀번호 확인이 일치하지 않습니다.'; return; }
      const b = e.target.querySelector('button'); b.disabled = true;
      try{
        const back = encodeURIComponent(location.origin + location.pathname);
        const j = await auth('signup?redirect_to=' + back, {email, password: $('sbSuPw').value});
        if(j.access_token){ keep(j); w.remove(); document.documentElement.classList.remove('sb-locked'); done(S.user); return; }
        $('sbSuMsg').textContent = `${email}로 확인 메일을 보냈습니다. 메일의 링크를 누르면 가입이 끝나고 이 화면으로 돌아옵니다.`;
      }catch(err){ $('sbSuErr').textContent = err.message; }
      b.disabled = false;
    };
  }
  window.SB = {
    ready(){
      fromHash();
      return new Promise(res => {
        if(!C.url || !C.key){ throw new Error('config.js 에 Supabase 주소·키가 없습니다'); }
        if(S) token().then(t => t ? res(S.user) : ui(res)); else ui(res);
      });
    },
    user: () => S && S.user,
    rest,
    // Storage(비공개 버킷): GET → Blob, POST → 업로드(덮어쓰기 없음), DELETE → 삭제. 권한은 storage.objects RLS
    async storage(method, bucket, path, body){
      const t = await token();
      if(!t) throw Object.assign(new Error('로그인이 필요합니다'), {code: 'unauthenticated'});
      const p = String(path).split('/').map(encodeURIComponent).join('/');
      const url = C.url + '/storage/v1/object/' + (method === 'GET' ? 'authenticated/' : '') + PRE + bucket + '/' + p;
      const h = {apikey: C.key, Authorization: 'Bearer ' + t};
      if(method === 'POST'){ h['Content-Type'] = (body && body.type) || 'application/octet-stream'; h['x-upsert'] = 'false'; }
      const r = await fetch(url, {method, headers: h, body: method === 'POST' ? body : undefined});
      if(r.status === 401){ throw Object.assign(new Error('로그인이 만료되었습니다. 새로고침 후 다시 로그인해 주세요.'), {code: 'unauthenticated'}); }
      if(!r.ok){ const j = await r.json().catch(() => ({})); throw Object.assign(new Error(msg(j)), {code: String(j.statusCode || r.status)}); }
      return method === 'GET' ? r.blob() : r.json().catch(() => null);
    },
    async logout(){
      try{ const t = S && S.access_token; if(t) await fetch(C.url + '/auth/v1/logout', {method: 'POST', headers: H({Authorization: 'Bearer ' + t})}); }catch(e){}
      save(null); location.reload();
    }
  };
})();
