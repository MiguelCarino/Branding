// node --test tests/*.test.mjs — the reference page and DESIGN.md's rules stay
// in step with carino-ui.css, which is the source of truth.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..');
const read = (f) => readFileSync(join(ROOT, f), 'utf8');
const UI = read('carino-ui.css');
const THEME = read('carino-theme.css');
const INDEX = read('index.html');
const squash = (v) => v.replace(/\s+/g, '').toLowerCase();

// [name, value, value…] rows of a table the page script declares
function table(name) {
    const m = INDEX.match(new RegExp('const ' + name + ' = \\[([\\s\\S]*?)\\n    \\];'));
    assert.ok(m, name + ' is declared in index.html');
    return [...m[1].matchAll(/\[("--[\w-]+"(?:,\s*"[^"]*")+)\]/g)].map((r) => JSON.parse('[' + r[1] + ']'));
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

test('the Color Tokens swatches show the values carino-ui.css declares', () => {
    const root = block(UI, ':root');
    for (const [name, val] of table('TOKENS')) assert.equal(value(root, name), squash(val), name);
});

test('the Colourful swatches show the values carino-theme.css declares', () => {
    const light = block(THEME, ':root[data-carino-theme="color"]');
    const darkAt = THEME.indexOf('@media (prefers-color-scheme: dark)');
    const dark = block(THEME, ':root[data-carino-theme="color"]:not([data-theme="light"])', darkAt);
    for (const [name, l, d] of table('CT_TOKENS')) {
        assert.equal(value(light, name), squash(l), name + ' on light');
        assert.equal(value(dark, name), squash(d), name + ' on dark');
    }
});

test('the fleet grid lists every mark in marks/', () => {
    const disk = readdirSync(join(ROOT, 'marks')).filter((f) => /\.svg$/.test(f) && !/-(color|glyph)\.svg$/.test(f))
        .map((f) => f.slice(0, -4)).sort();
    const m = INDEX.match(/const MARK_STEMS = \[([\s\S]*?)\];/);
    const page = [...m[1].matchAll(/"([a-z]+)"/g)].map((r) => r[1]);
    assert.deepEqual([...page].sort(), disk);
    assert.equal(page[0], 'carino', 'the hub comes first');
    assert.match(INDEX, new RegExp('All ' + page.length + ' are generated'), 'the intro states the same count');
});

test('two breakpoints and nothing else: 900px and 640px', () => {
    for (const [file, css] of [['carino-ui.css', UI], ['carino-branding.css', read('carino-branding.css')], ['carino-theme.css', THEME]]) {
        const widths = new Set([...css.matchAll(/\((?:max|min)-width:\s*(\d+)px\)/g)].map((r) => r[1]));
        for (const w of widths) assert.ok(['900', '640', '641'].includes(w), file + ' has a ' + w + 'px breakpoint');
    }
});

test('carino-ui.css uses only the radii DESIGN.md lists', () => {
    const ok = new Set(['0', '4px', '6px', '8px', '10px', '12px', '14px', '999px', '50%', 'var(--radius)']);
    for (const r of UI.matchAll(/border-radius:\s*([^;]+);/g)) {
        for (const part of r[1].trim().split(/\s+/)) assert.ok(ok.has(part), 'border-radius: ' + r[1]);
    }
});

test('every status component takes ok, warn, err and info', () => {
    for (const c of ['alert', 'toast', 'pill']) {
        for (const st of ['ok', 'warn', 'err', 'info']) assert.match(UI, new RegExp('\\.' + c + '\\.' + st + '\\s*\\{'), '.' + c + '.' + st);
    }
});

test('no section opens before a script says so, and no-script visitors see them all', () => {
    assert.match(INDEX, /<noscript><style>\.spec \{ display: block !important; \} \.toc-links \{ display: flex !important; \}<\/style><\/noscript>/);
});

test('the section bar links every section once, in six groups', () => {
    const nav = INDEX.slice(INDEX.indexOf('<nav class="toc"'), INDEX.indexOf('</nav>'));
    const linked = [...nav.matchAll(/<a href="#([\w]+)"/g)].map((r) => r[1]).sort();
    const secs = [...INDEX.matchAll(/<section class="spec" id="([\w]+)"/g)].map((r) => r[1]).sort();
    assert.deepEqual(linked, secs);
    assert.equal((nav.match(/class="toc-group"/g) || []).length, 6);
    assert.equal((nav.match(/class="toc-links"/g) || []).length, 6);
});

test('status never rests on colour alone: demo alerts and toasts start with a glyph, deltas with an arrow or sign', () => {
    const glyph = { ok: '✔', warn: '⚠', err: '✖', info: 'ℹ' };
    const boxes = [...INDEX.matchAll(/<div class="(alert|toast) (ok|warn|err|info)"[^>]*>(.)/gu)];
    assert.ok(boxes.length >= 8, 'the page shows every alert and toast');
    for (const [, c, st, first] of boxes) assert.equal(first, glyph[st], '.' + c + '.' + st + ' starts with ' + glyph[st]);
    const deltas = [...INDEX.matchAll(/<span class="delta (?:up|down|flat)">(.)/gu)];
    assert.ok(deltas.length >= 5);
    for (const [, first] of deltas) assert.match(first, /[▲▼+−—]/u);
});

test('system settings are honoured: more contrast, forced colours, and a visible focus on the toggle', () => {
    for (const [file, css] of [['carino-ui.css', UI], ['carino-theme.css', THEME]]) {
        assert.match(css, /@media \(prefers-contrast: more\)/, file + ' answers prefers-contrast');
        assert.match(css, /@media \(forced-colors: active\)/, file + ' answers forced-colors');
    }
    assert.match(UI, /\.switch input:focus-visible \+ \.track \{ outline: 2px solid var\(--accent\)/);
    // gradient text has a forced-colours answer in each file that paints one
    for (const css of [UI, THEME, read('carino-branding.css')]) {
        if (/background-clip: text/.test(css)) assert.match(css, /-webkit-text-fill-color: CanvasText/);
    }
});

// ---- colour-blind readers --------------------------------------------------
// The agreed measure: Viénot 1999 dichromat matrices applied in linear RGB,
// then the CIE76 distance (ΔE) in Lab. The bar: every pair of status colours
// is 25 or more apart in normal vision and under each deficiency, the accent
// is 20 or more from ok, err and info, and each status colour reads at 4.5:1
// or better as text on its theme's page, card and well.
const CVD = {
    protan: [[0.11238, 0.88762, 0], [0.11238, 0.88762, 0], [0.00401, -0.00401, 1]],
    deutan: [[0.29275, 0.70725, 0], [0.29275, 0.70725, 0], [-0.02234, 0.02234, 1]],
    tritan: [[1, 0.14461, -0.14461], [0, 0.85924, 0.14076], [0, 0.85924, 0.14076]],
};
const VIEWS = ['normal', 'protan', 'deutan', 'tritan'];
const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
const rgb = (hex) => [1, 3, 5].map((i) => lin(parseInt(hex.slice(i, i + 2), 16)));
const sim = (c, view) => view === 'normal' ? c
    : CVD[view].map((row) => Math.max(0, Math.min(1, row[0] * c[0] + row[1] * c[1] + row[2] * c[2])));
function lab(c) {
    const X = 0.4124 * c[0] + 0.3576 * c[1] + 0.1805 * c[2];
    const Y = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
    const Z = 0.0193 * c[0] + 0.1192 * c[1] + 0.9505 * c[2];
    const f = (t) => t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116;
    const fx = f(X / 0.9505), fy = f(Y), fz = f(Z / 1.089);
    return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)];
}
function dE(a, b, view) {
    const p = lab(sim(rgb(a), view)), q = lab(sim(rgb(b), view));
    return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}
function simHex(hex, view) {
    const enc = (v) => Math.round(255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055));
    return '#' + sim(rgb(hex), view).map((v) => enc(v).toString(16).padStart(2, '0')).join('');
}
const lum = (c) => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
function contrast(a, b) {
    const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m);
    return (x + 0.05) / (y + 0.05);
}
// `over` at `alpha` on top of `under`, mixed in sRGB as the browser does it
function tint(over, alpha, under) {
    const ch = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
    const o = ch(over), u = ch(under);
    return o.map((v, i) => lin(alpha * v + (1 - alpha) * u[i]));
}
const STATUS = ['ok', 'warn', 'err', 'info'];
function palettes() {
    const darkAt = THEME.indexOf('@media (prefers-color-scheme: dark)');
    return [
        ['Gold & Black', block(UI, ':root')],
        ['Colourful light', block(THEME, ':root[data-carino-theme="color"]')],
        ['Colourful dark', block(THEME, ':root[data-carino-theme="color"]:not([data-theme="light"])', darkAt)],
    ].map(([name, decls]) => {
        const get = (token) => {
            const v = value(decls, token);
            assert.match(String(v), /^#[0-9a-f]{6}$/, name + ' declares ' + token + ' as a six-digit hex');
            return v;
        };
        return { name, get };
    });
}

test('the simulation is the agreed one: a red keeps its hex under tritan and loses its red under protan', () => {
    assert.equal(simHex('#ef4444', 'tritan'), '#ef4444');
    assert.equal(simHex('#ef4444', 'protan'), '#6b6b46');
    assert.equal(simHex('#6cf489', 'deutan'), '#d8d88d');
    assert.ok(Math.abs(dE('#22c55e', '#ef4444', 'deutan') - 13.6) < 0.1, 'the old green and red were 13.6 apart under deutan');
});

test('status colours stay apart for colour-blind readers, in both themes and in the dark', () => {
    for (const { name, get } of palettes()) {
        for (const view of VIEWS) {
            // Colourful light keeps a green and a blue that read as green and blue;
            // without blue cones they cannot also stay 25 apart next to the blue
            // accent, so tritan has its own floors there (DESIGN.md) and shapes carry it
            const relaxed = name === 'Colourful light' && view === 'tritan';
            const pairBar = relaxed ? 18 : 25;
            const accentBar = relaxed ? 6 : 20;
            for (let i = 0; i < STATUS.length; i++) {
                for (let j = i + 1; j < STATUS.length; j++) {
                    const d = dE(get('--' + STATUS[i]), get('--' + STATUS[j]), view);
                    assert.ok(d >= pairBar, name + ': ' + STATUS[i] + ' and ' + STATUS[j] + ' are ' + d.toFixed(1) + ' apart under ' + view + ', under ' + pairBar);
                }
            }
            for (const st of ['ok', 'err', 'info']) {
                const d = dE(get('--accent'), get('--' + st), view);
                assert.ok(d >= accentBar, name + ': the accent and ' + st + ' are ' + d.toFixed(1) + ' apart under ' + view + ', under ' + accentBar);
            }
        }
    }
    // Gold & Black keeps its gold: the accent is the warning colour, on purpose
    const gold = palettes()[0].get;
    assert.equal(gold('--accent'), '#eab308');
    assert.equal(gold('--warn'), gold('--accent'));
});

test('each status colour reads at 4.5:1 as text on the page, a card and a well, plain and on its own tint', () => {
    for (const { name, get } of palettes()) {
        for (const st of STATUS) {
            const ink = get('--' + st);
            for (const ground of ['--bg', '--bg-card', '--bg-elev']) {
                const under = get(ground);
                const plain = contrast(rgb(ink), rgb(under));
                assert.ok(plain >= 4.5, name + ': --' + st + ' on ' + ground + ' is ' + plain.toFixed(2) + ':1');
                // pills and alerts tint at 8%, deltas and toasts at 10%
                const tinted = contrast(rgb(ink), tint(ink, 0.10, under));
                assert.ok(tinted >= 4.5, name + ': --' + st + ' on its 10% tint over ' + ground + ' is ' + tinted.toFixed(2) + ':1');
            }
        }
    }
});

// the declarations of every rule in `css` (carino-ui.css unless given) that lists `selector`
function rules(selector, css = UI) {
    const esc = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+');
    const re = new RegExp('(?:^|[,}/])\\s*' + esc + '\\s*(?:,[^{}]*)?\\{([^}]*)\\}', 'gm');
    return [...css.matchAll(re)].map((m) => m[1]).join(' ');
}

test('a status colour never passes for plain text: it keeps its chroma and its distance from --text', () => {
    // Colourful light once met the bar with a green so dark it read as black
    for (const { name, get } of palettes()) {
        for (const st of STATUS) {
            const ink = get('--' + st);
            const [, a, b] = lab(rgb(ink));
            assert.ok(Math.hypot(a, b) >= 25, name + ': --' + st + ' has a chroma of ' + Math.hypot(a, b).toFixed(1) + ', under 25');
            const d = dE(ink, get('--text'), 'normal');
            assert.ok(d >= 25, name + ': --' + st + ' is ' + d.toFixed(1) + ' from --text, under 25');
        }
        // no theme's green goes near black again
        const [L] = lab(rgb(get('--ok')));
        assert.ok(L >= 20, name + ': --ok has a lightness of ' + L.toFixed(1) + ', under 20');
    }
});

test('alert and toast text is the status colour itself, in both themes', () => {
    for (const c of ['alert', 'toast']) {
        for (const st of STATUS) {
            const decls = rules('.' + c + '.' + st);
            assert.equal(value(decls, 'color'), 'var(--' + st + ')', '.' + c + '.' + st + ' text in carino-ui.css');
            assert.doesNotMatch(decls, /#[0-9a-f]{3,8}\b|rgba?\(/i, '.' + c + '.' + st + ' takes every colour from its token');
            const themed = rules(':root[data-carino-theme="color"] .' + c + '.' + st, THEME);
            assert.equal(value(themed, 'color'), 'var(--ct-' + st + '-fg)', '.' + c + '.' + st + ' text in carino-theme.css');
        }
    }
    // Colourful's --ct-*-fg is the status token, in light and in dark
    for (const st of STATUS) {
        const fg = [...THEME.matchAll(new RegExp('--ct-' + st + '-fg:\\s*([^;]+);', 'g'))].map((m) => squash(m[1]));
        assert.deepEqual(fg, ['var(--' + st + ')', 'var(--' + st + ')'], '--ct-' + st + '-fg');
    }
    // emphasis inside an alert keeps the alert's colour: no second hue to confuse with a state
    assert.equal(value(rules('.alert b'), 'color'), 'inherit');
    // Gold & Black: the text on its own 8% / 10% tint over a well still reads at 4.5:1
    const gold = palettes()[0].get;
    for (const st of STATUS) {
        for (const alpha of [0.08, 0.10]) {
            const c = contrast(rgb(gold('--' + st)), tint(gold('--' + st), alpha, gold('--bg-elev')));
            assert.ok(c >= 4.5, '--' + st + ' on its ' + alpha * 100 + '% tint is ' + c.toFixed(2) + ':1');
        }
    }
    // Colourful light paints opaque fills: each status colour reads on its own
    const light = block(THEME, ':root[data-carino-theme="color"]');
    for (const st of STATUS) {
        const c = contrast(rgb(value(light, '--' + st)), rgb(value(light, '--ct-' + st + '-bg')));
        assert.ok(c >= 4.5, 'Colourful light: --' + st + ' on --ct-' + st + '-bg is ' + c.toFixed(2) + ':1');
    }
});

test('the details that keep a state readable: no filled sparkline, no split pill, no motion-only dot', () => {
    for (const dir of ['up', 'down', 'flat']) {
        assert.equal(value(rules('.spark.' + dir + ' .spark-line'), 'fill'), 'none', '.spark.' + dir + ' line is not filled');
        assert.match(String(value(rules('.spark.' + dir + ' .spark-dot'), 'fill')), /^var\(--(ok|err|accent)\)$/);
    }
    assert.equal(value(rules('.pill.ok'), 'white-space'), 'nowrap', 'a status pill keeps its shape and label on one line');
    assert.match(rules('.dot.live::before'), /box-shadow:\s*0 0 0 3px/, 'a live dot has a ring, not only a pulse');
    assert.match(UI, /@media \(prefers-reduced-motion: reduce\) \{ \.dot\.live::before \{ animation: none; \} \}/);
    for (const st of ['ok', 'info']) assert.doesNotMatch(rules('.dot.' + st + '::before'), /box-shadow:\s*0 0 8px/, '.dot.' + st + ' has no glow');
    assert.equal(value(rules('.delta.flat'), 'color'), 'var(--text-sec)');
    // alerts and toasts can draw the four shapes too, opt-in
    const shape = (decls) => /clip-path:\s*polygon\(([^)]*)\)/.exec(decls)?.[1].replace(/\s+/g, '')
        ?? (/border:\s*2px solid/.test(decls) ? 'ring' : /border-radius:\s*50%/.test(decls) ? 'disc' : null);
    for (const c of ['alert', 'toast']) {
        const shapes = STATUS.map((st) => shape(rules('.' + c + '.' + st + '.shape::before')));
        assert.equal(shapes[0], 'disc'); assert.equal(shapes[3], 'ring');
        assert.equal(new Set(shapes).size, 4, 'the four .' + c + '.shape marks differ');
    }
    for (const st of STATUS) assert.match(INDEX, new RegExp('<div class="alert ' + st + ' shape"'), 'a .alert.' + st + '.shape demo');
});

test('status has a shape as well as a colour: pills, dots, freshness stamps and sparklines', () => {
    const shape = (decls) => /clip-path:\s*polygon\(([^)]*)\)/.exec(decls)?.[1].replace(/\s+/g, '')
        ?? (/border:\s*2px solid/.test(decls) ? 'ring' : /border-radius:\s*50%/.test(decls) ? 'disc' : null);
    for (const c of ['pill', 'dot']) {
        const shapes = STATUS.map((st) => {
            const decls = rules('.' + c + '.' + st + '::before');
            assert.ok(decls, '.' + c + '.' + st + '::before has a rule');
            return shape(decls);
        });
        // the dot's own rule is the disc that .dot.ok keeps
        if (c === 'dot') shapes[0] ??= shape(rules('.dot::before'));
        assert.equal(shapes[0], 'disc', '.' + c + '.ok is a disc');
        assert.equal(shapes[3], 'ring', '.' + c + '.info is a ring');
        assert.ok(shapes[1] && shapes[2], '.' + c + '.warn and .err are drawn with a polygon');
        assert.equal(new Set(shapes).size, 4, 'the four .' + c + ' shapes differ');
    }
    assert.match(rules('.pill.ok::before'), /content:\s*""/, 'the pill marker is drawn, not typed');
    assert.match(rules('.pill.plain::before'), /content:\s*none/, '.pill.plain opts out');
    // freshness: stale and failed are polygons, paused is a ring, fresh is the disc
    const fresh = ['.fresh::before', '.fresh.stale::before', '.fresh.err::before', '.fresh.paused::before'].map((s) => shape(rules(s)));
    assert.equal(fresh[0], 'disc');
    assert.equal(fresh[3], 'ring');
    assert.equal(new Set(fresh).size, 4, 'the four freshness shapes differ');
    // sparklines: the end mark points the way the series went
    const up = shape(rules('.spark.up .spark-dot')), down = shape(rules('.spark.down .spark-dot'));
    assert.ok(up && down && up !== 'disc' && down !== 'disc', 'up and down sparklines end in a polygon');
    assert.notEqual(up, down, 'up and down point different ways');
    // forced colours keep the shapes visible
    const forced = UI.slice(UI.indexOf('@media (forced-colors: active)'));
    assert.match(forced, /\.pill\.ok::before/);
    assert.match(forced, /\.pill\.info::before/);
});

test('the reference page shows the shapes and an honest simulation of its status colours', () => {
    for (const st of STATUS) {
        assert.match(INDEX, new RegExp('<span class="pill ' + st + '" data-i18n>'), 'a .pill.' + st + ' demo');
        assert.match(INDEX, new RegExp('<span class="dot ' + st + '"'), 'a .dot.' + st + ' demo');
    }
    for (const dir of ['up', 'down', 'flat']) assert.match(INDEX, new RegExp('<svg class="spark ' + dir + '"'), 'a .spark.' + dir + ' demo');
    // every sparkline on the page sits in a block that also has a .delta
    for (const m of INDEX.matchAll(/<svg class="spark (?:up|down|flat)"[\s\S]*?<\/svg>([\s\S]{0,400})/g)) {
        assert.match(m[1], /class="delta (?:up|down|flat)"/, 'a sparkline is followed by its delta');
    }
    // the simulated pills carry exactly what the simulation gives for today's tokens
    const root = block(UI, ':root');
    const rows = [...INDEX.matchAll(/<div class="cvd-row" data-cvd="(\w+)">([\s\S]*?)<\/div>/g)];
    assert.deepEqual(rows.map((r) => r[1]), VIEWS);
    for (const [, view, html] of rows) {
        const pills = [...html.matchAll(/<span class="pill (\w+)" style="color:(#[0-9a-f]{6});/g)];
        assert.deepEqual(pills.map((p) => p[1]), STATUS, view + ' shows the four states');
        for (const [, st, hex] of pills) assert.equal(hex, simHex(value(root, '--' + st), view), view + ' ' + st);
    }
    assert.match(INDEX, /<strong>A simulation\.<\/strong>/, 'the demo says it is a simulation');
});
