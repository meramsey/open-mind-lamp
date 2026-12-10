"""Local-only v1 client. Credentials never appear in URLs or exceptions."""
import asyncio
import ipaddress
import re
import uuid
import math
import aiohttp


class LampError(Exception):
    """Sanitized device/transport failure."""


class InvalidAuth(LampError):
    """Revoked, disabled or invalid integration token."""


def validate_host(host):
    address=ipaddress.IPv4Address(host)
    if address.is_global or address.is_multicast or address.is_unspecified or str(address)=='255.255.255.255':
        raise ValueError('Use the lamp local IPv4 address')
    return str(address)


class LampClient:
    def __init__(self,session,host,token,expected_id=None):
        self.session=session;self.host=validate_host(host)
        if not re.fullmatch('[0-9a-f]{64}',token):raise ValueError('Invalid credential format')
        self._token=token
        self.expected_id=expected_id

    async def request(self,path,data=None):
        try:
            async with self.session.request('GET' if data is None else 'POST',
                f'http://{self.host}/api/light/v1/{path}',json=data,
                headers={'Authorization':f'Bearer {self._token}'},
                timeout=aiohttp.ClientTimeout(total=5),allow_redirects=False) as response:
                if response.status in (401,403):raise InvalidAuth('Integration disabled, revoked, or action not permitted')
                if response.status!=200:raise LampError(f'Lamp rejected command (HTTP {response.status})')
                raw=bytearray()
                async for chunk in response.content.iter_chunked(4096):
                    raw.extend(chunk)
                    if len(raw)>16384:raise LampError('Lamp response exceeds limit')
                import json
                result=json.loads(raw)
                if not isinstance(result,dict):raise LampError('Invalid lamp response')
                return result
        except (aiohttp.ClientError,asyncio.TimeoutError):
            raise LampError('Cannot reach the local lamp') from None
        except (ValueError,UnicodeError):raise LampError('Invalid lamp response') from None

    async def state(self):
        state=await self.request('state')
        if state.get('api_version')!=1 or not isinstance(state.get('device_id'),str) or not state['device_id']:
            raise LampError('Not a supported Open Mind Lamp v1 device')
        if state.get('credential_scope')!='lighting':raise InvalidAuth('Use a dedicated lighting credential, not the admin token')
        control=state.get('control')
        if not isinstance(control,dict) or set(control)!={'on','brightness','hue','saturation','mode','transition_s'}:
            raise LampError('Incomplete lamp control state')
        for data,key,limit in [(control,'brightness',1),(control,'hue',360),(control,'saturation',1),(control,'mode',9),
                               (control,'transition_s',30),(state,'brightness',1),(state,'hue',360),(state,'saturation',1),
                               (state,'active_mode',9),(state,'underlying_mode',9),(state,'boot_id',4294967295),
                               (state,'monotonic_ms',9007199254740)]:
            value=data.get(key)
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=limit:
                raise LampError('Invalid lamp control state')
            if key in ('mode','active_mode','underlying_mode','boot_id','monotonic_ms') and value!=int(value):
                raise LampError('Invalid lamp integer state')
            if key in ('mode','active_mode','underlying_mode','boot_id','monotonic_ms'):data[key]=int(value)
        if type(control['on']) is not bool or type(state.get('on')) is not bool:raise LampError('Invalid lamp switch state')
        if self.expected_id and state['device_id']!=self.expected_id:raise LampError('Lamp identity changed; review its address')
        if not state.get('integration',{}).get('enabled'):raise InvalidAuth('Enable smart-home control on the lamp')
        if state.get('details_display'):raise LampError('Pair the measurement/light board, not its Duo status display')
        return state

    async def command(self,path,fields):
        # Fresh monotonic deadline; no command is sent by reconnecting or polling.
        state=await self.state()
        envelope={'request_id':uuid.uuid4().hex,'boot_id':state['boot_id'],
                  'valid_until_ms':state['monotonic_ms']+30000}
        if path=='control':
            data=dict(state['control']);data.update(fields);data['persist']=False
        else:data=dict(fields)
        data.update(envelope)
        # No blind retries or deadline renewal. Callers may safely retry this exact
        # envelope through the documented API while its deadline remains valid.
        return await self.request(path,data)
