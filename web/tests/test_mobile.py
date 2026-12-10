"""Mobile-first browser contracts against a synthetic local lamp, never hardware."""
import copy
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from pathlib import Path
import subprocess
import threading
import unittest
from playwright.sync_api import sync_playwright, expect
import test_browser as fixtures

ROOT=Path(__file__).resolve().parents[1]


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        super().end_headers()
    def log_message(self,*args):
        pass


class MobileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames=json.loads(subprocess.check_output([str(ROOT.parent/'.tools/host-tests/color_fixture')],text=True))
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(NoCacheHandler,directory=str(ROOT)))
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.url=f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()

    def connect(self,page):
        self.settings=copy.deepcopy(fixtures.SETTINGS)
        self.state=fixtures.device_state(self.frames[5]);self.state['version']='0.3.0';self.state['api_schema']=2
        self.writes=[];self.offline=False;self.reject=False
        def api(route):
            request=route.request;path=request.url.split('/api/')[1]
            if self.offline:return route.abort()
            if self.reject:return route.fulfill(status=401,json={'error':'unauthorized'})
            if request.method=='GET':
                self.state['color']['mode']=self.settings['mode']
                return route.fulfill(json=self.settings if path=='settings' else self.state,headers={'Cache-Control':'no-store'})
            data=request.post_data_json;self.writes.append((path,data))
            if path=='settings':self.settings.update(data)
            return route.fulfill(json={'ok':True})
        page.route('**/api/**',api)
        page.goto(self.url);page.locator('#token').fill(fixtures.TOKEN);page.locator('#auth button').click()
        expect(page.locator('[name=brightness]')).to_be_enabled()
        expect(page.locator('.mobile-nav')).to_be_visible()
        expect(page.locator('h1')).to_be_visible()
        self.assertGreaterEqual(page.locator('h1').bounding_box()['height'],20)

    def test_simple_default_preference_and_original_controls(self):
        with sync_playwright() as p:
            for engine in (p.chromium,p.firefox,p.webkit):
                with self.subTest(engine=engine.name):
                    browser=engine.launch();context=browser.new_context(viewport={'width':390,'height':844},has_touch=True);page=context.new_page()
                    self.connect(page)
                    expect(page.locator('body')).to_have_attribute('data-interface','simple')
                    self.state['smart_home']={'layer':'ambient','underlying_mode':1,'active_overrides':0,'volatile_lighting':True}
                    expect(page.locator('#draft-status')).to_have_text('Temporary on lamp',timeout=10000)
                    self.assertEqual(self.writes,[])
                    expect(page.locator('#engineering')).to_be_hidden()
                    page.locator('[name=brightness]').fill('0.05')
                    page.locator('#view-advanced').click()
                    expect(page.locator('#engineering')).to_be_visible()
                    for name in ['sample_hz','accumulation_ms','frame_hz','sensitivity','rgb_order','gain_red','gain_green','gain_blue','palette_stage_net','palette_stage_increment','palette_leap_net']:
                        self.assertEqual(page.locator(f'[name={name}]').count(),1)
                    page.locator('#view-simple').click()
                    expect(page.locator('[name=brightness]')).to_have_value('0.05')
                    self.assertEqual(self.writes,[])
                    page.locator('#view-advanced').click();page.reload()
                    expect(page.locator('body')).to_have_attribute('data-interface','advanced')
                    expect(page.locator('[name=brightness]')).to_be_enabled()
                    self.assertEqual(self.writes,[])
                    other=page.context.new_page();other.goto(self.url)
                    expect(other.locator('body')).to_have_attribute('data-interface','advanced')
                    expect(other.locator('#login')).to_be_visible();other.close()
                    browser.close()

    def test_simple_apply_has_no_hidden_protocol_fields_or_duplicate_submit(self):
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(viewport={'width':393,'height':851},is_mobile=True,has_touch=True)
            self.connect(page);before=copy.deepcopy(self.settings)
            page.locator('#view-advanced').click()
            page.get_by_text('Sampling and hardware',exact=True).click()
            page.locator('[name=sample_hz]').fill('200')
            page.locator('#view-simple').click()
            page.locator('[name=mode]').select_option('7');page.locator('[name=brightness]').fill('0.05')
            page.evaluate("document.getElementById('controls').requestSubmit(); document.getElementById('controls').requestSubmit()")
            expect(page.locator('#notice')).to_contain_text('Settings applied')
            self.assertEqual(len(self.writes),1)
            self.assertEqual(set(self.writes[0][1]),{'mode','brightness'})
            for key in ['sample_hz','accumulation_ms','frame_hz','sensitivity','rgb_order','gain_red','gain_green','gain_blue']:
                self.assertEqual(self.settings[key],before[key])
            page.locator('#view-advanced').click()
            expect(page.locator('[name=sample_hz]')).to_have_value('200')
            browser.close()

    def test_disconnect_auth_and_active_trial_preserve_edits(self):
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page(viewport={'width':390,'height':844})
            self.connect(page);page.locator('#fade-seconds').fill('4.2')
            self.offline=True
            expect(page.locator('#connection-status')).to_contain_text('Disconnected',timeout=10000)
            expect(page.locator('#apply-settings')).to_be_disabled()
            expect(page.locator('#draft-status')).to_contain_text('Not connected')
            self.offline=False
            expect(page.locator('#connection-status')).to_have_text('Connected locally',timeout=10000)
            expect(page.locator('[name=smoothing_ms]')).to_have_value('4200')
            expect(page.locator('#draft-status')).to_contain_text('unsaved')
            self.state['session']['active']=True
            expect(page.locator('#apply-settings')).to_be_disabled(timeout=10000)
            page.locator('#view-advanced').click();expect(page.locator('#trial button')).to_be_disabled()
            expect(page.locator('#restart-walk')).to_be_disabled()
            self.assertEqual(self.writes,[])
            self.reject=True
            expect(page.locator('#login')).to_be_visible(timeout=10000)
            self.assertNotIn(fixtures.TOKEN,page.locator('body').inner_text())
            expect(page.locator('#token')).to_have_value('')
            browser.close()

    def test_portrait_landscape_keyboard_navigation_and_reduced_motion(self):
        with sync_playwright() as p:
            for engine in (p.chromium,p.webkit):
                for width,height in [(320,740),(390,844),(844,390),(1280,900)]:
                    with self.subTest(engine=engine.name,width=width,height=height):
                        browser=engine.launch();page=browser.new_page(viewport={'width':width,'height':height},has_touch=True,is_mobile=width<900,reduced_motion='reduce')
                        self.connect(page)
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width)
                        for link in page.locator('.mobile-nav a').all():
                            self.assertGreaterEqual(link.bounding_box()['height'],44)
                        page.locator('.mobile-nav a[href="#lighting"]').tap()
                        page.locator('[name=brightness]').focus();page.keyboard.press('ArrowRight')
                        page.locator('#view-advanced').click()
                        page.locator('[name=smoothing_ms]').focus()
                        expect(page.locator('body')).to_have_class('editing')
                        if width<760:
                            expect(page.locator('.mobile-nav')).to_be_hidden()
                            page.set_viewport_size({'width':width,'height':360})
                            expect(page.locator('[name=smoothing_ms]')).to_be_in_viewport(ratio=1)
                            page.set_viewport_size({'width':width,'height':height})
                        page.locator('[name=smoothing_ms]').fill('5000');page.keyboard.press('Tab')
                        self.assertTrue(page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches"))
                        page.locator('#view-advanced').focus();page.keyboard.press('Enter')
                        expect(page.locator('body')).to_have_attribute('data-interface','advanced')
                        self.state['source']='Long diagnostic text '*80
                        page.wait_for_timeout(1700)
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width)
                        browser.close()

    def test_home_shortcut_no_service_worker_and_upgrade_lock(self):
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page()
            self.connect(page)
            manifest=page.evaluate("fetch('/manifest.webmanifest',{cache:'no-store'}).then(r=>r.json())")
            self.assertEqual(manifest['start_url'],'/')
            self.assertNotIn('token',json.dumps(manifest))
            self.assertEqual(page.evaluate('navigator.serviceWorker.getRegistrations().then(r=>r.length)'),0)
            response=page.request.get(self.url+'/src/app.js')
            self.assertEqual(response.headers['cache-control'],'no-store')
            self.state['version']='0.3.1'
            expect(page.locator('#notice')).to_contain_text('firmware changed',timeout=10000)
            expect(page.locator('#apply-settings')).to_be_disabled()
            expect(page.locator('[name=brightness]')).to_be_disabled()
            self.assertEqual(self.writes,[])
            page.reload();expect(page.locator('[name=brightness]')).to_be_enabled()
            expect(page.locator('#diagnostics')).to_contain_text('0.3.1')
            self.state['network']['hostname']='another-lamp'
            expect(page.locator('#notice')).to_contain_text('identity or firmware changed',timeout=10000)
            expect(page.locator('#apply-settings')).to_be_disabled()
            expect(page.locator('[name=brightness]')).to_be_disabled()
            browser.close()

    def test_simple_preview_is_explicitly_normalized_advanced_command_unchanged(self):
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page()
            self.connect(page)
            self.state['color']['commanded_rgb']=[4,8,16]
            expect(page.locator('#simple-orb')).to_have_css('background-color','rgb(64, 128, 255)',timeout=10000)
            expect(page.locator('#simple-orb')).to_have_attribute('aria-label',re.compile('not optical brightness'))
            page.locator('#view-advanced').click()
            expect(page.locator('#orb')).to_have_css('background-color','rgb(4, 8, 16)')
            self.assertEqual(self.writes,[])
            page.locator('#view-simple').click();self.state['color']['commanded_rgb']=[0,0,0]
            expect(page.locator('#simple-orb')).to_have_css('background-color','rgb(0, 0, 0)',timeout=10000)
            browser.close()

    def test_text_and_control_boundary_contrast(self):
        def luminance(color):
            channels=[int(v)/255 for v in re.findall(r'\d+',color)[:3]]
            linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in channels]
            return sum(a*b for a,b in zip(linear,[.2126,.7152,.0722]))
        def ratio(a,b):
            x,y=sorted([luminance(a),luminance(b)]);return (y+.05)/(x+.05)
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page();self.connect(page)
            for light in [False,True]:
                if light:page.locator('#theme').click()
                colors=page.evaluate("""()=>{const panel=getComputedStyle(document.querySelector('section'));const button=getComputedStyle(document.getElementById('apply-settings'));const help=getComputedStyle(document.querySelector('.help'));return {text:panel.color,background:panel.backgroundColor,help:help.color,buttonText:button.color,buttonBg:button.backgroundColor,border:button.borderTopColor}}""")
                self.assertGreaterEqual(ratio(colors['text'],colors['background']),4.5)
                self.assertGreaterEqual(ratio(colors['help'],colors['background']),4.5)
                self.assertGreaterEqual(ratio(colors['buttonText'],colors['buttonBg']),4.5)
                self.assertGreaterEqual(ratio(colors['border'],colors['background']),3)
            browser.close()

    def test_navigation_does_not_cover_stop_during_pointer_gesture(self):
        with sync_playwright() as p:
            for engine in (p.chromium,p.firefox,p.webkit):
                with self.subTest(engine=engine.name):
                    browser=engine.launch();page=browser.new_page(viewport={'width':390,'height':844})
                    self.connect(page);page.locator('#view-advanced').click()
                    self.state['session'].update(active=True,available=True)
                    def stop(route):
                        self.state['session']['active']=False;self.writes.append(('session/stop',{}));route.fulfill(json={'ok':True})
                    page.route('**/api/session/stop',stop)
                    expect(page.locator('#stop')).to_be_enabled(timeout=10000)
                    page.locator('#study-request-file').focus()
                    expect(page.locator('.mobile-nav')).to_be_hidden()
                    point=page.locator('#stop').evaluate('''e=>{let b=e.getBoundingClientRect();
                        window.scrollBy(0,b.top+b.height/2-(innerHeight-24));b=e.getBoundingClientRect();
                        return {x:b.left+b.width/2,y:b.top+b.height/2}}''')
                    page.mouse.move(point['x'],point['y']);page.mouse.down()
                    page.wait_for_timeout(400)
                    expect(page.locator('.mobile-nav')).to_be_hidden()
                    page.mouse.up()
                    expect(page.locator('#export')).to_be_enabled()
                    expect(page.locator('.mobile-nav')).to_be_visible()
                    self.assertEqual(self.writes,[('session/stop',{})])
                    browser.close()

    def test_integration_panel_local_setup_alert_and_secret_handling(self):
        with sync_playwright() as p:
            for engine in (p.chromium,p.webkit,p.firefox):
                with self.subTest(engine=engine.name):
                    browser=engine.launch();page=browser.new_page(viewport={'width':390,'height':844},has_touch=True)
                    self.connect(page)
                    config={'enabled':False,'allow_persistent':False,'credential_set':False,'schedule':{
                        'enabled':False,'start_minute':1320,'end_minute':420,'days':127,'timezone':'UTC0',
                        'allow_alerts':False,'allow_urgent':False,'allow_manual':False}}
                    status={'api_version':1,'integration':config,'clock_valid':False,'schedule_suppressed':False,
                        'output_layer':{'layer':'ambient'},'active_overrides':0,'boot_id':42,'monotonic_ms':1000}
                    commands=[]
                    def route(request):
                        path=request.request.url.split('/api/')[1]
                        if request.request.method=='GET':return request.fulfill(json=status)
                        data=request.request.post_data_json;commands.append((path,data))
                        if path=='integrations':
                            config.update({k:v for k,v in data.items() if k!='rotate_credential'})
                            return request.fulfill(json=dict(config,new_credential='b'*64))
                        if path=='light/v1/alert':
                            status['active_overrides']=1
                            status['overrides']=[{'request_id':data['request_id'],'pattern':data['pattern'],'priority':data['priority'],'remaining_s':5,'selected':True}]
                        if path=='light/v1/cancel':status['active_overrides']=0;status['overrides']=[]
                        return request.fulfill(json={'ok':True})
                    page.route('**/api/integrations',route);page.route('**/api/light/v1/*',route)
                    page.locator('#integration-panel > summary').click()
                    expect(page.locator('#integration-state')).to_contain_text('Local control disabled')
                    self.assertEqual(commands,[])
                    page.locator('#integration-form [name=enabled]').check()
                    page.locator('#integration-form button').click()
                    expect(page.locator('#integration-state')).to_contain_text('Local control enabled')
                    expect(page.locator('#integration-token')).to_have_attribute('type','password')
                    self.assertNotIn('b'*64,page.locator('body').inner_text())
                    self.assertNotIn('b'*64,page.evaluate('JSON.stringify(localStorage)'))
                    page.locator('#integration-test').click()
                    expect(page.locator('#notice')).not_to_contain_text('Invalid')
                    page.wait_for_timeout(400)
                    alert=next(data for path,data in commands if path=='light/v1/alert')
                    self.assertEqual(alert['hue'],240);self.assertEqual(alert['duration_s'],5)
                    self.assertFalse(alert['bypass_quiet']);self.assertEqual(len(alert['request_id']),32)
                    page.locator('#integration-alerts button').click()
                    expect(page.locator('#integration-alerts button')).to_have_count(0)
                    self.assertTrue(any(data.get('target_id')==alert['request_id'] for path,data in commands if path=='light/v1/cancel'))
                    page.locator('#integration-cancel').click();page.wait_for_timeout(200)
                    self.assertTrue(any(path=='light/v1/cancel' for path,data in commands))
                    self.state['session']['active']=True
                    expect(page.locator('#integration-form button')).to_be_disabled(timeout=10000)
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),390)
                    held=[]
                    def delayed(request):
                        if request.request.method=='GET':return request.fulfill(json=status)
                        held.append(request)
                    page.route('**/api/integrations',delayed)
                    self.state['session']['active']=False
                    expect(page.locator('#integration-form button')).to_be_enabled(timeout=10000)
                    page.locator('#integration-form button').click()
                    page.wait_for_timeout(100);self.assertEqual(len(held),1)
                    page.locator('#logout').click()
                    held[0].fulfill(json=dict(config,new_credential='c'*64));page.wait_for_timeout(100)
                    expect(page.locator('#integration-token')).to_have_value('')
                    expect(page.locator('#integration-secret')).to_be_hidden()
                    browser.close()

    def test_everyday_controls_sticky_apply_and_scroll_guard(self):
        with sync_playwright() as p:
            for engine in (p.chromium,p.firefox,p.webkit):
                for width,height in [(320,740),(844,390)]:
                    with self.subTest(engine=engine.name,width=width):
                        browser=engine.launch();page=browser.new_page(viewport={'width':width,'height':height},has_touch=True)
                        self.connect(page)
                        expect(page.locator('#apply-settings')).to_be_disabled()
                        expect(page.locator('[name=brightness] + output')).to_have_text('64%')
                        page.locator('#fade-seconds').fill('4.2')
                        expect(page.locator('[name=smoothing_ms]')).to_have_value('4200')
                        page.locator('[name=saturation]').scroll_into_view_if_needed()
                        expect(page.locator('#apply-settings')).to_be_in_viewport(ratio=1)
                        self.assertTrue(page.locator('#apply-settings').evaluate('e=>{const b=e.getBoundingClientRect();return e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))}'))
                        expect(page.locator('#restart-walk')).to_be_disabled()
                        page.locator('#view-advanced').click()
                        expect(page.locator('[name=smoothing_ms]')).to_have_value('4200')
                        page.locator('#view-simple').click()
                        self.assertEqual(self.writes,[])
                        page.locator('#apply-settings').click()
                        expect(page.locator('#notice')).to_contain_text('Settings applied')
                        self.assertEqual(self.writes,[('settings',{'smoothing_ms':4200})])
                        expect(page.locator('#apply-settings')).to_be_disabled()
                        page.locator('#view-advanced').click()
                        page.locator('[name=smoothing_ms]').fill('1234')
                        page.locator('#view-simple').click()
                        expect(page.locator('#fade-seconds + output')).to_have_text('1.234 seconds')
                        page.locator('#apply-settings').click()
                        expect(page.locator('#apply-settings')).to_be_disabled()
                        self.assertEqual(self.writes[-1],('settings',{'smoothing_ms':1234}))
                        slider=page.locator('[name=brightness]');original=slider.input_value()
                        slider.dispatch_event('pointerdown',{'pointerType':'touch','pointerId':9,'clientX':100,'clientY':100})
                        slider.fill('0.1')
                        slider.dispatch_event('pointermove',{'pointerType':'touch','pointerId':9,'clientX':102,'clientY':140})
                        slider.dispatch_event('pointercancel',{'pointerType':'touch','pointerId':9})
                        expect(slider).to_have_value(original)
                        expect(page.locator('#apply-settings')).to_be_disabled()
                        page.locator('#lighting-help').tap()
                        expect(page.locator('#fade-help')).to_be_visible()
                        self.assertGreaterEqual(page.locator('.power-control').bounding_box()['height'],44)
                        page.locator('#controls [name=enabled]').uncheck()
                        page.locator('#apply-settings').click()
                        expect(page.locator('#notice')).to_contain_text('Settings applied')
                        self.assertEqual(self.writes[-1],('settings',{'enabled':False}))
                        self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width)
                        browser.close()


if __name__=='__main__':unittest.main()
