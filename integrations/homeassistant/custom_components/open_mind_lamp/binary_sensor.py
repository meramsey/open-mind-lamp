from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.helpers.entity import EntityCategory
from .entity import LampEntity


async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([LampBinary(entry.runtime_data,key,name) for key,name in
        [('rng_healthy','RNG healthy'),('recording','Recording'),('schedule_enabled','Schedule enabled'),
         ('schedule_suppressed','Quiet hours active'),('alert_active','Alert active'),('clock_valid','Clock valid')]])


class LampBinary(LampEntity,BinarySensorEntity):
    _attr_entity_category=EntityCategory.DIAGNOSTIC
    def __init__(self,coordinator,key,name):super().__init__(coordinator,key);self.key=key;self._attr_name=name
    @property
    def available(self):return self.coordinator.last_update_success
    @property
    def is_on(self):
        data=self.coordinator.data
        if self.key=='schedule_enabled':return data['integration']['schedule']['enabled']
        if self.key=='alert_active':return data['output_layer']['layer'] in ('alert','urgent')
        return data[self.key]
