/* ============================================================
   carino-theme.js — the theme switch: Gold & Black (default),
   Colourful and, where a site offers it, Pink Moe. Pairs with
   carino-theme.css.

     <script src="carino-theme.js" data-mark="marks/branding.svg"
             data-mark-color="marks/branding-color.svg"
             data-mark-moe="marks/branding-moe.svg" defer></script>

   The no-flash snippet in <head> has already set <html data-carino-theme>
   before first paint; this file owns the switch that changes it. The
   switch is the site's own mark, a real <button> inserted just left of
   the navbar's "Carino" (#carinoNav .cn-brand .brand-name), without
   editing carino-navbar.js.

   Two themes or three: data-mark-moe is the opt-in, and it has no
   default path. Without it the switch is what it always was, a
   role="switch" between Gold & Black and Colourful, and "moe" is not a
   theme here: a stored "moe" paints Gold & Black and stays stored for
   the sites that offer it. With it the button steps gold > color > moe
   > gold; three states are not a switch, so it carries no role or
   aria-checked, its name says the current theme and the next one, and a
   live region says the new theme after each click. If the moe mark
   fails to load, the switch goes back to two themes.

   Persistence (identical to software.carino.systems):
     ?theme=gold|color|moe (also colour) > carino-theme cookie >
     localStorage > gold. The cookie is Path=/, a year, SameSite=Lax,
     Secure on https, and Domain=.carino.systems only on that domain, so
     a choice made on one subdomain carries to the others. ?theme= is
     for that visit only; a click drops it from the URL. Another tab's
     choice arrives through the storage event. Every switch fires
     carino:themechange {theme}.
   ============================================================ */
