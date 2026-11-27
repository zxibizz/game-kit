"""The shell of a game in the browser: offline, the update button, the installed iPhone window, every language.

    pwpy e2e/shell.py <game dir> [offline] [update] [iphone] [langs]   (all of them by default)

offline — after the first visit every file of sw.js is in the cache and the game opens with no network;
update  — a new version on the server shows the update button on the home screen, a tap reloads into it;
iphone  — the installed iPhone window (shorter than the screen by the status bar) is stretched to the screen,
          and is not when the window starts below the status bar (iOS 26: safe-area top 0);
langs   — every language on phones upright and on their side and on a tablet: nothing sticks out of the screen or
          its button, the settings and language sheets fit. Screenshots of the home screen per language.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from common import NODE, Check, serve, shots, wait_controlled, watch_errors  # noqa: E402

LANGS = ['en', 'de', 'es', 'fr', 'it', 'nl', 'pl', 'pt', 'tr', 'ru', 'ja', 'ko', 'zh']
IPHONE_UA = ('Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) '
             'Version/18.0 Mobile/15E148 Safari/604.1')

# elements whose content must fit inside them, and everything that must lie on the screen
FIT_JS = r'''() => {
  const bad = [], vw = innerWidth, vh = document.documentElement.getBoundingClientRect().height || innerHeight;
  const shown = (el) => el.offsetParent !== null || getComputedStyle(el).position === 'fixed';
  for (const el of document.querySelectorAll('button, .pill, .chip, h1, h2, .card, .bar')) {
    if (!shown(el) || el.closest('[hidden]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) continue;
    const name = el.id || el.className || el.tagName;
    if (el.scrollWidth > el.clientWidth + 1 && !el.classList.contains('langs')) bad.push(`${name}: text wider than it (${el.scrollWidth} > ${el.clientWidth})`);
    if (r.left < -1 || r.right > vw + 1 || r.top < -1 || r.bottom > vh + 1) bad.push(`${name}: off the screen (${r.left|0},${r.top|0} ${r.right|0},${r.bottom|0} of ${vw}x${vh|0})`);
  }
  return bad;
}'''


def check_offline(c, b, base):
    ctx = b.new_context(viewport={'width': 390, 'height': 844})
    page = ctx.new_page()
    errors = watch_errors(page)
    page.goto(base + '/')
    wait_controlled(page)
    sw = page.evaluate("fetch('sw.js').then((r) => r.text())")
    assets = re.findall(r"'([^']+)'", re.search(r'const ASSETS = \[([\s\S]*?)\];', sw).group(1))
    missing = page.evaluate('''async (assets) => {
      const keys = await caches.keys(), c = await caches.open(keys.find((k) => /-v\\d/.test(k)));
      const out = [];
      for (const a of assets) if (!(await c.match(a, { ignoreSearch: true }))) out.push(a);
      return out;
    }''', assets)
    c.ok(not missing, f'offline: all {len(assets)} files of sw.js are cached' + (f' (missing {missing[:5]})' if missing else ''))
    ctx.set_offline(True)
    page.reload()
    page.wait_for_selector('#home:not([hidden])', timeout=5000)
    c.ok(page.evaluate("!document.documentElement.classList.contains('loading')"), 'offline: the game opens with no network')
    page.goto(base + '/?from=homescreen')
    page.wait_for_selector('#home:not([hidden])', timeout=5000)
    c.ok(True, 'offline: the page opens with a query in its address too')
    c.ok(not errors, 'offline: no errors' + (f': {errors[:3]}' if errors else ''))
    ctx.close()


def check_update(c, b, game):
    tmp = pathlib.Path(tempfile.mkdtemp(prefix='e2e-update-'))
    copy = tmp / 'game'
    shutil.copytree(game, copy, ignore=shutil.ignore_patterns('.git', 'node_modules'))
    with serve(copy) as base:
        ctx = b.new_context(viewport={'width': 390, 'height': 844})
        page = ctx.new_page()
        errors = watch_errors(page)
        page.goto(base + '/')
        wait_controlled(page)
        page.wait_for_selector('#home:not([hidden])')
        old = page.evaluate("import('./version.js').then((m) => m.VERSION)")
        c.ok(page.locator('#btnUpdate').is_hidden(), f'update: no button while {old} is the newest')
        a, b2, p = map(int, old.split('.'))
        new = f'{a}.{b2}.{p + 1}'
        subprocess.run([NODE, 'tools/release.mjs', new], cwd=copy, check=True, capture_output=True)
        page.evaluate('navigator.serviceWorker.getRegistration().then((r) => r.update())')
        try:
            page.wait_for_selector('#btnUpdate:not([hidden])', timeout=10000)
            shown = True
        except Exception:
            shown = False
        c.ok(shown, f'update: {new} on the server shows the update button')
        if shown:
            page.screenshot(path=str(shots(game) / 'update-button.png'))
            with page.expect_navigation(timeout=10000):
                page.click('#btnUpdate')
            page.wait_for_selector('#home:not([hidden])')
            now = page.evaluate("import('./version.js').then((m) => m.VERSION)")
            c.ok(now == new, f'update: a tap reloads into {new} (got {now})')
            c.ok(page.locator('#btnUpdate').is_hidden(), 'update: the button is gone after the update')
        c.ok(not errors, 'update: no errors' + (f': {errors[:3]}' if errors else ''))
        ctx.close()
    shutil.rmtree(tmp, ignore_errors=True)


def check_iphone(c, b, base, game):
    # an iPhone 15/16: screen 393×852, the installed window 393×790 (the status bar), the page under the status bar
    for insets, stretched, label in [('59,0,34,0', True, 'under the status bar'), ('0,0,34,0', False, 'below the status bar (iOS 26)')]:
        ctx = b.new_context(viewport={'width': 393, 'height': 790}, screen={'width': 393, 'height': 852}, user_agent=IPHONE_UA,
                            device_scale_factor=3, is_mobile=True, has_touch=True)
        ctx.add_init_script('Object.defineProperty(navigator, "standalone", { get: () => true });')
        page = ctx.new_page()
        errors = watch_errors(page)
        page.goto(base + f'/?insets={insets}')
        page.wait_for_selector('#home:not([hidden])')
        page.wait_for_timeout(300)
        r = page.evaluate('''() => ({ pwa: document.documentElement.classList.contains('pwa'), tall: document.documentElement.classList.contains('tall'),
          appH: getComputedStyle(document.documentElement).getPropertyValue('--app-h').trim(),
          cv: document.querySelector('canvas') && document.querySelector('canvas').getBoundingClientRect().height,
          home: document.getElementById('home').getBoundingClientRect().height })''')
        c.ok(r['pwa'], f'iphone {label}: the pwa class is set')
        if stretched:
            c.ok(r['tall'] and r['appH'] == '852px', f'iphone {label}: the page is stretched to the screen ({r["appH"]})')
            c.ok(abs((r['cv'] or 0) - 852) < 1 and abs(r['home'] - 852) < 1, f'iphone {label}: the canvas and the screens are 852 tall ({r["cv"]}, {r["home"]})')
        else:
            c.ok(not r['tall'] and abs((r['cv'] or 0) - 790) < 1, f'iphone {label}: the page keeps the window\'s height ({r["cv"]})')
        page.screenshot(path=str(shots(game) / f'iphone-{"under" if stretched else "below"}.png'))
        c.ok(not errors, f'iphone {label}: no errors' + (f': {errors[:3]}' if errors else ''))
        ctx.close()


def check_langs(c, b, base, game, extra=None):
    sizes = [(375, 667), (390, 844), (568, 320), (844, 390), (820, 1180)]
    out = shots(game)
    for lang in LANGS:
        for w, h in sizes:
            ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=1)
            page = ctx.new_page()
            errors = watch_errors(page)
            page.goto(base + f'/?lang={lang}')
            page.wait_for_selector('#home:not([hidden])')
            page.wait_for_timeout(150)
            where = f'{lang} {w}x{h}'
            c.ok(page.evaluate('document.documentElement.lang') == lang, f'langs {where}: the page is in {lang}')
            bad = page.evaluate(FIT_JS)
            if (w, h) == (375, 667):
                page.screenshot(path=str(out / f'home-{lang}.png'))
            for opener, sheet in [('#btnSet', '#kitSettings'), ('#btnLang', '#kitLangs')]:
                page.click(opener)
                page.wait_for_selector(sheet + ':not([hidden])')
                page.wait_for_timeout(350)   # the card rises into place
                bad += [f'{sheet} ' + x for x in page.evaluate(FIT_JS)]
                page.keyboard.press('Escape')
                page.wait_for_selector(sheet, state='hidden')
            if extra:
                bad += extra(page)
            c.ok(not bad, f'langs {where}: everything fits' + (f': {bad[:4]}' if bad else ''))
            c.ok(not errors, f'langs {where}: no errors' + (f': {errors[:3]}' if errors else ''))
            ctx.close()
        # back to the device's language from the sheet
    ctx = b.new_context(viewport={'width': 390, 'height': 844}, locale='de-DE')
    page = ctx.new_page()
    page.goto(base + '/?lang=ru')
    page.wait_for_selector('#home:not([hidden])')
    page.goto(base + '/')
    page.wait_for_selector('#home:not([hidden])')
    c.ok(page.evaluate('document.documentElement.lang') == 'ru', 'langs: a picked language is remembered')
    page.click('#btnLang')
    with page.expect_navigation():
        page.click('#kitLangs button.auto')
    page.wait_for_selector('#home:not([hidden])')
    c.ok(page.evaluate('document.documentElement.lang') == 'de', 'langs: "device language" goes back to the device\'s (de)')
    ctx.close()


def main(game, which, extra_langs=None):
    game = pathlib.Path(game).resolve()
    c = Check(f'shell checks of {game.name}')
    with sync_playwright() as p:
        b = p.chromium.launch()
        with serve(game) as base:
            if 'offline' in which:
                check_offline(c, b, base)
            if 'iphone' in which:
                check_iphone(c, b, base, game)
            if 'langs' in which:
                check_langs(c, b, base, game, extra_langs)
        if 'update' in which:
            check_update(c, b, game)
        b.close()
    print(f'screenshots: {shots(game)}')
    c.done()


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    main(sys.argv[1], sys.argv[2:] or ['offline', 'update', 'iphone', 'langs'])
