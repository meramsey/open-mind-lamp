import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import selector
from .api import LampClient,LampError,InvalidAuth
from .const import DOMAIN

SCHEMA=vol.Schema({vol.Required('host'):str,vol.Required('token'):selector.TextSelector(
    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))})


class ConfigFlow(config_entries.ConfigFlow,domain=DOMAIN):
    VERSION=1

    async def async_step_user(self,user_input=None):
        errors={}
        if user_input is not None:
            try:
                client=LampClient(async_get_clientsession(self.hass),user_input['host'],user_input['token'])
                state=await client.state()
                await self.async_set_unique_id(state['device_id'])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title='Open Mind Lamp '+state['device_id'][-6:],data=user_input)
            except InvalidAuth:errors['base']='invalid_auth'
            except (LampError,ValueError):errors['base']='cannot_connect'
        return self.async_show_form(step_id='user',data_schema=SCHEMA,errors=errors)

    async def async_step_reauth(self,entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reconfigure(self,user_input=None):
        errors={}
        if user_input is not None:
            entry=self._get_reconfigure_entry()
            try:
                state=await LampClient(async_get_clientsession(self.hass),user_input['host'],user_input['token']).state()
                if state['device_id']!=entry.unique_id:return self.async_abort(reason='wrong_device')
                return self.async_update_reload_and_abort(entry,data_updates=user_input)
            except InvalidAuth:errors['base']='invalid_auth'
            except (LampError,ValueError):errors['base']='cannot_connect'
        return self.async_show_form(step_id='reconfigure',data_schema=SCHEMA,errors=errors)

    async def async_step_reauth_confirm(self,user_input=None):
        errors={}
        if user_input is not None:
            entry=self._get_reauth_entry()
            try:
                state=await LampClient(async_get_clientsession(self.hass),user_input['host'],user_input['token']).state()
                if state['device_id']!=entry.unique_id:return self.async_abort(reason='wrong_device')
                return self.async_update_reload_and_abort(entry,data_updates=user_input)
            except InvalidAuth:errors['base']='invalid_auth'
            except (LampError,ValueError):errors['base']='cannot_connect'
        return self.async_show_form(step_id='reauth_confirm',data_schema=SCHEMA,errors=errors)
