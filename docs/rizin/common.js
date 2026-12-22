// RIZIN共通: データ読み込み・選手ごとの集計
var RZ = (function () {
  var VER = '20261222a';
  function flagEmoji(c) {
    if (!c || !/^[A-Za-z]{2}$/.test(c)) return '';
    var map = {JPN: '🇯🇵'}; return map[c] || '';
  }
  var F3 = {JPN:'🇯🇵',USA:'🇺🇸',BRA:'🇧🇷',KOR:'🇰🇷',RUS:'🇷🇺',CHN:'🇨🇳',AUS:'🇦🇺',CAN:'🇨🇦',FRA:'🇫🇷',GBR:'🇬🇧',ENG:'🇬🇧',GEO:'🇬🇪',KAZ:'🇰🇿',UZB:'🇺🇿',MEX:'🇲🇽',NED:'🇳🇱',THA:'🇹🇭',PHI:'🇵🇭',IRI:'🇮🇷',ARM:'🇦🇲',AZE:'🇦🇿',BLR:'🇧🇾',UKR:'🇺🇦',AGO:'🇦🇴',SAM:'🇼🇸',NZL:'🇳🇿',ESP:'🇪🇸',GER:'🇩🇪',ITA:'🇮🇹',TUR:'🇹🇷',MGL:'🇲🇳',MYA:'🇲🇲',IND:'🇮🇳',TPE:'🇹🇼',POL:'🇵🇱',SWE:'🇸🇪',IRL:'🇮🇪',ARG:'🇦🇷',CUB:'🇨🇺',JAM:'🇯🇲',RSA:'🇿🇦',NGR:'🇳🇬',CMR:'🇨🇲',TJK:'🇹🇯',KGZ:'🇰🇬',HUN:'🇭🇺',CZE:'🇨🇿',BUL:'🇧🇬',SRB:'🇷🇸',CRO:'🇭🇷',LTU:'🇱🇹'};
  function flag(c) { return F3[c] || (c ? '' : ''); }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
  function key(e, f) { return e.date + '|' + f.a.n + '|' + f.b.n; }
  function load() {
    var t = '?v=' + VER + '&_=' + Math.floor(Date.now() / 3600000);
    return Promise.all([fetch('data/events.json' + t).then(function (r) { return r.json(); }),
      fetch('data/videos.json' + t).then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })]).then(function (a) {
      var evs = a[0].events, vids = a[1] || {}, fm = {};
      evs.forEach(function (e) {
        e.fights.forEach(function (f, idx) {
          f.e = e; f.k = key(e, f); f.v = vids[f.k] || null;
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
      var list = Object.keys(fm).map(function (k) { var o = fm[k]; o.n = o.W + o.L + o.D + o.N; o.fights.sort(function (x, y) { return x.f.e.date < y.f.e.date ? 1 : -1; }); return o; });
      return {events: evs, fighters: list, byName: fm, vids: vids};
    });
  }
  function videoLink(f) {
    if (f.v) return {url: 'https://www.youtube.com/watch?v=' + f.v.id, direct: true};
    return {url: 'https://www.youtube.com/results?search_query=' + encodeURIComponent(f.a.n + ' vs ' + f.b.n + ' RIZIN'), direct: false};
  }
  function recStr(o) { return o.W + '勝' + o.L + '敗' + (o.D ? o.D + '分' : '') + (o.N ? o.N + 'NC' : ''); }
  return {load: load, esc: esc, flag: flag, videoLink: videoLink, recStr: recStr};
})();
window.addEventListener('message', function () {});
