from homeassistant.components.light import ColorMode,LightEntity,LightEntityFeature
import asyncio
from homeassistant.exceptions import HomeAssistantError
from .entity import LampEntity
from .api import LampError
from .const import MODES


async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([Lamp(entry.runtime_data)])


class Lamp(LampEntity,LightEntity):
    _attr_name=None
    _attr_supported_color_modes={ColorMode.HS}
    _attr_supported_features=LightEntityFeature.EFFECT|LightEntityFeature.TRANSITION
    _attr_effect_list=MODES

    def __init__(self,coordinator):super().__init__(coordinator,'light')
    @property
    def color_mode(self):return ColorMode.HS
    @property
    def is_on(self):return self.coordinator.data['on']
    @property
    def brightness(self):return round(self.coordinator.data['brightness']*255)
    @property
    def hs_color(self):return (self.coordinator.data['hue'],self.coordinator.data['saturation']*100)
    @property
    def effect(self):return MODES[self.coordinator.data['active_mode']]
    @property
    def extra_state_attributes(self):
        data=self.coordinator.data
        return {'underlying_mode':MODES[data['underlying_mode']],
                'output_layer':data['output_layer']['layer'],'schedule_suppressed':data['schedule_suppressed'],
                'underlying_persistence':'volatile' if data.get('volatile_lighting',False) else 'saved'}

    async def _command(self,on,kwargs):
        values={'on':on}
        if 'brightness' in kwargs:values['brightness']=kwargs['brightness']/255
        if 'hs_color' in kwargs:
            values.update(hue=kwargs['hs_color'][0]%360,saturation=kwargs['hs_color'][1]/100,mode=0)
        if 'effect' in kwargs:
            if kwargs['effect'] not in MODES:raise HomeAssistantError('Choose a supported lamp mode')
            values['mode']=MODES.index(kwargs['effect'])
        if 'transition' in kwargs:values['transition_s']=kwargs['transition']
        try:await self.coordinator.client.command('control',values)
        except LampError as error:raise HomeAssistantError(str(error)) from None
        await asyncio.sleep(.25) # device's slowest supported render period is 200 ms
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self,**kwargs):await self._command(True,kwargs)
    async def async_turn_off(self,**kwargs):await self._command(False,kwargs)
