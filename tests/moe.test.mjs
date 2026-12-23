// node --test tests/*.test.mjs — Pink Moe (<html data-carino-theme="moe">):
// the page's tables, the marks, the head snippet and carino-theme.js stay in
// step with carino-theme.css, and the theme's text pairs stay at WCAG AA.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (f) => readFileSync(join(ROOT, f), 'utf8');
const UI = read('carino-ui.css');
const THEME = read('carino-theme.css');
const THEME_JS = read('carino-theme.js');
const INDEX = read('index.html');
const MARKS_PY = read('marks/marks.py');
const squash = (v) => v.replace(/\s+/g, '').toLowerCase();

// the body of a table the page script declares
function tableText(name) {
    const m = INDEX.match(new RegExp('const ' + name + ' = \\[([\\s\\S]*?)\\];\\n'));
    assert.ok(m, name + ' is declared in index.html');
    return m[1];
}
// the declarations of the first rule whose selector is exactly `selector`
function block(css, selector, from = 0) {
    const at = css.indexOf(selector + ' {', from);
    assert.ok(at >= 0, selector + ' is declared');
    return css.slice(at, css.indexOf('}', at));
}
const value = (decls, token) => {
    const m = decls.match(new RegExp('(?:^|[\\s;{])' + token + ':\\s*([^;]+);'));
    return m ? squash(m[1]) : null;
};

const LIGHT_SEL = ':root[data-carino-theme="moe"]';
const DARK_SEL = ':root[data-carino-theme="moe"]:not([data-theme="light"])';
const DARK_AT = THEME.indexOf('@media (prefers-color-scheme: dark)', THEME.indexOf(LIGHT_SEL + ' {'));
const LIGHT = block(THEME, LIGHT_SEL);
const DARK = block(THEME, DARK_SEL, DARK_AT);
// a token as the theme shows it: the dark block redeclares only what changes
const tok = (scheme, name) => {
    const v = (scheme === 'dark' && value(DARK, name)) || value(LIGHT, name);
    assert.ok(v, name + ' is declared for Pink Moe');
    return v;
};
// .ct-cat-<name> under Pink Moe: { '--c': …, '--on': …, '--t': …, '--tt': … }
function cat(scheme, name) {
    const sel = (scheme === 'dark' ? DARK_SEL : LIGHT_SEL) + ' .ct-cat-' + name;
    const m = THEME.slice(scheme === 'dark' ? DARK_AT : 0).match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\s*\\{([^}]*)\\}'));
    assert.ok(m, sel + ' is declared');
    return Object.fromEntries(['--c', '--on', '--t', '--tt'].map((k) => [k, value(m[1] + ';', k)]));
}

// the declarations of the Pink Moe rule for `sel` (the light one; dark only swaps tokens)
function rule(sel) {
    const m = THEME.match(new RegExp((LIGHT_SEL + ' ' + sel).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '\\s*\\{([^}]*)\\}'));
    assert.ok(m, sel + ' has a Pink Moe rule');
    return m[1] + ';';
}

