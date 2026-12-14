/* carino-brochure.js — window.CarinoBrochure — Carino's one-page Letter brochures, in the browser or Node.
 *
 * Canonical copy: Branding/carino-brochure.js (Carino-Systems/propagate.sh copies it to every site that
 * carries it). Never hand-edit a site's copy.
 *
 * It writes the same HTML as the Python builders in the Brochures repo (build.py for a product brochure,
 * offers/build.py for a service offer with its map and price pages), byte for byte, and checks content
 * with the same limits (check()), so a page made in quote.carino.systems/brochure.html and one made by
 * Brochures cannot drift. Quote's tests/brochure.test.js holds it to fixtures the Python builders wrote.
 *
 * The page's look is not in here: the styles, the three themes (data-theme="white" | "black" | "blue" on
 * <html>) and the Carino mark come from Branding's document template, read by the caller:
 *
 *   var t = CarinoBrochure.templateParts(templateHtml)   Branding/documents/plantilla-documento-blanco.html
 *       -> { style, mark }
 *   CarinoBrochure.render(content, { lang, kind, style, mark, productMark, files })
 *       -> the page's HTML. kind: 'product' | 'offer' (default: 'offer' when the content has a map or
 *       prices). productMark: the project's own SVG (default: the Carino mark). files: { name: text } for
 *       the files the content names, such as map.topo (Topo's own SVG export of the offer's map).
 *       The HTML links fonts/fonts.css (Branding/documents/fonts), relative to where it is opened.
 *   CarinoBrochure.check(content, lang)     -> ['kicker is 41 > 40', …]   the problems build.py prints
 *   CarinoBrochure.width(text, lang)        how long text is against a limit (Japanese: by width)
 *   CarinoBrochure.limits(lang)             -> { limits, sub, counts }
 *   CarinoBrochure.cleanMark(svg)           a mark file as the page embeds it (no XML header, no fixed size)
 *   CarinoBrochure.fit(document)            browser only: measures a rendered brochure the way Brochures'
 *       render.mjs does (content ends above the bottom band, nothing wider than the page) and names the
 *       fields to shorten -> { ok, problems: [{ page, what, px, fields: [{ path, chars }] }] }
 *   CarinoBrochure.fieldOf(element)         browser only: the content field an element of the page shows,
 *       as a path ('features.2.d', 'prices.groups.0.rows.1.0') or null
 *
 * Nothing here makes a request, and it never shrinks type to make text fit: text that does not fit is
 * reported, and the writer shortens it.
 */
