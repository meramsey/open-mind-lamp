#!/usr/bin/env python3
"""Capture original mobile UI illustrations with synthetic local responses only."""
import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import threading
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'web/tests'))
import test_browser as fixtures


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT/'docs/manuals/assets')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    document=json.loads(subprocess.check_output([str(ROOT/'.tools/host-tests/pipeline_fixture')],text=True))
    snapshot=document['snapshots'][0];state=fixtures.device_state(snapshot['color'])
    state.update(version=(ROOT/'VERSION').read_text().strip(),api_schema=2,rng=snapshot['rng'],source='Illustration — synthetic fixture')
    state['network'].update(ap_ssid='OpenMindLamp-DEMO',hostname='openmindlamp-demo',station_ip='192.0.2.10',connected=True)
    settings=dict(fixtures.SETTINGS)
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT/'web')))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=2)
            def api(route):
                if route.request.method!='GET':raise AssertionError('Illustrations must not submit mutations')
                if route.request.url.endswith('/integrations'):
                    return route.fulfill(json={'api_version':1,'clock_valid':False,'schedule_suppressed':False,
                        'output_layer':{'layer':'ambient'},'active_overrides':0,'boot_id':42,'monotonic_ms':1000,
                        'integration':{'enabled':False,'allow_persistent':False,'credential_set':False,
                        'schedule':{'enabled':False,'start_minute':1320,'end_minute':420,'days':127,'timezone':'UTC0',
                                    'allow_alerts':False,'allow_urgent':False,'allow_manual':False}}})
                route.fulfill(json=settings if route.request.url.endswith('/settings') else state)
            page.route('**/api/**',api)
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.locator('#token').fill(fixtures.TOKEN);page.locator('#auth button').click()
            expect(page.locator('[name=brightness]')).to_be_enabled();expect(page.locator('.mobile-nav')).to_be_visible()
            page.locator('#notice').evaluate("e=>e.textContent='Interface illustration · synthetic demonstration data'")
            assert page.locator('#token').input_value()==''
            for name,anchor in [('mobile-home','home'),('mobile-lighting','lighting')]:
                page.locator('#'+anchor).evaluate("e=>e.scrollIntoView({block:'start'})");page.screenshot(path=str(args.output/(name+'.png')))
            page.locator('#view-advanced').click();page.locator('#engineering').evaluate("e=>e.scrollIntoView({block:'start'})")
            page.screenshot(path=str(args.output/'mobile-advanced.png'))
            page.locator('#view-simple').click();page.locator('#integration-panel > summary').click()
            expect(page.locator('#integration-state')).to_contain_text('Local control disabled')
            page.locator('#smart-home').evaluate("e=>e.scrollIntoView({block:'start'})")
            page.screenshot(path=str(args.output/'mobile-smart-home.png'))
            page.locator('#ha-guide > summary').click()
            expect(page.locator('#ha-status')).to_contain_text('API v1')
            page.locator('#ha-connect').evaluate("e=>e.scrollIntoView({block:'start'})")
            page.screenshot(path=str(args.output/'ha-onboarding-guide.png'))
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join()
    print('Five synthetic UI illustrations captured. No lamp/network credentials used.')
