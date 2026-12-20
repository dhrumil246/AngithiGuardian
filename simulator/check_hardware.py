"""Observe the hosted dashboard without competing for the ESP32 MQTT client ID."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import time
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--seconds', type=int, default=60)
    parser.add_argument('--sensor', choices=('mq2', 'xcluma-mq7'))
    args = parser.parse_args()
    origin = json.loads(Path('.local/hosting.json').read_text())['origin']
    api = json.loads(Path('.local/stack.json').read_text())['ApiUrl'].rstrip('/')
    if not origin.startswith('https://') or not urlsplit(origin).hostname.endswith('.amplifyapp.com'):
        raise SystemExit('Expected the configured Amplify deployment')

    def history(response):
        return response.url.split("?")[0] == api + '/readings' and response.request.method == 'GET' and response.status == 200

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={'width': 390, 'height': 844})
        page.goto(origin, wait_until='domcontentloaded', timeout=20000)
        if urlsplit(page.url).netloc != urlsplit(origin).netloc:
            raise SystemExit('Unexpected redirect')
        page.locator('[name=email]').fill('demo@example.invalid', timeout=12000)
        page.locator('[name=password]').fill(Path('.local/demo-password').read_text().strip())
        page.locator('form button').click()
        start = time.time()
        found = {}
        print('Waiting for five new hardware readings', flush=True)
        while time.time() - start < args.seconds:
            rows = page.wait_for_event('response', predicate=history, timeout=20000).json()
            if isinstance(rows, dict):
                rows = rows["rows"]
            for row in rows:
                if (row['mode'] == 'hardware' and row['deviceId'] == 'device-001'
                        and (not args.sensor or row.get('sensor') == args.sensor)
                        and datetime.fromisoformat(row['receivedAt']).timestamp() >= start
                        and datetime.fromisoformat(row['timestamp']).timestamp() >= start):
                    found[row['timestamp']] = row['rawAdc']
            if len(found) < 5 or rows[-1]['timestamp'] not in found:
                continue
            stamp = rows[-1]['timestamp']
            raw = found[stamp]
            panel = page.locator('[data-stage="Monitoring"]')
            panel.get_by_text(stamp.replace('T', ' ').replace('Z', ' UTC')).wait_for(timeout=5000)
            if args.sensor:
                label = 'MQ-2' if args.sensor == 'mq2' else 'MQ-7'
                assert f'Raw {label} ADC' in panel.locator('.raw-value').inner_text()
                print('Matched API and dashboard sensor', label)
            assert panel.locator('.raw-value b').inner_text() == str(raw)
            assert panel.locator('.raw-warning').count() == int(raw <= 3 or raw == 4095)
            print('Verified', len(found), 'samples through', stamp, 'range', min(found.values()), max(found.values()))
            Path('build').mkdir(exist_ok=True)
            page.screenshot(path='build/hardware-monitor.png', full_page=True)
            return
        raise SystemExit(f'Only {len(found)} fresh hardware samples observed')


if __name__ == '__main__':
    main()
