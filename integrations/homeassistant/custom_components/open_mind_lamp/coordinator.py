from datetime import timedelta
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .api import LampError,InvalidAuth
from .const import DOMAIN
import logging


class LampCoordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry,client):
        super().__init__(hass,logging.getLogger(__name__),name=DOMAIN,config_entry=entry,
                         update_interval=timedelta(seconds=15),always_update=False)
        self.client=client

    async def _async_update_data(self):
        try:return await self.client.state()
        except InvalidAuth as error:raise ConfigEntryAuthFailed(str(error)) from None
        except LampError as error:raise UpdateFailed(str(error)) from None
