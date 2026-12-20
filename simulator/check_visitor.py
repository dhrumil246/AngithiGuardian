"""Test the built guest demo or the Amplify site without credentials or API writes."""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


@contextmanager
def website():
    if '--hosted' in sys.argv:
        yield json.loads(Path('.local/hosting.json').read_text())['origin']
        return
    handler = partial(SimpleHTTPRequestHandler, directory="web/dist")
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()


def check(browser, origin, width):
    page = browser.new_page(viewport={'width': width, 'height': 844})
    page.set_default_timeout(8000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))

    def gate(route):
        req = route.request
        if req.method != 'GET' or req.resource_type in ('fetch', 'xhr', 'websocket', 'eventsource'):
            errors.append(req.method + ' ' + urlsplit(req.url).path)
            return route.abort()
        if not req.url.startswith(origin + '/'):
            return route.abort()  # exercise fallback fonts, too
        route.continue_()

    page.route('**/*', gate)
    # Drive the component's one-second timer deterministically.
    page.add_init_script("""const original = window.setTimeout;
        window.setTimeout = (fn, delay, ...args) => {
          if (delay !== 1000) return original(fn, delay, ...args);
          const id = original(fn, 600000);
          window.tick = () => {clearTimeout(id); fn()};
          return id;
        }""")

    def step(n):
        for _ in range(n):
            page.evaluate("window.tick()")
            page.evaluate("new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")

    def stage(name):
        page.locator('[data-stage="'+name+'"]').wait_for()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('form, .live-call, input').count() == 0

    def click(label):
        page.get_by_role('button', name=label, exact=True).click()

    if width == 390:
        page.goto(origin)
        page.locator('[name=password]').wait_for()
        page.get_by_role('link', name='Try Interactive Demo').click()
    else:
        page.goto(origin+'/?demo=1')
    stage('Baseline')
    step(4)
    stage('Watch')
    click('Pause')
    click('Resume')
    step(4)
    stage('Act')
    click("I'm awake")
    stage('Recovery')
    assert 'Occupant responded' in page.locator('.family').inner_text()
    click('Restart')
    step(18)
    stage('Call')
    Path('build').mkdir(exist_ok=True)
    page.screenshot(path=f'build/visitor-{width}.png', full_page=True)
    step(8)
    assert 'Calling Meera' in page.locator('.chain').inner_text()
    click('Press 1 to answer')
    stage('Recovery')
    assert 'Meera answered' in page.locator('.chain').inner_text()
    click('Restart')
    step(48)
    stage('Recovery')
    assert page.locator('.chain').inner_text().count('No answer') == 3
    assert 'Demo complete' in page.locator('.raw-controls').inner_text()
    click('Restart')
    stage('Baseline')
    page.get_by_role('link', name='Exit demo').click()
    page.locator('[name=password]').wait_for()
    assert not errors, errors
    page.close()
    print('Guest flows passed', width, flush=True)


with website() as origin, sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width in (390, 1366):
        check(browser, origin, width)
    browser.close()
