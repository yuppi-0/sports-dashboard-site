// RIZIN共通: データ読み込み・選手ごとの集計
var RZ = (function () {
  var VER = '20270102y';
  function flagEmoji(c) {
    if (!c || !/^[A-Za-z]{2}$/.test(c)) return '';
    var map = {JPN: '🇯🇵'}; return map[c] || '';
  }
  var F3 = {JPN:'🇯🇵',USA:'🇺🇸',BRA:'🇧🇷',KOR:'🇰🇷',RUS:'🇷🇺',CHN:'🇨🇳',AUS:'🇦🇺',CAN:'🇨🇦',FRA:'🇫🇷',GBR:'🇬🇧',ENG:'🇬🇧',GEO:'🇬🇪',KAZ:'🇰🇿',UZB:'🇺🇿',MEX:'🇲🇽',NED:'🇳🇱',THA:'🇹🇭',PHI:'🇵🇭',IRI:'🇮🇷',ARM:'🇦🇲',AZE:'🇦🇿',BLR:'🇧🇾',UKR:'🇺🇦',AGO:'🇦🇴',SAM:'🇼🇸',NZL:'🇳🇿',ESP:'🇪🇸',GER:'🇩🇪',ITA:'🇮🇹',TUR:'🇹🇷',MGL:'🇲🇳',MYA:'🇲🇲',IND:'🇮🇳',TPE:'🇹🇼',POL:'🇵🇱',SWE:'🇸🇪',IRL:'🇮🇪',ARG:'🇦🇷',CUB:'🇨🇺',JAM:'🇯🇲',RSA:'🇿🇦',NGR:'🇳🇬',CMR:'🇨🇲',TJK:'🇹🇯',KGZ:'🇰🇬',HUN:'🇭🇺',CZE:'🇨🇿',BUL:'🇧🇬',SRB:'🇷🇸',CRO:'🇭🇷',LTU:'🇱🇹'};
  function flag(c) { return F3[c] || (c ? '' : ''); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  function cn(s) { return String(s || '').replace(/^:?[a-z]{2,3}:/i, ''); }   // 「:en:」などのWikipediaの言語間リンクの記号を除く
  function key(e, f) { return e.date + '|' + f.a.n + '|' + f.b.n; }
  function load() {
    var t = '?v=' + VER + '&_=' + Math.floor(Date.now() / 3600000);
    return Promise.all([fetch('data/events.json' + t).then(function (r) { return r.json(); }),
      fetch('data/videos.json' + t).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }),
      fetch('data/fighters.json' + t).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }),
      fetch('data/profiles.json' + t).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }),
      fetch('data/videos_other.json' + t).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }),
      fetch('data/fightnotes.json' + t).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }),
      fetch('data/ufc.json' + t).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })]).then(function (a) {
      var prof = a[3] || {}, vo = a[4] || {}, fnotes = a[5] || {};
      var evs = a[0].events, vids = a[1] || {}, car = (a[2] || {}).fighters || {}, fm = {}, byDN = {};
      evs.forEach(function (e) {
        e.fights.forEach(function (f, idx) {
          f.e = e; f.k = key(e, f); f.v = vids[f.k] || null; f.hn = fnotes[f.k] || null; byDN[e.date + '|' + f.a.n] = f; byDN[e.date + '|' + f.b.n] = f;
          [['a', 'b'], ['b', 'a']].forEach(function (p) {
            var me = f[p[0]], op = f[p[1]];
            var o = fm[me.n] || (fm[me.n] = {name: me.n, flag: me.f, W: 0, L: 0, D: 0, N: 0, win: {KO: 0, 一本: 0, 判定: 0, 反則: 0}, loss: {KO: 0, 一本: 0, 判定: 0, 反則: 0}, fights: [], last: ''});
            o.fights.push({f: f, me: me, op: op});
            if (e.date > o.last) { o.last = e.date; if (me.f) o.flag = me.f; }
            if (!f.mma) return;
            o[me.r]++;
            if (me.r === 'W' && o.win[f.mc] != null) o.win[f.mc]++;
            if (me.r === 'L' && o.loss[f.mc] != null) o.loss[f.mc]++;
          });
        });
      });
      var ufc = (a[6] || {}).fighters || {};      // UFCの全選手（RIZIN・日本語の戦績表にいない選手）。戦績はUFCの試合だけ
      Object.keys(ufc).forEach(function (n) {
        if (fm[n] || car[n]) return;
        fm[n] = {name: n, flag: '', W: 0, L: 0, D: 0, N: 0, win: {KO: 0, 一本: 0, 判定: 0, 反則: 0}, loss: {KO: 0, 一本: 0, 判定: 0, 反則: 0}, fights: [], last: '', ufcOnly: true};
        car[n] = ufc[n];
      });
      var list = Object.keys(fm).map(function (k) { var o = fm[k]; o.n = o.W + o.L + o.D + o.N; o.fights.sort(function (x, y) { return x.f.e.date < y.f.e.date ? 1 : -1; }); return o; });
      list.forEach(function (o) {
        o.rizin = {W: o.W, L: o.L, D: o.D, N: o.N}; o.rfights = o.fights; var rt = tally(o.rfights, mmaScope); o.rwin = rt.win; o.rloss = rt.loss; o.rn = o.W + o.L + o.D + o.N; o.lastAll = o.last;
        var cr = car[o.name]; if (!cr) return;
        cr.fights.forEach(function (x) { if (x.d > o.lastAll) o.lastAll = x.d; });
        var r = cr.rec; o.career = cr; o.W = r.W; o.L = r.L; o.D = r.D; o.N = r.N; o.n = r.W + r.L + r.D + r.N;
        o.fights = cr.fights.slice().sort(function (x, y) { return x.d < y.d ? 1 : -1; }).map(function (x) {
          var lk = byDN[x.d + '|' + o.name], isR = !!lk;
          var pf = {e: {date: x.d, title: x.e + (x.n ? '【' + x.n.replace(/<!--.*?-->/g, '') + '】' : '')}, m: x.m, rd: null, tm: '', mma: lk ? lk.mma : true, rule: lk ? lk.rule : '', rk: x.k || '', v: lk ? lk.v : (vo[x.d + '|' + o.name + '|' + x.o] || null), a: {n: o.name}, b: {n: cn(x.o)}, q: isR ? null : x.o + ' vs ' + o.name + ' ' + x.e, rz: isR || /^(超?RIZIN|THE MATCH)/.test(x.e)};
          return {f: pf, me: {r: x.r}, op: {n: cn(x.o)}};
        });
        var tt = tally(o.fights, r.rb ? mmaScope : null); o.win = tt.win; o.loss = tt.loss;    // 帯(勝ち方・負け方)も、表と同じ試合の記録から数える
        var sw = 0, sl = 0, k2; for (k2 in tt.win) sw += tt.win[k2]; for (k2 in tt.loss) sl += tt.loss[k2];
        o.rowsDiff = (sw !== o.W) || (sl !== o.L);   // 上の勝敗数(Wikipediaの合計欄)と、記録から数えた数が違うか
      });
      list.forEach(function (o) {   // AIが書いた紹介文。名試合は日付と相手でデータの試合に結びつけ、結果・決まり手はデータから表示する
        var p = prof[o.name]; if (!p) return;
        o.profile = {s: p.s, b: p.b || [], m: (p.m || []).map(function (m) {
          var f = byDN[m.d + '|' + o.name]; if (!f) return null;
          var me = f.a.n === o.name ? f.a : f.b, op = f.a.n === o.name ? f.b : f.a;
          if (op.n !== m.o) return null;
          return {f: f, r: me.r, op: op.n, t: m.t};
        }).filter(Boolean)};
      });
      list.forEach(function (o) {   // 団体ごとの成績。RIZINはMMAのみ、他団体は全ルールの試合を数える
        var g = {};
        function acc(k, x) {
          var s = g[k] || (g[k] = {W: 0, L: 0, D: 0, N: 0, n: 0, win: {KO: 0, 一本: 0, 判定: 0, その他: 0}, loss: {KO: 0, 一本: 0, 判定: 0, その他: 0}, fights: [], last: ''});
          s.fights.push(x); s.n++; s[x.me.r]++;
          var kk = mclass(x.f.m || ''); if (kk && (x.me.r === 'W' || x.me.r === 'L')) (x.me.r === 'W' ? s.win : s.loss)[kk]++;
          if (x.f.e.date > s.last) s.last = x.f.e.date;
        }
        if (o.career) o.fights.forEach(function (x) { var k = org(x.f.e.title); if (k !== 'RIZIN') acc(k, x); });
        if (o.rn > 0) g['RIZIN'] = {W: o.rizin.W, L: o.rizin.L, D: o.rizin.D, N: o.rizin.N, n: o.rn, win: o.rwin, loss: o.rloss, fights: o.rfights, last: o.last};
        o.orgs = g;
      });
      return {events: evs, fighters: list, byName: fm, vids: vids};
    });
  }
  function videoLink(f) {
    if (f.v) return {url: 'https://www.youtube.com/watch?v=' + f.v.id, direct: true};
    return {url: 'https://www.youtube.com/results?search_query=' + encodeURIComponent(f.q || (f.a.n + ' vs ' + f.b.n + ' RIZIN')), direct: false};
  }
  // 動画ボタン: 動画があればサムネイル(タップでその場再生)＋「YouTubeで開く」(別タブ)。なければ検索リンク
  function videoHtml(f) {
    var v = videoLink(f);
    if (!v.direct) return '<a class="vid" href="' + v.url + '" target="_blank" rel="noopener noreferrer">🔍 検索</a>';
    return '<a class="vid thumb" href="' + v.url + '" target="_blank" rel="noopener noreferrer" title="YouTubeで見る（別タブ）"><img loading="lazy" alt="" src="https://i.ytimg.com/vi/' + f.v.id + '/mqdefault.jpg"><b>▶</b></a>';
  }
  // 大会名から団体を判定（絞り込み用）
  function org(t) {
    t = t || '';
    if (/^(超)?RIZIN|^THE MATCH/i.test(t)) return 'RIZIN';
    if (/^RISE|^RISE /i.test(t)) return 'RISE';
    if (/^K-?1|^Krush|^KRUSH/i.test(t)) return 'K-1';
    if (/^DEEP/i.test(t)) return 'DEEP';
    if (/^UFC/i.test(t)) return 'UFC';
    if (/^Bellator|^BELLATOR/.test(t)) return 'Bellator';
    if (/^ROAD ?FC/i.test(t)) return 'ROAD FC';
    if (/^パンクラス|^PANCRASE|^Pancrase/i.test(t)) return 'パンクラス';
    if (/^修斗|^SHOOTO|^プロフェッショナル修斗/i.test(t)) return '修斗';
    if (/^ONE|^ONE /i.test(t)) return 'ONE';
    if (/^GLORY/i.test(t)) return 'GLORY';
    if (/^THE OUTSIDER/i.test(t)) return 'THE OUTSIDER';
    if (/^FIGHT CLUB/i.test(t)) return 'FIGHT CLUB';
    if (/^ボクシング|^BOXING/i.test(t)) return 'ボクシング';
    return 'その他';
  }
  function jpDate(d) { var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(d || ''); return m ? m[1] + '年' + (+m[2]) + '月' + (+m[3]) + '日' : (d || ''); }
  function resultText(f) {
    var m = f.m || '';
    if (f.rd && !/^\s*(\d+分)?\d+R/.test(m)) return f.rd + 'R' + (f.tm ? ' ' + f.tm : '') + ' ' + m;
    return m;
  }
  function mmaScope(x) { return x.f.mma !== false && (!x.f.rk || x.f.rk === 'mma'); }     // MMAの試合だけを数える範囲
  function tally(rows, scope) {   // 試合の記録から、勝ち方・負け方(KO/一本/判定/その他)を数える。表の絞り込みと同じ数え方
    var w = {KO: 0, 一本: 0, 判定: 0, その他: 0}, l = {KO: 0, 一本: 0, 判定: 0, その他: 0};
    rows.forEach(function (x) { if (scope && !scope(x)) return; var k = mclass(x.f.m || ''); if (!k) return; if (w[k] == null) k = 'その他'; if (x.me.r === 'W') w[k]++; else if (x.me.r === 'L') l[k]++; });
    return {win: w, loss: l};
  }
  function mclass(m) {
    if (/判定|ドロー|引き分け/.test(m)) return /ドロー|引き分け/.test(m) ? null : '判定';
    if (/ノーコンテスト|無効/.test(m)) return null;
    if (/KO/.test(m)) return 'KO';
    if (/絞|固め|アーム|ロック|チョーク|一本|サブミッション|ギブアップ|ホールド|ツイスター|ストレート・?フット|ネックシザース/.test(m)) return '一本';
    return 'その他';
  }
  function recStr(o) { return o.W + '勝' + o.L + '敗' + (o.D ? o.D + '分' : '') + (o.N ? o.N + 'NC' : ''); }
  return {mclass: mclass, mmaScope: mmaScope, tally: tally, videoHtml: videoHtml, org: org, jpDate: jpDate, resultText: resultText, load: load, esc: esc, flag: flag, videoLink: videoLink, recStr: recStr};
})();
// 動画をその場で再生（埋め込みが禁止されている動画は「YouTubeで開く」から見られる）
(function () {
  var css = document.createElement('style');
  css.textContent = '#rzp{position:fixed;inset:0;z-index:99;background:rgba(0,0,0,.85);display:none;align-items:center;justify-content:center;padding:12px}#rzp.on{display:flex}#rzp .bx{width:100%;max-width:900px}#rzp .v{position:relative;padding-top:56.25%;background:#000;border-radius:10px;overflow:hidden}#rzp iframe{position:absolute;inset:0;width:100%;height:100%;border:0}#rzp .bt{display:flex;justify-content:space-between;align-items:center;margin-top:10px;gap:8px}#rzp button,#rzp a{background:#16233d;color:#e6ebf5;border:1px solid #2a3a5c;border-radius:9px;padding:10px 14px;font:700 14px inherit;text-decoration:none}';
  document.head.appendChild(css);
  var m = document.createElement('div'); m.id = 'rzp';
  m.innerHTML = '<div class="bx"><div class="v"></div><div class="bt"><button id="rzo" type="button">↗ YouTubeで開く（別タブ）</button><button id="rzc">✕ とじる</button></div></div>';
  document.body.appendChild(m);
  function close() { m.classList.remove('on'); m.querySelector('.v').innerHTML = ''; }
  m.addEventListener('click', function (e) { if (e.target === m || e.target.id === 'rzc') close(); });
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a.vid.direct'); if (!a) return;
    var id = (a.href.match(/[?&]v=([\w-]{11})/) || [])[1]; if (!id) return;
    e.preventDefault();
    m.querySelector('.v').innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + id + '?autoplay=1&playsinline=1&rel=0" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen title="試合動画"></iframe>';
    document.getElementById('rzo').onclick = function () { window.open(a.href, '_blank', 'noopener'); }; m.classList.add('on');
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
})();
