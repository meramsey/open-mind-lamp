from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.entity import DeviceInfo
from .const import DOMAIN


class LampEntity(CoordinatorEntity):
    _attr_has_entity_name=True

    def __init__(self,coordinator,key):
        super().__init__(coordinator)
        self._attr_unique_id=f'{coordinator.data["device_id"]}_{key}'
        self._attr_device_info=DeviceInfo(identifiers={(DOMAIN,coordinator.data['device_id'])},
            name='Open Mind Lamp',manufacturer='Open Mind Lamp',model='Waveshare ESP32-S3-Matrix',
            sw_version=coordinator.data['firmware'])

    @property
    def available(self):
        return super().available and self.coordinator.data.get('available',False)
