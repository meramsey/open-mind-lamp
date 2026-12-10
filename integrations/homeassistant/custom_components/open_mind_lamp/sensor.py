from homeassistant.components.sensor import SensorEntity,SensorStateClass
from homeassistant.helpers.entity import EntityCategory
from .entity import LampEntity
from .const import MODES


async def async_setup_entry(hass,entry,async_add_entities):
    async_add_entities([LampSensor(entry.runtime_data,key,name,unit) for key,name,unit in
        [('active_mode','Current lighting mode',None),('underlying_mode','Underlying mode',None),('uptime_s','Uptime','s'),('sample_count','Sample count',None)]])


class LampSensor(LampEntity,SensorEntity):
    _attr_entity_category=EntityCategory.DIAGNOSTIC
    def __init__(self,coordinator,key,name,unit):
        super().__init__(coordinator,key);self.key=key;self._attr_name=name;self._attr_native_unit_of_measurement=unit
        if key not in ('active_mode','underlying_mode'):self._attr_state_class=SensorStateClass.MEASUREMENT
    @property
    def native_value(self):
        value=self.coordinator.data[self.key];return MODES[value] if self.key in ('active_mode','underlying_mode') else value