/* ---------- colour maths (WCAG 2.x) ---------- */
// "#rgb", "#rrggbb" or "rgba(r,g,b,a)" to [r, g, b, a]
function rgba(c) {
    c = squash(c);
    let m = c.match(/^#([0-9a-f]{3})$/);
    if (m) return [...m[1]].map((h) => parseInt(h + h, 16)).concat(1);
    m = c.match(/^#([0-9a-f]{6})$/);
    if (m) return [0, 2, 4].map((i) => parseInt(m[1].slice(i, i + 2), 16)).concat(1);
    m = c.match(/^rgba?\(([\d.]+),([\d.]+),([\d.]+)(?:,([\d.]+))?\)$/);
    assert.ok(m, 'a colour the test can read: ' + c);
    return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
}
// a colour laid over an opaque ground, at its own alpha times `opacity`
function over(c, ground, opacity = 1) {
    const [r, g, b, a] = rgba(c), G = rgba(ground), k = a * opacity;
    return [r, g, b].map((v, i) => v * k + G[i] * (1 - k));
}
function luminance(rgb) {
    const [r, g, b] = rgb.map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function ratio(fg, bg, opacity = 1) {
    const ground = over(bg, '#000000');
    const hex = '#' + ground.map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
    const a = luminance(over(fg, hex, opacity)), b = luminance(ground);
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}
// the colour stops of a gradient
const stops = (v) => v.match(/#[0-9a-f]{6}/g);
const AA = 4.5, GRAPHIC = 3;
function atLeast(min, fg, bg, label, opacity = 1) {
    const r = ratio(fg, bg, opacity);
    assert.ok(r >= min, label + ' is ' + r.toFixed(2) + ':1, under ' + min + ':1');
}

/* ---------- the page's tables ---------- */
test('the Pink Moe swatches show the values carino-theme.css declares', () => {
    const rows = [...tableText('MOE_TOKENS').matchAll(/\[("--[\w-]+"(?:,\s*"[^"]*")+)\]/g)].map((r) => JSON.parse('[' + r[1] + ']'));
    assert.ok(rows.length >= 18, 'MOE_TOKENS lists the tokens');
    for (const [name, l, d] of rows) {
        assert.equal(value(LIGHT, name), squash(l), name + ' on light');
        assert.equal(tok('dark', name), squash(d), name + ' on dark');
    }
    // every carino-ui.css colour token is remapped, in both variants, and shown
    const shown = new Set(rows.map((r) => r[0]));
    const ui = block(UI, ':root');
    for (const m of ui.matchAll(/(--[\w-]+):\s*([^;]+);/g)) {
        if (!/#[0-9a-f]{3,6}\b|rgba?\(/i.test(m[2]) || /^--(sans|mono|display)$/.test(m[1])) continue;
        assert.ok(value(LIGHT, m[1]), m[1] + ' is remapped on light');
        assert.ok(value(DARK, m[1]), m[1] + ' is remapped on dark');
        assert.ok(shown.has(m[1]), m[1] + ' is in MOE_TOKENS');
    }
});

test('the Pink Moe category and hue tables show the values carino-theme.css declares', () => {
    const cats = [...tableText('MOE_CATS').matchAll(/\["(\w+)",\s*"\w+",\s*(\[[^\]]*\]),\s*(\[[^\]]*\])\]/g)];
    assert.equal(cats.length, 8, 'eight categories');
    for (const [, name, l, d] of cats) {
        for (const [scheme, row] of [['light', JSON.parse(l)], ['dark', JSON.parse(d)]]) {
            const css = cat(scheme, name);
            ['--c', '--on', '--t', '--tt'].forEach((k, i) => assert.equal(css[k], squash(row[i]), name + ' ' + k + ' on ' + scheme));
        }
    }
    const hues = [...tableText('MOE_HUES').matchAll(/\[("#[0-9a-f]+"(?:,\s*"#[0-9a-f]+"){3})\]/g)].map((r) => JSON.parse('[' + r[1] + ']'));
    assert.equal(hues.length, 7, 'seven hues');
    hues.forEach(([la, lb, da, db], i) => {
        assert.equal(value(LIGHT, '--moe-h' + i + 'a'), la, 'hue ' + i + ' a on light');
        assert.equal(value(LIGHT, '--moe-h' + i + 'b'), lb, 'hue ' + i + ' b on light');
        assert.equal(value(DARK, '--moe-h' + i + 'a'), da, 'hue ' + i + ' a on dark');
        assert.equal(value(DARK, '--moe-h' + i + 'b'), db, 'hue ' + i + ' b on dark');
    });
});

test('Pink Moe declares every --ct-* token Colourful declares', () => {
    const names = (decls) => [...new Set([...decls.matchAll(/(--ct-[\w-]+):/g)].map((r) => r[1]))].sort();
    assert.deepEqual(names(LIGHT), names(block(THEME, ':root[data-carino-theme="color"]')));
    // each alias points at a --moe-* token both variants can resolve
    for (const m of LIGHT.matchAll(/--ct-[\w-]+:\s*var\((--moe-[\w-]+)\)/g)) assert.ok(value(LIGHT, m[1]), m[1] + ' is declared');
});

/* ---------- marks ---------- */
test('every mark has its Pink Moe file, with the rose ring', () => {
    const m = INDEX.match(/const MARK_STEMS = \[([\s\S]*?)\];/);
    const stems = [...m[1].matchAll(/"([a-z]+)"/g)].map((r) => r[1]).sort();
    const files = readdirSync(join(ROOT, 'marks'));
    const moe = files.filter((f) => /-moe\.svg$/.test(f)).map((f) => f.slice(0, -8)).sort();
    assert.deepEqual(moe, stems, 'one <stem>-moe.svg per stem, and no other');
    const ring = MARKS_PY.match(/^MOE_RING = "(#[0-9a-f]{6})"/m);
    assert.ok(ring, 'marks.py declares MOE_RING');
    assert.equal(ring[1], value(LIGHT, '--moe-ring'), 'MOE_RING is --moe-ring');
    for (const stem of stems) {
        const svg = read('marks/' + stem + '-moe.svg');
        assert.match(svg, new RegExp('<path d="M 81\\.07 25\\.82 A 34\\.81 34\\.81 0 1 0 81\\.07 74\\.18"[^>]*stroke="' + ring[1] + '"'), stem + '-moe.svg has the rose ring');
        assert.ok(files.includes(stem + '.svg'), stem + '.svg exists');
    }
    // the gold marks stay gold
    assert.match(read('marks/carino.svg'), /stroke="#eab308"/);
    assert.doesNotMatch(read('marks/carino.svg'), new RegExp(ring[1]));
    // the page's own switch offers a mark that exists
    const own = INDEX.match(/data-mark-moe="marks\/([a-z]+)-moe\.svg"/);
    assert.ok(own && stems.includes(own[1]), 'the page opts in with one of the marks');
});

/* ---------- the head snippet and carino-theme.js ---------- */
const SNIPPET = INDEX.slice(INDEX.indexOf('id="carinoThemeColor"'), INDEX.indexOf('// @license-end'));
function metaMap(src, what) {
    const m = src.match(/META = \{([^}]*)\}/);
    assert.ok(m, what + ' has the META map');
    return Object.fromEntries([...m[1].matchAll(/(\w+):\s*\[\s*'(#[0-9a-f]{6})',\s*'(#[0-9a-f]{6})'\s*\]/g)].map((r) => [r[1], [r[2], r[3]]]));
}

test('the head snippet and carino-theme.js offer the same themes', () => {
    const pick = SNIPPET.match(/function pick\(v\) \{([^}]*)\}/);
    assert.ok(pick, 'the head snippet has pick()');
    // what pick() returns; 'colour' is only an alias it accepts
    const head = [...new Set([...pick[1].matchAll(/\? '(\w+)'/g)].map((r) => r[1]))].sort();
    const base = THEME_JS.match(/var THEMES = \[([^\]]*)\];/);
    assert.ok(base, 'carino-theme.js has THEMES');
    const js = [...base[1].matchAll(/'(\w+)'/g)].map((r) => r[1])
        .concat([...THEME_JS.matchAll(/THEMES\.push\('(\w+)'\)/g)].map((r) => r[1])).sort();
    assert.deepEqual(head, js);
    assert.deepEqual(js, ['color', 'gold', 'moe']);
    assert.deepEqual(Object.keys(metaMap(SNIPPET, 'the head snippet')).sort(), head, 'a theme-color for every theme');
    assert.match(INDEX, new RegExp('\\?theme=' + ['gold', 'color', 'moe'].join('\\|')), 'the snippet comment lists them');
    // moe is offered only where the script tag opts in
    assert.match(THEME_JS, /if \(MARK_MOE\) THEMES\.push\('moe'\);/);
    assert.match(INDEX, /<script src="carino-theme\.js"[^>]*data-mark-moe="/);
});

test('the head snippet and carino-theme.js paint the same theme-color, each theme\'s page colour', () => {
    const head = metaMap(SNIPPET, 'the head snippet'), js = metaMap(THEME_JS, 'carino-theme.js');
    assert.deepEqual(head, js);
    const gold = value(block(UI, ':root'), '--bg');
    assert.deepEqual(head.gold, [gold, gold]);
    const colour = block(THEME, ':root[data-carino-theme="color"]');
    const colourDark = block(THEME, ':root[data-carino-theme="color"]:not([data-theme="light"])', THEME.indexOf('@media (prefers-color-scheme: dark)'));
    assert.deepEqual(head.color, [value(colour, '--bg'), value(colourDark, '--bg')]);
    assert.deepEqual(head.moe, [value(LIGHT, '--bg'), value(DARK, '--bg')]);
    // without a script the page is Gold & Black
    assert.match(INDEX, new RegExp('<meta name="theme-color" content="' + gold + '" id="carinoThemeColor">'));
});

/* ---------- contrast, computed from the CSS ---------- */
for (const scheme of ['light', 'dark']) {
    const t = (name) => tok(scheme, name);
    const grounds = ['--bg', '--bg-card', '--bg-elev'];

    test('Pink Moe ' + scheme + ': text pairs are WCAG AA (4.5:1)', () => {
        const pair = (fg, bg, min = AA) => atLeast(min, t(fg), t(bg), fg + ' on ' + bg);
        for (const bg of grounds) {
            for (const fg of ['--text', '--text-sec', '--text-muted', '--accent', '--ok', '--warn', '--err', '--info']) pair(fg, bg);
        }
        pair('--text-muted', '--moe-cover');
        // a filled accent, resting and under the pointer
        pair('--moe-on-accent', '--accent');
        pair('--moe-on-accent', '--moe-accent-strong');
        // text on a tonal fill
        pair('--moe-on-tonal', '--moe-tonal');
        pair('--text-sec', '--moe-tonal');
        if (scheme === 'dark') pair('--text-muted', '--moe-tonal');
        // alerts and toasts, the command block
        for (const st of ['ok', 'warn', 'err', 'info']) pair('--moe-' + st + '-fg', '--moe-' + st + '-bg');
        pair('--moe-term-ink', '--moe-term-bg');
        pair('--moe-map-label', '--moe-map-bg');
        // the flat delta chip sits on a --border fill; a stale figure is dimmed text
        const flat = value(rule('.delta.flat'), 'color').match(/^var\((--[\w-]+)\)$/);
        assert.ok(flat, 'the flat delta takes a token');
        pair(flat[1], '--border');
        const dim = +value(rule('.is-stale :is(.num, .st-value)'), 'opacity');
        for (const bg of grounds) atLeast(AA, t('--text'), t(bg), 'a stale figure at ' + dim + ' on ' + bg, dim);
        // the wordmark, at every stop of its sweep
        for (const s of stops(t('--gold-text'))) {
            atLeast(AA, s, t('--bg'), 'wordmark stop ' + s + ' on --bg');
            atLeast(AA, s, t('--bg-elev'), 'wordmark stop ' + s + ' on --bg-elev');
        }
    });

    test('Pink Moe ' + scheme + ': category colours are WCAG AA (4.5:1)', () => {
        for (const name of ['blue', 'red', 'amber', 'green', 'purple', 'teal', 'pink', 'indigo']) {
            atLeast(AA, t('--moe-' + name), t('--bg-card'), '--moe-' + name + ' on --bg-card');
        }
        for (const name of ['blue', 'red', 'amber', 'green', 'purple', 'teal', 'pink', 'grey']) {
            const c = cat(scheme, name);
            atLeast(AA, c['--on'], c['--c'], '.ct-cat-' + name + ' --on on --c');
            // a tonal fill may be translucent: it sits on a card
            const tonal = '#' + over(c['--t'], t('--bg-card')).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');
            atLeast(AA, c['--tt'], tonal, '.ct-cat-' + name + ' --tt on --t');
        }
        // slice numerals are painted at .8 opacity, on a card or a well
        for (let i = 1; i <= 4; i++) {
            atLeast(AA, t('--moe-slice-' + i), t('--bg-elev'), '--moe-slice-' + i + ' at .8 on --bg-elev', 0.8);
            atLeast(AA, t('--moe-slice-' + i), t('--bg-card'), '--moe-slice-' + i + ' at .8 on --bg-card', 0.8);
        }
    });

    test('Pink Moe ' + scheme + ': display text and graphics are 3:1 or better', () => {
        // the page title is display text
        for (const s of stops(t('--moe-hero-text'))) atLeast(GRAPHIC, s, t('--bg'), 'title stop ' + s + ' on --bg');
        for (const bg of grounds) {
            // a control's edge (WCAG 1.4.11) and the marks' ring
            atLeast(GRAPHIC, t('--moe-line-strong'), t(bg), '--moe-line-strong on ' + bg);
            atLeast(GRAPHIC, t('--moe-ring'), t(bg), '--moe-ring on ' + bg);
        }
        atLeast(GRAPHIC, t('--accent'), t('--bg'), 'the focus ring on --bg');
        // the marks' pictogram colours
        const palette = MARKS_PY.match(/^MOE_PALETTE = \[([^\]]*)\]/m);
        assert.ok(palette, 'marks.py declares MOE_PALETTE');
        for (const c of palette[1].match(/#[0-9a-f]{6}/g)) {
            for (const bg of grounds) atLeast(GRAPHIC, c, t(bg), 'mark colour ' + c + ' on ' + bg);
        }
    });
}

test('the rosa documents: text pairs are WCAG AA (4.5:1), and both files carry the same theme', () => {
    const doc = read('documents/plantilla-documento-rosa.html');
    const pink = block(doc, '[data-theme="pink"]');
    assert.equal(squash(block(read('documents/hoja-membretada-rosa.html'), '[data-theme="pink"]')), squash(pink));
    for (const f of ['plantilla-documento', 'hoja-membretada']) {
        assert.match(read('documents/' + f + '-rosa.html'), /^<!DOCTYPE html>\n<html lang="es" data-theme="pink">/i, f + '-rosa.html selects the theme');
    }
    const v = (name) => value(pink, name);
    // paper, a card, and the dark end of a highlighted card
    const grounds = [v('--paper'), v('--card'), stops(v('--card-hi')).pop()];
    for (const fg of ['--text', '--body', '--sec', '--muted', '--accent', '--neg', '--pos']) {
        for (const bg of grounds) atLeast(AA, v(fg), bg, 'rosa ' + fg + ' on ' + bg);
    }
    assert.equal(v('--mark'), value(LIGHT, '--moe-ring'), 'the header C is the marks\' rose');
    atLeast(GRAPHIC, v('--mark'), v('--paper'), 'rosa header C on paper');
});
