#!/usr/bin/env python3
"""Review rendered dashboard layouts using synthetic localhost responses only."""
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


def visible_box(page,selector):
    return page.locator(selector).evaluate('''e=>{const b=e.getBoundingClientRect();
      const x=b.left+b.width/2,y=b.top+b.height/2,hit=document.elementFromPoint(x,y);
      return {x:b.x,y:b.y,width:b.width,height:b.height,
        in_view:b.top>=0&&b.bottom<=innerHeight&&b.left>=0&&b.right<=innerWidth,
        unobscured:!!hit&&(hit===e||e.contains(hit))}}''')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--engines',nargs='+',choices=['chromium','firefox','webkit'],default=['chromium','firefox','webkit'])
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    snapshot=json.loads(subprocess.check_output([str(ROOT/'.tools/host-tests/pipeline_fixture')],text=True))['snapshots'][0]
    state=fixtures.device_state(snapshot['color'])
    state.update(version=(ROOT/'VERSION').read_text().strip(),api_schema=2,rng=snapshot['rng'],source='Synthetic UI review')
    state['network'].update(ap_ssid='OpenMindLamp-DEMO',hostname='openmindlamp-demo',station_ip='192.0.2.10')
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self,*args):pass
        def end_headers(self):self.send_header('Cache-Control','no-store');super().end_headers()
    server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(ROOT/'web')))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();results=[]
    try:
        with sync_playwright() as driver:
            for engine in args.engines:
                browser=getattr(driver,engine).launch()
                for width,height in [(320,740),(390,844),(844,390),(768,1024),(1280,900)]:
                    page=browser.new_page(viewport={'width':width,'height':height},has_touch=True,device_scale_factor=1)
                    errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
                    def api(route):
                        assert route.request.method=='GET','Screenshot review must never mutate settings'
                        if route.request.url.endswith('/integrations'):
                            return route.fulfill(json={'api_version':1,'clock_valid':False,'schedule_suppressed':False,
                                'output_layer':{'layer':'ambient'},'active_overrides':0,'boot_id':42,'monotonic_ms':1000,
                                'integration':{'enabled':False,'allow_persistent':False,'credential_set':False,
                                'schedule':{'enabled':False,'start_minute':1320,'end_minute':420,'days':127,'timezone':'UTC0',
                                            'allow_alerts':False,'allow_urgent':False,'allow_manual':False}}})
                        route.fulfill(json=dict(fixtures.SETTINGS) if route.request.url.endswith('/settings') else state)
                    page.route('**/api/**',api)
                    page.goto(f'http://127.0.0.1:{server.server_port}/')
                    prefix=f'{engine}-{width}x{height}'
                    page.screenshot(path=str(args.output/(prefix+'-onboarding.png')))
                    page.locator('#token').fill(fixtures.TOKEN);page.locator('#auth button').click()
                    expect(page.locator('#connection-status')).to_have_text('Connected locally')
                    expect(page.locator('#lamp-fields')).not_to_have_attribute('disabled','')
                    expect(page.locator('.mobile-nav')).to_be_visible()
                    assert page.locator('#token').input_value()==''
                    row={'engine':engine,'width':width,'height':height,'states':{}}
                    def capture(name):
                        assert fixtures.TOKEN not in page.locator('body').inner_text()
                        row['states'][name]={'scroll_width':page.evaluate('document.documentElement.scrollWidth'),
                            'scroll_y':page.evaluate('scrollY'),'apply':visible_box(page,'#apply-settings')}
                        page.screenshot(path=str(args.output/(prefix+'-'+name+'.png')))
                    page.locator('#home').evaluate("e=>e.scrollIntoView({block:'start'})");capture('home')
                    page.locator('#lighting').evaluate("e=>e.scrollIntoView({block:'start'})");capture('lighting')
                    page.locator('[name=brightness]').fill('0.05');page.locator('[name=brightness]').blur();capture('draft')
                    page.locator('#view-advanced').click()
                    page.get_by_text('Sampling and hardware',exact=True).click()
                    page.locator('[name=gain_blue]').evaluate("e=>e.scrollIntoView({block:'center'})");capture('advanced-long-form')
                    page.locator('#view-simple').click();page.locator('#integration-panel > summary').click()
                    expect(page.locator('#integration-state')).to_contain_text('Local control disabled')
                    page.locator('#smart-home').evaluate("e=>e.scrollIntoView({block:'start'})");capture('smart-home')
                    row['page_errors']=errors;assert not errors
                    assert all(s['scroll_width']<=width for s in row['states'].values())
                    results.append(row);page.close()
                browser.close()
    finally:server.shutdown();server.server_close();thread.join()
    (args.output/'layout-review.json').write_text(json.dumps(results,indent=2)+'\n')
    print(f'Rendered {len(results)} viewport/engine cases without device access or mutation.')


if __name__=='__main__':main()
