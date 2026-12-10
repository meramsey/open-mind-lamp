"""Optional local REST integration. Setup, polling and reconnect never mutate a lamp."""
import voluptuous as vol
import asyncio
from homeassistant.const import Platform
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import HomeAssistantError,Unauthorized
from homeassistant.auth.permissions.const import POLICY_CONTROL
from homeassistant.helpers import entity_registry
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import config_validation as cv
from .api import LampClient,LampError
from .coordinator import LampCoordinator
from .const import DOMAIN

PLATFORMS=[Platform.LIGHT,Platform.SENSOR,Platform.BINARY_SENSOR]
CONFIG_SCHEMA=cv.config_entry_only_config_schema(DOMAIN)
ALERT_SCHEMA=vol.Schema({vol.Required('config_entry_id'):str,
    vol.Optional('hue',default=0):vol.All(vol.Coerce(float),vol.Range(min=0,max=359.999999)),
    vol.Optional('saturation',default=1):vol.All(vol.Coerce(float),vol.Range(min=0,max=1)),
    vol.Optional('brightness',default=.32):vol.All(vol.Coerce(float),vol.Range(min=0,max=1)),
    vol.Optional('pattern',default='solid'):vol.In(['solid','pulse','flash']),
    vol.Optional('duration_s',default=10):vol.All(vol.Coerce(float),vol.Range(min=.1,max=86400)),
    vol.Optional('transition_s',default=0):vol.All(vol.Coerce(float),vol.Range(min=0,max=30)),
    vol.Optional('priority',default=1):vol.In([0,1,2]),vol.Optional('bypass_quiet',default=False):cv.boolean})


async def async_setup(hass,config):
    async def action(call):
        entry=hass.config_entries.async_get_entry(call.data['config_entry_id'])
        if entry is None or entry.domain!=DOMAIN or entry.state is not ConfigEntryState.LOADED or not getattr(entry,'runtime_data',None):raise HomeAssistantError('Select a loaded Open Mind Lamp integration entry')
        # Config-entry targeting must not bypass HA's entity-level control permissions.
        if call.context.user_id:
            user=await hass.auth.async_get_user(call.context.user_id)
            registry=entity_registry.async_get(hass)
            lights=[entity.entity_id for entity in entity_registry.async_entries_for_config_entry(registry,entry.entry_id)
                    if entity.domain=='light' and entity.unique_id==f'{entry.unique_id}_light']
            if user is None or not lights or not all(user.permissions.check_entity(entity_id,POLICY_CONTROL) for entity_id in lights):
                raise Unauthorized()
        coordinator=entry.runtime_data
        values={key:value for key,value in call.data.items() if key!='config_entry_id'}
        if call.service=='alert':values['on']=True
        try:await coordinator.client.command('alert' if call.service=='alert' else 'cancel',values)
        except LampError as error:raise HomeAssistantError(str(error)) from None
        await asyncio.sleep(.25)
        await coordinator.async_request_refresh()
    hass.services.async_register(DOMAIN,'alert',action,schema=ALERT_SCHEMA)
    hass.services.async_register(DOMAIN,'cancel_overrides',action,schema=vol.Schema({vol.Required('config_entry_id'):str,
        vol.Optional('target_id'):vol.All(str,vol.Match('^[0-9a-f]{32}$'))}))
    return True


async def async_setup_entry(hass,entry):
    client=LampClient(async_get_clientsession(hass),entry.data['host'],entry.data['token'],entry.unique_id)
    coordinator=LampCoordinator(hass,entry,client)
    await coordinator.async_config_entry_first_refresh()
    if coordinator.data['device_id']!=entry.unique_id:raise HomeAssistantError('Lamp identity changed; review the configured address')
    entry.runtime_data=coordinator
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    return True


async def async_unload_entry(hass,entry):
    return await hass.config_entries.async_unload_platforms(entry,PLATFORMS)