(function () {
  'use strict';

  var KEY = 'carino-theme';
  var SCRIPT = document.currentScript;
  var MARK = (SCRIPT && SCRIPT.getAttribute('data-mark')) || 'logo.svg';
  var MARK_COLOR = (SCRIPT && SCRIPT.getAttribute('data-mark-color')) || MARK.replace(/\.svg$/, '-color.svg');
  var MARK_MOE = (SCRIPT && SCRIPT.getAttribute('data-mark-moe')) || '';
  var META_ID = 'carinoThemeColor';
  var root = document.documentElement;

  // The themes this site offers, in the order a click steps through them.
  var THEMES = ['gold', 'color'];
  if (MARK_MOE) THEMES.push('moe');
  var NAMES = { gold: 'Gold & Black', color: 'Colourful', moe: 'Pink Moe' };
  // theme-color per theme: [light, dark]; the same values as the head snippet
  var META = { gold: ['#050505', '#050505'], color: ['#eef3fc', '#0e1420'], moe: ['#fdf6f8', '#1a1217'] };

  // A site's window.t wins; this covers sites with no dictionary of their own.
  var OWN = {
    es: {
      'Toggle theme': 'Cambiar tema',
      'Theme: {current}. Switch to {next}': 'Tema: {current}. Cambiar a {next}', 'Theme: {current}': 'Tema: {current}',
      'Gold & Black': 'Oro y negro', 'Colourful': 'Colorido', 'Pink Moe': 'Rosa moe'
    },
    'pt-BR': {
      'Toggle theme': 'Alternar tema',
      'Theme: {current}. Switch to {next}': 'Tema: {current}. Mudar para {next}', 'Theme: {current}': 'Tema: {current}',
      'Gold & Black': 'Dourado e preto', 'Colourful': 'Colorido', 'Pink Moe': 'Rosa moe'
    },
    ja: {
      'Toggle theme': 'テーマを切り替え',
      'Theme: {current}. Switch to {next}': 'テーマ: {current}。{next}に切り替え', 'Theme: {current}': 'テーマ: {current}',
      'Gold & Black': 'ゴールド&ブラック', 'Colourful': 'カラフル', 'Pink Moe': 'ピンク萌え'
    },
    ru: {
      'Toggle theme': 'Сменить тему',
      'Theme: {current}. Switch to {next}': 'Тема: {current}. Переключить на {next}', 'Theme: {current}': 'Тема: {current}',
      'Gold & Black': 'Золото и чёрный', 'Colourful': 'Цветная', 'Pink Moe': 'Розовая моэ'
    }
  };
  function tr(key) {
    if (typeof window.t === 'function') { var s = window.t(key); if (s && s !== key) return s; }
    var lang = (window.CarinoLang && window.CarinoLang.current) || root.lang || 'en';
    return (OWN[lang] && OWN[lang][key]) || key;
  }
  // placeholders are filled after the lookup, so one entry serves every theme
  function phrase(key, cur, next) {
    return tr(key).replace('{current}', tr(NAMES[cur])).replace('{next}', next ? tr(NAMES[next]) : '');
  }

  function current() {
    var t = root.getAttribute('data-carino-theme');
    return THEMES.indexOf(t) >= 0 ? t : 'gold';
  }
  function after(t) { return THEMES[(THEMES.indexOf(t) + 1) % THEMES.length]; }
  // The theme a click asked for while its View Transition has not painted it
  // yet, so a quick second click steps on from there instead of being lost.
  var pending = null;

  function remember(t) {
    try { localStorage.setItem(KEY, t); } catch (e) {}
    var domain = /(^|\.)carino\.systems$/.test(location.hostname) ? '; Domain=.carino.systems' : '';
    try {
      document.cookie = KEY + '=' + t + '; Path=/; Max-Age=31536000; SameSite=Lax' + domain +
        (location.protocol === 'https:' ? '; Secure' : '');
    } catch (e) {}
  }

  function isDark() {
    return root.getAttribute('data-theme') !== 'light' && !!window.matchMedia &&
      matchMedia('(prefers-color-scheme: dark)').matches;
  }
  function paintMeta(t) {
    var meta = document.getElementById(META_ID);
    if (meta && META[t]) meta.content = META[t][isDark() ? 1 : 0];
  }

  function labelSwitch(btn) {
    if (!btn) return;
    var name;
    if (THEMES.length > 2) {
      // Three themes: a plain button whose name says where it is and where
      // a click goes.
      btn.removeAttribute('role');
      btn.removeAttribute('aria-checked');
      name = phrase('Theme: {current}. Switch to {next}', current(), after(current()));
    } else {
      // A switch: on means Colourful. Hovering shows the other theme's mark,
      // so the name only has to say what it does.
      btn.setAttribute('role', 'switch');
      btn.setAttribute('aria-checked', current() === 'color' ? 'true' : 'false');
      name = tr('Toggle theme');
    }
    btn.setAttribute('aria-label', name);
    btn.title = name;
  }

  function apply(t) {
    if (THEMES.indexOf(t) < 0) return;   // a theme this site does not offer
    root.setAttribute('data-carino-theme', t);
    paintMeta(t);
    labelSwitch(document.getElementById('ctSwitch'));
    try { window.dispatchEvent(new CustomEvent('carino:themechange', { detail: { theme: t } })); } catch (e) {}
  }
  // after a click only: not on load, not for another tab's choice
  function announce(t) {
    var live = document.getElementById('ctSwitchLive');
    if (live) live.textContent = phrase('Theme: {current}', t);
  }

  function toggle(btn) {
    var next = after(pending || current());
    pending = null;
    remember(next);
    // A ?theme= review link has done its job; drop it so a reload keeps the
    // choice the visitor just made.
    try {
      var url = new URL(location.href);
      if (url.searchParams.has('theme')) {
        url.searchParams.delete('theme');
        history.replaceState(history.state, '', url.pathname + url.search + url.hash);
      }
    } catch (e) {}
    var still = !!window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!document.startViewTransition || still || document.visibilityState !== 'visible') { apply(next); announce(next); return; }
    // The new theme grows out of the switch as a circle.
    var r = btn.getBoundingClientRect();
    var x = r.left + r.width / 2, y = r.top + r.height / 2;
    root.style.setProperty('--vt-x', x + 'px');
    root.style.setProperty('--vt-y', y + 'px');
    root.style.setProperty('--vt-r', Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y)) + 'px');
    pending = next;
    var vt;
    try { vt = document.startViewTransition(function () { apply(next); }); }
    catch (e) { pending = null; apply(next); announce(next); return; }
    announce(next);
    // A newer click skips this transition; its promises then reject.
    var settle = function () { if (pending === next) pending = null; };
    vt.updateCallbackDone.then(settle, settle);
    vt.ready.catch(function () {});
    vt.finished.catch(function () {});
  }

  // The moe mark did not load: be the two-theme switch, so nobody is left
  // on a theme whose mark is a broken image.
  function dropMoe(btn, img) {
    var at = THEMES.indexOf('moe');
    if (at < 0) return;
    var was = current();
    THEMES.splice(at, 1);
    if (pending === 'moe') pending = null;
    if (img.parentNode) img.parentNode.removeChild(img);
    btn.classList.remove('ct-switch-3');
    var live = document.getElementById('ctSwitchLive');
    if (live && live.parentNode) live.parentNode.removeChild(live);
    // not remembered: the stored choice stays for sites that have the mark
    if (was === 'moe') apply('gold'); else labelSwitch(btn);
  }

  // carino-navbar.js builds #carinoNav at DOMContentLoaded; put the switch
  // just left of its "Carino" once it exists. The hub draws its own header
  // inline (.top-header), with the same .brand-name.
  function mount() {
    if (document.getElementById('ctSwitch')) return true;
    var name = document.querySelector('#carinoNav .cn-brand .brand-name') ||
      document.querySelector('.top-header .brand-name');
    if (!name) return false;
    var three = THEMES.length > 2;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.id = 'ctSwitch';
    btn.className = three ? 'ct-switch ct-switch-3' : 'ct-switch';
    if (!three) btn.setAttribute('role', 'switch');
    // the site's mark in each colouring; CSS shows the current theme's,
    // and under a pointer the one a click leads to
    btn.innerHTML = '<img class="ct-switch-gold" src="' + MARK + '" alt="" width="28" height="28">' +
      '<img class="ct-switch-color" src="' + MARK_COLOR + '" alt="" width="28" height="28">';
    if (three) {
      var moe = document.createElement('img');
      moe.className = 'ct-switch-moe';
      moe.alt = '';
      moe.width = 28;
      moe.height = 28;
      moe.addEventListener('error', function () { dropMoe(btn, moe); });
      moe.src = MARK_MOE;
      btn.appendChild(moe);
    }
    btn.addEventListener('click', function () { toggle(btn); });
    name.parentNode.insertBefore(btn, name);
    if (three) {
      var live = document.createElement('span');
      live.id = 'ctSwitchLive';
      live.className = 'ct-sr';
      live.setAttribute('role', 'status');
      live.setAttribute('aria-live', 'polite');
      name.parentNode.insertBefore(live, name);
    }
    labelSwitch(btn);
    // the navbar refits on resize; nudge it now that the brand is wider
    window.dispatchEvent(new Event('resize'));
    return true;
  }
  function whenNavbar() {
    if (mount()) return;
    var mo = new MutationObserver(function () { if (mount()) mo.disconnect(); });
    mo.observe(document.body, { childList: true, subtree: true });
    setTimeout(function () { mo.disconnect(); }, 10000);
  }

  // The head snippet and this file disagree (a stored "moe" on a site that
  // does not offer it): paint Gold & Black, and leave the stored choice alone.
  var had = root.getAttribute('data-carino-theme');
  if (had !== null && THEMES.indexOf(had) < 0) root.setAttribute('data-carino-theme', 'gold');

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', whenNavbar);
  else whenNavbar();

  // after the site's i18n has adopted the new language (its listener runs later)
  window.addEventListener('carino:langchange', function () {
    setTimeout(function () { labelSwitch(document.getElementById('ctSwitch')); }, 0);
  });
  // the label needs the site's dictionary, which may load after this file
  document.addEventListener('DOMContentLoaded', function () {
    setTimeout(function () { labelSwitch(document.getElementById('ctSwitch')); }, 0);
  });
  // another open tab switched: follow it (no transition, it is not looking)
  window.addEventListener('storage', function (e) {
    if (e.key !== KEY) return;
    var t = THEMES.indexOf(e.newValue) >= 0 ? e.newValue : null;
    if (t && t !== current()) apply(t);
  });
  if (window.matchMedia) {
    var mq = matchMedia('(prefers-color-scheme: dark)');
    if (mq.addEventListener) mq.addEventListener('change', function () { paintMeta(current()); });
  }
  paintMeta(current());

  window.CarinoTheme = { current: current, apply: apply };
})();
