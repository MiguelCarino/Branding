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
    const disk = readdirSync(join(ROOT, 'marks')).filter((f) => /\.svg$/.test(f) && !/-(color|glyph|moe)\.svg$/.test(f))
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