(function (root) {
    'use strict';

    var LABELS = {
        en: { doc: 'Product brochure', title: 'Brochure', does: 'What it does', works: 'How it works', who: 'Who it is for', open: 'Open it now' },
        es: { doc: 'Folleto de producto', title: 'Folleto', does: 'Qué hace', works: 'Cómo funciona', who: 'Para quién es', open: 'Ábrelo ahora' },
        'pt-BR': { doc: 'Folheto de produto', title: 'Folheto', does: 'O que faz', works: 'Como funciona', who: 'Para quem é', open: 'Abra agora' },
        ja: { doc: '製品パンフレット', title: 'パンフレット', does: 'できること', works: '使い方', who: 'こんな方に', open: '今すぐ開く' },
        ru: { doc: 'Брошюра о продукте', title: 'Брошюра', does: 'Что умеет', works: 'Как это работает', who: 'Для кого', open: 'Откройте сейчас' },
        fr: { doc: 'Brochure produit', title: 'Brochure', does: 'Fonctionnalités', works: 'Comment ça marche', who: 'Pour qui', open: 'Ouvrir maintenant' },
        de: { doc: 'Produktbroschüre', title: 'Broschüre', does: 'Was es kann', works: 'So funktioniert es', who: 'Für wen', open: 'Jetzt öffnen' },
        it: { doc: 'Brochure di prodotto', title: 'Brochure', does: 'Cosa fa', works: 'Come funziona', who: 'A chi serve', open: 'Aprilo ora' }
    };
    var OFFER_LABELS = {
        es: { doc: 'Propuesta de servicio', title: 'Servicio', does: 'Qué incluye', works: 'Cómo trabajamos', who: 'Para quién es', open: 'Solicite una cotización' },
        en: { doc: 'Service offer', title: 'Service', does: 'What is included', works: 'How we work', who: 'Who it is for', open: 'Ask for a quote' }
    };

    var LIMITS = { kicker: 40, headline: 56, lede: 240, note: 230 };
    var SUB_LIMITS = { facts: { l: 14, v: 14, s: 30 }, features: { t: 26, d: 115 }, steps: { t: 24, d: 100 }, audience: 90 };
    // Japanese is measured by width, not by count: a full-width character is 1 and anything else
    // (Latin letters, digits, spaces) is 0.55.
    var LIMITS_JA = { kicker: 22, headline: 30, lede: 125, note: 112 };
    var SUB_LIMITS_JA = { facts: { l: 8, v: 7, s: 14 }, features: { t: 13, d: 58 }, steps: { t: 12, d: 50 }, audience: 46 };
    var COUNTS = [['facts', 4], ['features', 6], ['audience', 3], ['steps', 3]];

    // Russian: the document fonts are Latin only, so the Cyrillic subsets the sites use are added.
    // Red Hat Display has no Cyrillic; headings fall through to IBM Plex Sans, as they do on the sites.
    var CYR = 'unicode-range: U+0301, U+0400-045F, U+0490-0491, U+04B0-04B1, U+2116;';
    var RU_CSS = "\n  @font-face { font-family: 'IBM Plex Sans'; font-style: normal; font-weight: 300 700; " +
        'src: url(fonts/IBMPlexSans-cyrillic.woff2) format(\'woff2\'); ' + CYR + ' }' +
        [400, 500, 600].map(function (w) {
            return "\n  @font-face { font-family: 'IBM Plex Mono'; font-style: normal; font-weight: " + w + '; ' +
                'src: url(fonts/IBMPlexMono-' + w + '-cyrillic.woff2) format(\'woff2\'); ' + CYR + ' }';
        }).join('') +
        // Cyrillic sets wider than Latin, so the small text is a step smaller in Russian only.
        '\n  .lede { font-size: 10.2pt; }' +
        '\n  .feat .card span, .steps span { font-size: 8.5pt; }' +
        '\n  .feat .card b, .steps b { font-size: 10pt; }' +
        '\n';

    var EXTRA_CSS = `
  /* ---------- brochure additions (template tokens only) ---------- */
  .hero { display: flex; align-items: center; gap: 20px; margin: 15px 0 0; }
  .pmark { flex: none; width: 88px; height: 88px; border-radius: 19px; background: var(--card); border: 1px solid var(--border); display: grid; place-items: center; }
  .pmark svg { width: 64px; height: 64px; }
  [data-theme="blue"] .pmark [stroke="#eab308"] { stroke: var(--accent); }
  [data-theme="blue"] .pmark [fill="#eab308"] { fill: var(--accent); }
  .hero .kicker { margin: 0 0 5px; }
  .hero h1 { font-size: 28pt; margin: 0 0 3px; }
  .tag { font-family: var(--display); font-weight: 700; font-size: 13.5pt; line-height: 1.2; color: var(--accent); margin: 0; }
  .lede { margin-top: 10px; max-width: none; font-size: 10.6pt; line-height: 1.45; color: var(--body); }
  .cards { grid-template-columns: repeat(4, 1fr); margin: 12px 0 0; }
  .card .v { font-size: 13pt; }
  h2 { margin: 12px 0 7px; }
  .feat .card { padding: 9px 12px; }
  .who li { padding: 2px 0 2px 16px; }
  .who li::before { top: 9px; }
  .feat { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .feat .card b { display: block; font-family: var(--display); font-weight: 800; font-size: 10.4pt; color: var(--text); margin-bottom: 2px; }
  .feat .card span { display: block; font-size: 8.9pt; line-height: 1.4; color: var(--sec); }
  .steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .steps > div { border-top: 1px solid var(--accent-line); padding: 8px 4px 0 2px; }
  .steps i { font-family: var(--mono); font-style: normal; font-weight: 500; font-size: 8pt; color: var(--accent); letter-spacing: 0.08em; margin-right: 7px; }
  .steps b { font-family: var(--display); font-weight: 800; font-size: 10.4pt; color: var(--text); }
  .steps span { display: block; font-size: 8.9pt; line-height: 1.4; color: var(--body); margin-top: 2px; }
  .who li { font-size: 9.4pt; }
  .cta { position: absolute; left: 0.7in; right: 0.7in; bottom: 0.78in; display: flex; align-items: center; justify-content: space-between; gap: 22px; padding: 10px 16px; background: var(--card-hi), var(--paper); }
  .cta .l { margin-bottom: 2px; }
  .cta .url { font-family: var(--mono); font-weight: 600; font-size: 13pt; color: var(--accent); white-space: nowrap; }
  .cta .note { margin: 0; max-width: 3.9in; text-align: right; font-size: 7.6pt; line-height: 1.4; }
  /* Japanese: the template fonts have no kana or kanji, so the system Noto Sans CJK JP follows them. */
  html[lang="ja"] { --sans: 'IBM Plex Sans', 'Noto Sans CJK JP', sans-serif; --mono: 'IBM Plex Mono', 'Noto Sans CJK JP', monospace; --display: 'Red Hat Display', 'Noto Sans CJK JP', sans-serif; line-break: strict; }
  html[lang="ja"] .tag { font-size: 13pt; }
`;

    var MAP_CSS = `
  .mapp .intro { margin: 0; font-size: 9.6pt; line-height: 1.45; color: var(--body); }
  .mapp .topo { margin: 16px 0 0; border: 1px solid var(--border); border-radius: 12px; overflow: hidden; background: #f8fafc; }
  .mapp .topo svg { display: block; width: 100%; height: auto; }
  .mapp .legend { display: flex; flex-wrap: wrap; gap: 18px; margin: 10px 0 0; font-family: var(--mono); font-size: 7pt; color: var(--muted); letter-spacing: 0.06em; }
  .mapp .legend svg { width: 26px; height: 8px; vertical-align: middle; margin-right: 6px; }
  .mapp .legend .src { margin-left: auto; }
  .mapp .feat { grid-template-columns: repeat(2, 1fr); gap: 12px; }
  .mapp .feat .card { padding: 11px 14px; }
  .mapp .feat .card span { font-size: 9.2pt; }
`;

    var PRICE_CSS = `
  .prices h2 { margin: 13px 0 3px; }
  .prices .intro { margin: 12px 0 0; font-size: 9.6pt; line-height: 1.45; color: var(--body); }
  .prices table { font-size: 8.8pt; table-layout: fixed; }
  .prices th { padding: 4px 10px; }
  .prices td { padding: 3.6px 10px; vertical-align: top; }
  .prices td b { display: block; font-family: var(--display); font-weight: 800; font-size: 9.6pt; color: var(--text); }
  .prices td span { display: block; font-size: 8.2pt; line-height: 1.35; color: var(--sec); margin-top: 1px; }
  .prices td.n { width: 82px; font-weight: 600; font-size: 10pt; color: var(--text); white-space: nowrap; }
  .prices td.u { width: 86px; font-family: var(--mono); font-size: 7.6pt; color: var(--muted); white-space: nowrap; }
  .prices th.n { width: 82px; } .prices th.u { width: 86px; }
  .prices .notes { margin: 10px 0 0; padding: 0; list-style: none; }
  .prices .notes li { font-size: 8.2pt; line-height: 1.45; color: var(--sec); padding: 1px 0 1px 14px; position: relative; }
  .prices .notes li::before { content: ""; position: absolute; left: 2px; top: 7px; width: 5px; height: 5px; border-radius: 50%; background: var(--accent); }
`;
    // The legend's line styles (offers/build.py DASH).
    var DASH = { solid: '', dotted: ' stroke-dasharray="1.5 4.5" stroke-linecap="round"', dashed: ' stroke-dasharray="10 6"' };

    /* ---- text ----------------------------------------------------------- */

    // html.escape(s, quote=False)
    function esc(s) {
        return String(s == null ? 'None' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
    function pad2(n) { return (n < 10 ? '0' : '') + n; }
    function str(v) { return v == null ? '' : String(v); }

    // Python's sum() of ints and floats (3.12+): floats are added with Neumaier's compensation.
    function pySum(values) {
        var i = 0, isum = 0, n = values.length;
        while (i < n && Number.isInteger(values[i]) && !values[i].isFloat) { isum += values[i]; i++; }
        if (i === n) return { v: isum, float: false };
        var hi = isum + values[i].valueOf(), lo = 0;
        for (i = i + 1; i < n; i++) {
            var x = values[i].valueOf();
            var t = hi + x;
            if (Math.abs(hi) >= Math.abs(x)) lo += (hi - t) + x; else lo += (x - t) + hi;
            hi = t;
        }
        return { v: lo && isFinite(lo) ? hi + lo : hi, float: true };
    }
    // Python's round(x, 1): the nearest tenth of the exact value, halves to even.
    function round1(x) {
        if (Number.isInteger(x * 4) && !Number.isInteger(x * 2)) {
            var lo = Math.floor(x * 10);
            return (lo % 2 === 0 ? lo : lo + 1) / 10;
        }
        return Number(x.toFixed(1));
    }
    function FloatBox(v) { this.v = v; this.isFloat = true; }
    FloatBox.prototype.valueOf = function () { return this.v; };

    // How long text is against a limit: code points, or for Japanese the width (1 for a full-width
    // character, 0.55 for anything else), rounded to a tenth.
    function width(s, lang) {
        s = str(s);
        if (lang !== 'ja') return Array.from(s).length;
        var parts = [];
        for (var ch of s) parts.push(ch.codePointAt(0) > 0x2E7F ? 1 : new FloatBox(0.55));
        var r = pySum(parts);
        return r.float ? new PyFloat(round1(r.v)) : r.v;   // round() of an int stays an int
    }
    // round() of a float is a float in Python, printed with its ".0".
    function PyFloat(v) { this.v = v; }
    PyFloat.prototype.valueOf = function () { return this.v; };
    PyFloat.prototype.toString = function () { return Number.isInteger(this.v) ? this.v.toFixed(1) : String(this.v); };
    PyFloat.prototype.toJSON = function () { return this.v; };

    function limits(lang) {
        return lang === 'ja' ? { limits: LIMITS_JA, sub: SUB_LIMITS_JA, counts: COUNTS } : { limits: LIMITS, sub: SUB_LIMITS, counts: COUNTS };
    }

    // build.check(): the same problems, in the same words and order.
    function check(c, lang) {
        lang = lang || 'en';
        var problems = [], L = limits(lang);
        Object.keys(L.limits).forEach(function (k) {
            var n = L.limits[k], w = width(k in c ? c[k] : '', lang);
            if (+w > n) problems.push(k + ' is ' + String(w) + ' > ' + n);
        });
        COUNTS.forEach(function (kn) {
            var len = (c[kn[0]] || []).length;
            if (len !== kn[1]) problems.push(kn[0] + ' has ' + len + ', wants ' + kn[1]);
        });
        Object.keys(L.sub).forEach(function (k) {
            var lim = L.sub[k];
            (c[k] || []).forEach(function (item, i) {
                var fields = typeof lim === 'object' ? Object.keys(lim).map(function (f) { return [f, lim[f]]; }) : [[null, lim]];
                fields.forEach(function (fn) {
                    var text = fn[0] ? item[fn[0]] : item, w = width(text, lang);
                    if (+w > fn[1]) problems.push(k + ' ' + (i + 1) + (fn[0] ? ' ' + fn[0] : '') + ' is ' + String(w) + ' > ' + fn[1]);
                });
            });
        });
        var blob = JSON.stringify(c);
        if (blob.indexOf('→') >= 0) problems.push('contains the arrow character');
        if (blob.indexOf(' ') >= 0) problems.push('contains a narrow no-break space (use U+00A0; the PDF fonts lack U+202F)');
        return problems;
    }

    /* ---- the template and the marks ----------------------------------- */

    function templateParts(src) {
        var style = /<style>([\s\S]*?)<\/style>/.exec(src);
        var mark = /<template id="mark">\s*([\s\S]*?)\s*<\/template>/.exec(src);
        if (!style || !mark) throw new Error('not a Carino document template');
        return { style: style[1], mark: mark[1] };
    }
    // A project's mark as build.product_mark() embeds it: no XML header, and no fixed size on the <svg> tag.
    function cleanMark(svg) {
        svg = str(svg).trim().replace(/<\?xml.*?\?>/g, '');
        return svg.replace(/<svg\b[^>]*>/, function (tag) { return tag.replace(/\s(width|height)="\d+"/g, ''); });
    }
    // Topo's SVG export as offers/build.py topo_svg() embeds it: scaled to the page, in the brochure's face.
    function topoSvg(svg) {
        var left = 2;
        svg = str(svg).replace(/\s(width|height)="\d+"/g, function (m) { return left-- > 0 ? '' : m; });
        return svg.split('font-family="sans-serif"').join("font-family=\"'IBM Plex Sans', sans-serif\"");
    }

    /* ---- pages ---------------------------------------------------------- */

    function isOffer(c) { return !!(c && (c.map || c.prices)); }

    // build.page()
    function productPage(c, style, carinoMark, productMark, lang, L) {
        var facts = c.facts.map(function (f, i) {
            return '<div class="card' + (i === 0 ? ' hi' : '') + '"><div class="l">' + esc(f.l) + '</div>' +
                '<div class="v">' + esc(f.v) + '</div><div class="s">' + esc(f.s) + '</div></div>';
        }).join('');
        var feats = c.features.map(function (f) {
            return '<div class="card"><b>' + esc(f.t) + '</b><span>' + esc(f.d) + '</span></div>';
        }).join('');
        var steps = c.steps.map(function (s, i) {
            return '<div><i>' + pad2(i + 1) + '</i><b>' + esc(s.t) + '</b><span>' + esc(s.d) + '</span></div>';
        }).join('');
        var who = c.audience.map(function (a) { return '<li>' + esc(a) + '</li>'; }).join('');
        var name = esc(c.name), domain = esc(c.domain);
        return '<!doctype html>\n' +
            '<html lang="' + lang + '" data-theme="white">\n' +
            '<!-- Generated by build.py from the content file of ' + c.slug + ' (' + lang + '). Do not edit by hand.\n' +
            '     Styles and themes come from Branding/documents/plantilla-documento-*.html. -->\n' +
            '<head>\n' +
            '<meta charset="utf-8">\n' +
            '<title>' + name + ' — ' + L.title + ' — Carino Systems</title>\n' +
            '<link rel="stylesheet" href="fonts/fonts.css">\n' +
            '<style>' + style + '</style>\n' +
            '</head>\n' +
            '<body>\n' +
            '<section class="page">\n' +
            '  <div class="watermark">' + carinoMark + '</div>\n' +
            '  <header>\n' +
            '    <div class="brand">' + carinoMark + '<div class="wordmark">Carino <span>Systems</span></div></div>\n' +
            '    <div class="meta"><b>' + L.doc + '</b><br>' + esc(c.kicker) + '<br>' + domain + '</div>\n' +
            '  </header>\n' +
            '\n' +
            '  <div class="hero">\n' +
            '    <div class="pmark">' + productMark + '</div>\n' +
            '    <div>\n' +
            '      <div class="kicker">' + esc(c.kicker) + '</div>\n' +
            '      <h1>' + name + '</h1>\n' +
            '      <p class="tag">' + esc(c.headline) + '</p>\n' +
            '    </div>\n' +
            '  </div>\n' +
            '  <p class="lede">' + esc(c.lede) + '</p>\n' +
            '\n' +
            '  <div class="cards">' + facts + '</div>\n' +
            '\n' +
            '  <h2><i>01</i> ' + L.does + '</h2>\n' +
            '  <div class="feat">' + feats + '</div>\n' +
            '\n' +
            '  <h2><i>02</i> ' + L.works + '</h2>\n' +
            '  <div class="steps">' + steps + '</div>\n' +
            '\n' +
            '  <h2><i>03</i> ' + L.who + '</h2>\n' +
            '  <ul class="who" data-last>' + who + '</ul>\n' +
            '\n' +
            '  <div class="card hi cta">\n' +
            '    <div><div class="l">' + L.open + '</div><div class="url">' + domain + '</div></div>\n' +
            '    <p class="note">' + esc('note' in c ? c.note : '') + '</p>\n' +
            '  </div>\n' +
            '\n' +
            '  <footer><span>carino.systems</span><span>' + L.doc + ' · ' + name + '</span><span>1 / 1</span></footer>\n' +
            '</section>\n' +
            '</body>\n' +
            '</html>\n';
    }

    function pageHead(c, carinoMark, doc, sub) {
        return '  <div class="watermark">' + carinoMark + '</div>\n' +
            '  <header>\n' +
            '    <div class="brand">' + carinoMark + '<div class="wordmark">Carino <span>Systems</span></div></div>\n' +
            '    <div class="meta"><b>' + esc(doc) + '</b><br>' + esc(sub) + '<br>' + esc(c.domain) + '</div>\n' +
            '  </header>';
    }
    function pageFoot(c, doc, n, total) {
        return '  <footer><span>carino.systems</span><span>' + esc(doc) + ' · ' + esc(c.name) + '</span><span>' + n + ' / ' + total + '</span></footer>';
    }

    // offers/build.py map_page(): the map is Topo's own SVG export, named by map.topo.
    function mapPage(c, carinoMark, doc, h2, n, total, files) {
        var m = c.map;
        var scen = (m.scenarios || []).map(function (s) {
            return '<div class="card"><b>' + esc(s.t) + '</b><span>' + esc(s.d) + '</span></div>';
        }).join('');
        var legend = (m.legend || []).map(function (l) {
            return '<span><svg viewBox="0 0 26 8"><line x1="1" y1="4" x2="25" y2="4" stroke="' + l[1] + '" stroke-width="2.4"' +
                (DASH[l[0]] || '') + '/></svg>' + esc(l[2]) + '</span>';
        }).join('');
        var svg = m.topo && files && files[m.topo] != null ? topoSvg(files[m.topo]) : '';
        return '<section class="page mapp">\n' +
            pageHead(c, carinoMark, doc, m.title) + '\n' +
            '  <h2><i>' + pad2(h2) + '</i> ' + esc(m.title) + '</h2>\n' +
            '  <p class="intro">' + esc(m.intro) + '</p>\n' +
            '  <div class="topo">' + svg + '</div>\n' +
            '  <div class="legend">' + legend + '<span class="src">Carino Topo · topo.carino.systems</span></div>\n' +
            '  <div class="feat" style="margin-top:16px" data-last-map>' + scen + '</div>\n' +
            pageFoot(c, doc, n, total) + '\n' +
            '</section>\n';
    }

    // offers/build.py price_page()
    function pricePage(c, carinoMark, doc, firstH2, n, total) {
        var p = c.prices, groups = '';
        (p.groups || []).forEach(function (g, i) {
            var rows = (g.rows || []).map(function (r) {
                return '<tr><td><b>' + esc(r[0]) + '</b><span>' + esc(r[1]) + '</span></td>' +
                    '<td class="n">$' + esc(r[2]) + '</td><td class="u">' + esc(r[3]) + '</td></tr>';
            }).join('');
            groups += '<h2><i>' + pad2(firstH2 + i) + '</i> ' + esc(g.title) + '</h2>' +
                '<table><thead><tr><th>Concepto</th><th class="n">MXN</th><th class="u">' + esc(g.unit_head) + '</th></tr></thead>' +
                '<tbody>' + rows + '</tbody></table>';
        });
        var notes = (p.notes || []).map(function (x) { return '<li>' + esc(x) + '</li>'; }).join('');
        return '<section class="page prices">\n' +
            pageHead(c, carinoMark, doc, p.title) + '\n' +
            '  <p class="intro">' + esc(p.intro) + '</p>\n' +
            '  ' + groups + '\n' +
            '  <ul class="notes" data-last-prices>' + notes + '</ul>\n' +
            pageFoot(c, doc, n, total) + '\n' +
            '</section>\n';
    }

    function render(c, opts) {
        opts = opts || {};
        if (!opts.style || !opts.mark) throw new Error('render() needs the template\'s style and mark (templateParts)');
        var lang = opts.lang || 'en';
        var kind = opts.kind || (isOffer(c) ? 'offer' : 'product');
        var productMark = opts.productMark ? cleanMark(opts.productMark) : opts.mark;
        var style = opts.style + EXTRA_CSS + (lang === 'ru' ? RU_CSS : '');
        if (kind !== 'offer') return productPage(c, style, opts.mark, productMark, lang, LABELS[lang] || LABELS.en);
        var L = OFFER_LABELS[lang] || OFFER_LABELS.en;
        var total = 1 + (c.map ? 1 : 0) + (c.prices ? 1 : 0);
        var out = productPage(c, style + MAP_CSS + PRICE_CSS, opts.mark, productMark, lang, L);
        var extra = '', h2 = 4, n = 2;
        if (c.map) { extra += mapPage(c, opts.mark, L.doc, h2, n, total, opts.files); h2++; n++; }
        if (c.prices) extra += pricePage(c, opts.mark, L.doc, h2, n, total);
        return out.replace('<span>1 / 1</span>', '<span>1 / ' + total + '</span>').replace('</body>', function () { return extra + '</body>'; });
    }

    /* ---- the fit check (browser) --------------------------------------- */

    function idx(el) { return Array.prototype.indexOf.call(el.parentNode.children, el); }
    // The content field an element of a rendered page shows, or null.
    function fieldOf(el) {
        for (; el && el.nodeType === 1; el = el.parentElement) {
            var page = el.closest && el.closest('.page');
            if (!page) return null;
            var c = el.parentElement;
            if (page.classList.contains('mapp')) {
                if (el.matches('h2') || el.matches('.meta')) return 'map.title';
                if (el.matches('.intro')) return 'map.intro';
                if (el.matches('.feat > .card > b')) return 'map.scenarios.' + idx(c) + '.t';
                if (el.matches('.feat > .card > span')) return 'map.scenarios.' + idx(c) + '.d';
                if (el.matches('.legend > span:not(.src)')) return 'map.legend.' + idx(el) + '.2';
                if (el.matches('.topo')) return 'map.topo';
            } else if (page.classList.contains('prices')) {
                if (el.matches('.meta')) return 'prices.title';
                if (el.matches('.intro')) return 'prices.intro';
                if (el.matches('.notes > li')) return 'prices.notes.' + idx(el);
                if (el.matches('h2')) return 'prices.groups.' + Array.prototype.indexOf.call(page.querySelectorAll('h2'), el) + '.title';
                var table = el.closest('table');
                if (table) {
                    var g = Array.prototype.indexOf.call(page.querySelectorAll('table'), table);
                    if (el.matches('th.u')) return 'prices.groups.' + g + '.unit_head';
                    var tr = el.closest('tbody tr');
                    if (tr) {
                        var r = 'prices.groups.' + g + '.rows.' + idx(tr) + '.';
                        if (el.matches('td > b')) return r + '0';
                        if (el.matches('td > span')) return r + '1';
                        if (el.matches('td.n')) return r + '2';
                        if (el.matches('td.u')) return r + '3';
                    }
                }
            } else {
                if (el.matches('.hero .kicker') || el.matches('.meta')) return 'kicker';
                if (el.matches('.hero h1')) return 'name';
                if (el.matches('.tag')) return 'headline';
                if (el.matches('.lede')) return 'lede';
                if (el.matches('.cards > .card > .l, .cards > .card > .v, .cards > .card > .s'))
                    return 'facts.' + idx(c) + '.' + el.className;
                if (el.matches('.feat > .card > b')) return 'features.' + idx(c) + '.t';
                if (el.matches('.feat > .card > span')) return 'features.' + idx(c) + '.d';
                if (el.matches('.steps > div > b')) return 'steps.' + idx(c) + '.t';
                if (el.matches('.steps > div > span')) return 'steps.' + idx(c) + '.d';
                if (el.matches('.who > li')) return 'audience.' + idx(el);
                if (el.matches('.cta .note')) return 'note';
                if (el.matches('.cta .url')) return 'domain';
            }
        }
        return null;
    }

    // Lines an element's text takes, and about how many characters its last line holds: cutting that
    // many saves a line.
    function lines(el) {
        var doc = el.ownerDocument, range = doc.createRange();
        range.selectNodeContents(el);
        var rects = Array.prototype.filter.call(range.getClientRects(), function (r) { return r.width > 0.5; });
        if (!rects.length) return { lines: 0, last: 0 };
        var tops = [], total = 0;
        rects.forEach(function (r) { total += r.width; if (!tops.some(function (t) { return Math.abs(t - r.top) < 3; })) tops.push(r.top); });
        var lastTop = Math.max.apply(null, tops), lastW = 0;
        rects.forEach(function (r) { if (Math.abs(r.top - lastTop) < 3) lastW += r.width; });
        var chars = Array.from(el.textContent).length;
        return { lines: tops.length, last: Math.max(1, Math.ceil(chars * lastW / Math.max(1, total))) };
    }

    // The fields whose last line could go: text of two lines or more that sets its row's height
    // (in a grid, a card shorter than its row's tallest card frees nothing).
    var TEXT = '.lede, .tag, .feat .card b, .feat .card span, .steps b, .steps span, .who li, .cards .card > div, ' +
        '.intro, .notes li, td > b, td > span, .legend > span';
    function shortenable(page) {
        var out = [];
        Array.prototype.forEach.call(page.querySelectorAll(TEXT), function (el) {
            var path = fieldOf(el);
            if (!path) return;
            var cell = el.closest('.card, .steps > div');
            if (cell && cell.parentElement && getComputedStyle(cell.parentElement).display === 'grid') {
                var top = cell.getBoundingClientRect().top, h = cell.getBoundingClientRect().height;
                var tallest = Array.prototype.some.call(cell.parentElement.children, function (sib) {
                    var b = sib.getBoundingClientRect();
                    return sib !== cell && Math.abs(b.top - top) < 2 && b.height > h + 1;
                });
                if (tallest) return;
            }
            var l = lines(el);
            if (l.lines > 1) out.push({ path: path, chars: l.last });
        });
        return out.sort(function (a, b) { return a.chars - b.chars; });
    }

    function fit(doc) {
        var problems = [];
        var pages = Array.prototype.slice.call(doc.querySelectorAll('.page'));
        pages.forEach(function (page, i) {
            var n = i + 1, foot = page.querySelector('footer');
            var footTop = foot ? foot.getBoundingClientRect().top : page.getBoundingClientRect().bottom;
            var last = page.querySelector('[data-last], [data-last-map], [data-last-prices]');
            var cta = page.querySelector('.cta');
            if (last) {
                var bottom = last.getBoundingClientRect().bottom;
                var limit = cta ? cta.getBoundingClientRect().top : footTop;
                var gap = Math.round(limit - bottom);
                if (gap < 8) problems.push({ page: n, what: cta ? 'band' : 'footer', px: 8 - gap, fields: shortenable(page) });
            }
            if (cta) {
                var ctaGap = Math.round(footTop - cta.getBoundingClientRect().bottom);
                if (ctaGap < 4) problems.push({ page: n, what: 'cta', px: 4 - ctaGap, fields: [{ path: 'note', chars: 0 }] });
            }
            var box = page.getBoundingClientRect(), wide = [];
            Array.prototype.forEach.call(page.querySelectorAll('*'), function (el) {
                // The watermark bleeds off the page on purpose; Topo's map is scaled into its box and
                // clipped by it, so only the box is measured, not the drawing's own parts.
                if (el.closest('.watermark') || (el.closest('.topo') && !el.classList.contains('topo'))) return;
                var b = el.getBoundingClientRect();
                if (b.right > box.right - 60 || el.scrollWidth > el.clientWidth + 1) {
                    var p = fieldOf(el);
                    if (p && wide.indexOf(p) < 0) wide.push(p);
                    else if (!p) wide.push(String(el.className && el.className.baseVal != null ? el.className.baseVal : el.className) || el.tagName);
                }
            });
            if (wide.length) problems.push({ page: n, what: 'wide', px: 0, fields: wide.map(function (p) { return { path: p, chars: 0 }; }) });
            if (page.classList.contains('mapp')) {
                var topo = page.querySelector('.topo');
                if (topo && !topo.querySelector('svg')) problems.push({ page: n, what: 'nomap', px: 0, fields: [{ path: 'map.topo', chars: 0 }] });
            }
        });
        return { ok: !problems.length, pages: pages.length, problems: problems };
    }

    var api = {
        version: 1,
        LABELS: LABELS, OFFER_LABELS: OFFER_LABELS,
        LIMITS: LIMITS, SUB_LIMITS: SUB_LIMITS, LIMITS_JA: LIMITS_JA, SUB_LIMITS_JA: SUB_LIMITS_JA, COUNTS: COUNTS,
        width: width, limits: limits, check: check,
        templateParts: templateParts, cleanMark: cleanMark, topoSvg: topoSvg,
        isOffer: isOffer, render: render, fit: fit, fieldOf: fieldOf, esc: esc
    };
    if (typeof module === 'object' && module.exports) module.exports = api;
    if (root) root.CarinoBrochure = api;
})(typeof window !== 'undefined' ? window : (typeof globalThis !== 'undefined' ? globalThis : this));
