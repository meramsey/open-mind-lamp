"""Guided setup tests use synthetic local responses, never a physical lamp."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
import zipfile
from playwright.sync_api import sync_playwright,expect
import test_mobile as mobile

ROOT=Path(__file__).resolve().parents[2]


class OnboardingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):mobile.MobileTests.setUpClass.__func__(cls)
    @classmethod
    def tearDownClass(cls):mobile.MobileTests.tearDownClass.__func__(cls)
    connect=mobile.MobileTests.connect

    def mock_integration(self,page,version=1):
        cfg={'enabled':False,'allow_persistent':False,'credential_set':False,'schedule':{
            'enabled':False,'start_minute':1320,'end_minute':420,'days':127,'timezone':'UTC0',
            'allow_alerts':False,'allow_urgent':False,'allow_manual':False}}
        self.setup_writes=[]
        state={'api_version':version,'integration':cfg,'clock_valid':False,'schedule_suppressed':False,
            'output_layer':{'layer':'ambient'},'active_overrides':0,'boot_id':42,'monotonic_ms':1000}
        def route(r):
            path=r.request.url.split('/api/')[1]
            if r.request.method=='GET':return r.fulfill(json=state)
            data=r.request.post_data_json;self.setup_writes.append((path,data))
            if path=='integrations':
                cfg.update({k:v for k,v in data.items() if k!='rotate_credential'});cfg['credential_set']=True
                return r.fulfill(json=dict(cfg,new_credential='b'*64))
            return r.fulfill(json={'ok':True})
        page.route('**/api/integrations',route);page.route('**/api/light/v1/*',route)
        return cfg

    def test_guided_setup_copy_progress_and_no_hidden_schedule_save(self):
        with sync_playwright() as p:
            for engine in (p.chromium,p.firefox,p.webkit):
                with self.subTest(engine=engine.name):
                    browser=engine.launch();page=browser.new_page(viewport={'width':320,'height':740},has_touch=True)
                    page.add_init_script("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async value=>{window.copiedKey=value}}})")
                    self.connect(page);self.state['network'].update(connected=True,station_ip='192.0.2.10')
                    cfg=self.mock_integration(page);original_schedule=copy.deepcopy(cfg['schedule'])
                    page.locator('#settings a[href="#ha-connect"]').click();page.locator('#ha-guide > summary').click()
                    expect(page.locator('#ha-enable')).to_be_enabled();expect(page.locator('#ha-network')).to_contain_text('192.0.2.10',timeout=10000)
                    self.assertEqual(self.setup_writes,[])
                    page.locator('#integration-panel > summary').click()
                    page.locator('#integration-form [name=start]').fill('21:00')
                    page.locator('#ha-enable').evaluate("e=>{e.dispatchEvent(new MouseEvent('click',{bubbles:true}));e.dispatchEvent(new MouseEvent('click',{bubbles:true}));}")
                    expect(page.locator('#ha-copy')).to_be_enabled()
                    self.assertEqual(len(self.setup_writes),1);self.assertEqual(self.setup_writes[0][1]['schedule'],original_schedule)
                    expect(page.locator('#integration-form [name=start]')).to_have_value('21:00')
                    expect(page.locator('#integration-token')).to_have_attribute('type','password')
                    page.locator('#ha-copy').click();expect(page.locator('#ha-copy-status')).to_contain_text('copied')
                    self.assertEqual(page.evaluate('window.copiedKey'),'b'*64)
                    self.assertNotIn('b'*64,page.evaluate('JSON.stringify(localStorage)+JSON.stringify(sessionStorage)'))
                    for key in ['ha-installed','ha-added','ha-tested']:page.locator('#'+key).check()
                    expect(page.locator('#ha-progress')).to_have_attribute('value','5')
                    self.assertEqual(len(self.setup_writes),1)
                    page.locator('#ha-test').click();expect(page.locator('#ha-test-status')).to_contain_text('HA Light card separately')
                    page.locator('#ha-cancel').click();expect(page.locator('#ha-test-status')).to_contain_text('cancelled')
                    self.assertEqual([path for path,data in self.setup_writes],['integrations','light/v1/alert','light/v1/cancel'])
                    self.assertIn('8268d77.zip',page.locator('#ha-download').get_attribute('href'))
                    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),320)
                    page.locator('#logout').click();expect(page.locator('#integration-token')).to_have_value('')
                    browser.close()

    def test_manual_clipboard_fallback_and_unreachable_network_help(self):
        with sync_playwright() as p:
            browser=p.webkit.launch();page=browser.new_page(viewport={'width':844,'height':390})
            page.add_init_script("Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});document.execCommand=()=>false")
            self.connect(page);self.mock_integration(page)
            page.locator('#ha-guide > summary').click();expect(page.locator('#ha-network')).to_contain_text('No home-network address')
            page.locator('#ha-enable').click();expect(page.locator('#ha-copy')).to_be_enabled();page.locator('#ha-copy').click()
            expect(page.locator('#ha-copy-status')).to_contain_text('Show, select the key')
            expect(page.locator('#integration-token')).to_have_attribute('type','password')
            self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),844)
            browser.close()

    def test_version_mismatch_is_actionable_and_read_only(self):
        with sync_playwright() as p:
            browser=p.chromium.launch();page=browser.new_page()
            self.connect(page);self.mock_integration(page,version=99)
            page.locator('#ha-guide > summary').click()
            expect(page.locator('#ha-status')).to_contain_text('does not support')
            expect(page.locator('#ha-enable')).to_be_disabled();self.assertEqual(self.setup_writes,[])
            browser.close()

    def test_download_package_inventory_hash_and_source_match(self):
        path=ROOT/'docs/downloads/open-mind-lamp-ha-0.3.1-dev.1-8268d77.zip'
        manifest=json.loads(path.with_suffix('.json').read_text())
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),manifest['sha256'])
        self.assertEqual(manifest['source_commit'],'8268d77bec6231cbf4a3225710131fb68b095be8')
        with zipfile.ZipFile(path) as archive:
            self.assertIsNone(archive.testzip());self.assertEqual(set(archive.namelist()),set(manifest['files']))
            for name,digest in manifest['files'].items():
                data=archive.read(name);self.assertEqual(hashlib.sha256(data).hexdigest(),digest)
                source=ROOT/'LICENSE' if name.endswith('/LICENSE') else ROOT/'integrations/homeassistant'/name
                self.assertEqual(data,source.read_bytes())


if __name__=='__main__':unittest.main()
