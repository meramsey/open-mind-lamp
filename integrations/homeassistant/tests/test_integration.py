"""Tests against installed Home Assistant core; no physical lamp or HA instance."""
import asyncio
import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
import aiohttp
from aiohttp import web
from contextlib import asynccontextmanager
import pytest
import homeassistant  # initialize core's supported validation backend first

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from custom_components.open_mind_lamp.api import LampClient,LampError,InvalidAuth,validate_host
from custom_components.open_mind_lamp.light import Lamp
from custom_components.open_mind_lamp.sensor import LampSensor
from custom_components.open_mind_lamp.binary_sensor import LampBinary
from custom_components.open_mind_lamp.config_flow import ConfigFlow
from custom_components.open_mind_lamp.coordinator import LampCoordinator
from custom_components.open_mind_lamp import ALERT_SCHEMA,async_setup
from homeassistant.core import HomeAssistant,Context
from homeassistant.config_entries import ConfigEntry,ConfigEntryState
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.components.light import ColorMode
from types import MappingProxyType

TOKEN='a'*64
BASE='http://192.168.4.1/api/light/v1/'
STATE={'api_version':1,'credential_scope':'lighting','device_id':'test-lamp-123456','firmware':'0.3.1-dev.1','boot_id':42,
       'monotonic_ms':1000,'uptime_s':1,'available':True,'rng_healthy':True,'sample_count':20,
       'recording':False,'details_display':False,'on':True,'brightness':.64,'hue':120,'saturation':.9,
       'active_mode':1,'underlying_mode':1,'schedule_suppressed':False,'clock_valid':True,
       'integration':{'enabled':True,'schedule':{'enabled':False}},'output_layer':{'layer':'ambient'},
       'control':{'on':True,'brightness':.64,'hue':180,'saturation':.9,'mode':1,'transition_s':1.5}}


@asynccontextmanager
async def lamp_server():
    replies=[];writes=[]
    async def handle(request):
        assert request.headers['Authorization']=='Bearer '+TOKEN
        if request.method=='POST':writes.append(await request.json());return web.json_response({'ok':True})
        value=replies.pop(0) if replies else STATE
        if isinstance(value,int):return web.Response(status=value,headers={'Location':'https://example.com/'} if value==302 else {})
        if isinstance(value,str):return web.Response(text=value)
        return web.json_response(value)
    app=web.Application();app.router.add_route('*','/api/light/v1/{path}',handle)
    runner=web.AppRunner(app);await runner.setup();site=web.TCPSite(runner,'127.0.0.1',0);await site.start()
    host=f'127.0.0.1:{site._server.sockets[0].getsockname()[1]}'
    try:yield host,replies,writes
    finally:await runner.cleanup()


@pytest.mark.asyncio
async def test_authenticated_read_only_poll_and_control_payload():
    async with aiohttp.ClientSession() as session,lamp_server() as (host,replies,writes):
            replies.extend([dict(STATE,active_mode=0,brightness=.16,output_layer={'layer':'alert'}) for _ in range(3)])
            client=LampClient(session,'192.168.4.1',TOKEN,STATE['device_id'])
            client.host=host # loopback test server, never a real lamp
            await client.state();await client.state();assert not writes
            await client.command('control',{'on':False})
    assert len(writes)==1
    assert writes[0]['on'] is False and writes[0]['persist'] is False
    assert writes[0]['mode']==1 and writes[0]['brightness']==.64
    assert writes[0]['boot_id']==42 and writes[0]['valid_until_ms']==31000
    assert len(writes[0]['request_id'])==32


@pytest.mark.asyncio
async def test_auth_timeout_redirect_identity_and_reconnect(caplog):
    async with aiohttp.ClientSession() as session,lamp_server() as (host,replies,writes):
        client=LampClient(session,'192.168.4.1',TOKEN,STATE['device_id'])
        client.host=host;replies.append(401)
        with pytest.raises(InvalidAuth):await client.state()
        replies.append(dict(STATE,credential_scope='administrator'))
        with pytest.raises(InvalidAuth,match='dedicated'):await client.state()
        from unittest.mock import patch
        with patch.object(session,'request',side_effect=asyncio.TimeoutError()):
            with pytest.raises(LampError,match='Cannot reach'):await client.state()
        replies.append(302)
        with pytest.raises(LampError):await client.state()
        replies.append(dict(STATE,device_id='other'))
        with pytest.raises(LampError,match='identity changed'):await client.state()
        assert (await client.state())['on']
    assert TOKEN not in caplog.text


@pytest.mark.asyncio
async def test_oversized_and_unknown_api_rejected():
    async with aiohttp.ClientSession() as session,lamp_server() as (host,replies,writes):
        client=LampClient(session,'192.168.4.1',TOKEN)
        client.host=host;replies.append('x'*17000)
        with pytest.raises(LampError,match='limit'):await client.state()
        replies.append(dict(STATE,api_version=2))
        with pytest.raises(LampError,match='supported'):await client.state()
    for host in ['8.8.8.8','example.com','http://192.168.4.1','0.0.0.0','224.0.0.1']:
        with pytest.raises(ValueError):validate_host(host)


def coordinator():
    return SimpleNamespace(data=copy.deepcopy(STATE),last_update_success=True,
        async_add_listener=Mock(),client=SimpleNamespace(command=AsyncMock()),async_request_refresh=AsyncMock())


@pytest.mark.asyncio
async def test_native_light_modes_color_and_live_state():
    c=coordinator();entity=Lamp(c)
    assert entity.color_mode==ColorMode.HS and entity.brightness==163 and entity.hs_color==(120,90)
    for index,effect in enumerate(entity.effect_list):
        await entity.async_turn_on(effect=effect)
        assert c.client.command.call_args.args==('control',{'on':True,'mode':index})
    await entity.async_turn_on(hs_color=(360,50),brightness=128,transition=2)
    assert c.client.command.call_args.args==('control',{'on':True,'mode':0,'hue':0,'saturation':.5,'brightness':128/255,'transition_s':2})
    c.data.update(on=False,active_mode=0,schedule_suppressed=True)
    assert entity.is_on is False and entity.extra_state_attributes['schedule_suppressed']
    assert LampBinary(c,'schedule_suppressed','Quiet').is_on
    assert LampSensor(c,'underlying_mode','Mode',None).native_value=='Free Color Walk'
    c.data['volatile_lighting']=True
    assert entity.extra_state_attributes['underlying_persistence']=='volatile'
    c.last_update_success=False;assert not entity.available
    c.last_update_success=True;assert entity.available
    assert entity.unique_id=='test-lamp-123456_light'


@pytest.mark.asyncio
async def test_current_core_coordinator_auth_unavailable_and_poll_interval(tmp_path):
    hass=HomeAssistant(str(tmp_path))
    entry=ConfigEntry(domain='open_mind_lamp',title='Lamp',unique_id=STATE['device_id'],version=1,minor_version=1,
        data={'host':'192.168.4.1','token':TOKEN},options={},source='user',discovery_keys=MappingProxyType({}),subentries_data=[])
    client=SimpleNamespace(state=AsyncMock(return_value=STATE))
    c=LampCoordinator(hass,entry,client)
    assert c.update_interval.total_seconds()==15
    assert (await c._async_update_data())['device_id']==STATE['device_id']
    client.state.side_effect=InvalidAuth('revoked')
    with pytest.raises(ConfigEntryAuthFailed):await c._async_update_data()
    client.state.side_effect=LampError('offline')
    with pytest.raises(UpdateFailed):await c._async_update_data()
    await hass.async_stop()


@pytest.mark.asyncio
async def test_config_form_and_action_bounds(tmp_path):
    flow=ConfigFlow();flow.hass=HomeAssistant(str(tmp_path))
    result=await flow.async_step_user()
    assert result['type']=='form' and result['step_id']=='user'
    data=ALERT_SCHEMA({'config_entry_id':'entry'})
    assert data['priority']==1 and data['bypass_quiet'] is False
    for change in [{'duration_s':86401},{'priority':3},{'brightness':2},{'pattern':'strobe'}]:
        with pytest.raises(Exception):ALERT_SCHEMA({'config_entry_id':'entry',**change})
    await flow.hass.async_stop()


@pytest.mark.asyncio
async def test_real_home_assistant_action_dispatch_and_cancel(tmp_path):
    from unittest.mock import patch
    hass=HomeAssistant(str(tmp_path));c=coordinator()
    entry=SimpleNamespace(domain='open_mind_lamp',runtime_data=c,state=ConfigEntryState.LOADED)
    assert await async_setup(hass,{})
    with patch.object(hass,'config_entries',SimpleNamespace(async_get_entry=lambda _:entry)):
        await hass.services.async_call('open_mind_lamp','alert',{'config_entry_id':'test','hue':240,'duration_s':5},blocking=True)
        path,data=c.client.command.call_args.args
        assert path=='alert' and data['on'] is True and data['hue']==240 and data['bypass_quiet'] is False
        await hass.services.async_call('open_mind_lamp','cancel_overrides',{'config_entry_id':'test'},blocking=True)
        assert c.client.command.call_args.args==('cancel',{})
    await hass.async_stop()


@pytest.mark.asyncio
async def test_alert_action_honors_home_assistant_entity_permissions(tmp_path):
    from unittest.mock import patch
    from homeassistant.exceptions import Unauthorized
    from custom_components.open_mind_lamp import entity_registry
    hass=HomeAssistant(str(tmp_path));c=coordinator()
    entry=SimpleNamespace(domain='open_mind_lamp',runtime_data=c,state=ConfigEntryState.LOADED,entry_id='entry',unique_id=STATE['device_id'])
    entity=SimpleNamespace(entity_id='light.lamp',domain='light',unique_id=STATE['device_id']+'_light')
    user=SimpleNamespace(permissions=SimpleNamespace(check_entity=Mock(return_value=False)))
    await async_setup(hass,{})
    with patch.object(hass,'config_entries',SimpleNamespace(async_get_entry=lambda _:entry)), \
         patch.object(hass,'auth',SimpleNamespace(async_get_user=AsyncMock(return_value=user)),create=True), \
         patch.object(entity_registry,'async_get',return_value=object()), \
         patch.object(entity_registry,'async_entries_for_config_entry',return_value=[entity]):
        with pytest.raises(Unauthorized):
            await hass.services.async_call('open_mind_lamp','alert',{'config_entry_id':'entry'},blocking=True,context=Context(user_id='read-only'))
        c.client.command.assert_not_called()
        user.permissions.check_entity.return_value=True
        await hass.services.async_call('open_mind_lamp','alert',{'config_entry_id':'entry'},blocking=True,context=Context(user_id='allowed'))
        c.client.command.assert_awaited_once()
    await hass.async_stop()
