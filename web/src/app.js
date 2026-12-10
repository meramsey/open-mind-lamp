// No CDN, telemetry, external fonts, or browser-side RNG driving the lamp.
const $ = id => document.getElementById(id);
let token = sessionStorage.getItem('oml-token') || '';
let current = null;
let pollPromise = null, epoch = 0, calibrationBusy = false, calibrationKey = '';
let colorReceivedAt = 0, colorTransitMs = 0;
let restartRequestCounter = 0;
let restartBusy = false;
let lockedStudyRequest = null;
let connected = false, settingsLoaded = false, mutationBusy = false, firmwareChanged = false, loadedVersion = null;
let loadedIdentity = null;
let applyingSettings = false;
const dirtyFields = new Set();
const simpleFields = new Set(['enabled','mode','brightness','saturation','starting_hue','smoothing_ms']);
const simpleModes = new Set([0,1,2,7,8]);
const modeDescriptions = {
  0:'Holds the starting color you choose below.',
  1:'Gently wanders around the color wheel.',
  2:'Gently pulses in brightness while colors keep wandering.',
  3:'Lights one selected LED for checking wiring and position.',
  4:'Holds a manual test color; guided wiring calibration is a separate Advanced action.',
  5:'Shows recent random-word activity as a pixel pattern.',
  6:'Shows whether an experimental recording is active.',
  7:'Starts white, then reveals a randomly chosen color through four levels.',
  8:'Random activity moves among eight colors, sometimes flashing white before a jump.',
  9:'Scores a fixed number of independently chosen colors for a preplanned experiment.'
};
function preference(key, fallback) { try { return localStorage.getItem(key) || fallback; } catch { return fallback; } }
function remember(key, value) { try { localStorage.setItem(key,value); } catch { /* Browser privacy policy: keep this tab usable. */ } }
function setInterface(view) {
  const selected=view==='advanced'?'advanced':'simple';
  document.body.dataset.interface=selected; remember('oml-view',selected);
  $('view-simple').setAttribute('aria-pressed',String(selected==='simple'));
  $('view-advanced').setAttribute('aria-pressed',String(selected==='advanced'));
  document.querySelector('.restart-controls').open=selected==='advanced';
  updateOutputs(); // Presentation only: never send settings or reload form values.
  colorAge();
}
function visibleEdits() {
  return [...dirtyFields].filter(name=>document.body.dataset.interface==='advanced' || simpleFields.has(name));
}
function updateLocks() {
  const s=current?.session, c=current?.calibration;
  const unavailable=!connected || !settingsLoaded || firmwareChanged || mutationBusy || applyingSettings;
  $('lamp-fields').disabled=unavailable || !!s?.active || !!c?.active;
  $('apply-settings').disabled=$('lamp-fields').disabled || !visibleEdits().length;
  const count=visibleEdits().length, hidden=dirtyFields.size-count;
  const draft=count?`${count} unsaved ${count===1?'change':'changes'}${hidden?' · Advanced edits also kept':''}`:hidden?'Advanced edits kept — switch views to apply':current?.smart_home?.volatile_lighting?'Temporary on lamp':'Saved';
  const message=!connected?'Not connected · edits kept':firmwareChanged?'Reload required':s?.active?'Recording · locked':c?.active?'Calibration · locked':applyingSettings?'Applying…':draft;
  if($('draft-status').textContent!==message) $('draft-status').textContent=message;
  $('restart-walk').disabled=unavailable || restartBusy || dirtyFields.size>0 || !current?.walk || !!s?.active || !!c?.active;
  const reason=!connected?'Connect to the lamp to change lighting.':firmwareChanged?'Reload the dashboard before changing lighting.':s?.active?'Recording in progress — lighting is locked.':c?.active?'Calibration in progress — lighting is locked.':dirtyFields.size?'Apply keeps the walk going. Save or reload edits before restarting.':'';
  if($('lighting-lock').textContent!==reason) $('lighting-lock').textContent=reason;
  $('reload-settings').disabled=!connected || mutationBusy;
  $('trial-fields').disabled=unavailable || !!s?.active || !!c?.active || !!s?.available || !!current?.rng_failed || !s?.storage_ready || current?.duo?.role==='details_display';
  for(const id of ['wifi','duo-config']) for(const e of $(id).elements) e.disabled=unavailable || !!s?.active || !!c?.active;
  $('recover').disabled=unavailable || !!s?.active || !!c?.active;
  $('duo-unpair').disabled=unavailable || !!s?.active || !!c?.active || !current?.duo?.paired;
  $('stop').disabled=unavailable || !s?.active;
  $('export').disabled=!connected || !s?.available || !!s?.active;
  $('clear').disabled=unavailable || !s?.available || !!s?.active;
  $('calibration-start').disabled=unavailable || calibrationBusy || current?.duo?.role==='details_display' || !!s?.active || !!c?.active || !!current?.rng_failed || !current?.led_ok || !current?.network?.rf_entropy_ready;
  for(const id of ['calibration-match','calibration-report','calibration-save']) $(id).disabled=unavailable || calibrationBusy || !c?.presented;
  $('calibration-cancel').disabled=unavailable || calibrationBusy;
}
function lockAssignmentFields(locked) {
  for (const name of ['condition','direction','protocol','samples']) $('trial').elements.namedItem(name).disabled = locked;
}
function notice(message, error = false) {
  if ($('notice').textContent !== message) $('notice').textContent = message;
  $('notice').classList.toggle('error', error);
}
function connection(message) { if($('connection-status').textContent!==message) $('connection-status').textContent=message; }
async function api(path, data) {
  const mutation=data!==undefined;
  if(mutation && (mutationBusy || !connected || !settingsLoaded || firmwareChanged))
    throw new Error(mutationBusy?'Please wait for the current action to finish.':'Connect to the lamp and load its settings before making changes.');
  if(mutation) { mutationBusy=true; updateLocks(); }
  const requestToken = token;
  const controller=new AbortController();
  const timeout=setTimeout(()=>controller.abort(),path==='export'?30000:8000);
  try {
  const response = await fetch(`/api/${path}`, {
    method: data === undefined ? 'GET' : 'POST', cache: 'no-store',
    signal:controller.signal,
    headers: { Authorization: `Bearer ${requestToken}`, 'Content-Type': 'application/json' },
    ...(data === undefined ? {} : { body: JSON.stringify(data) })
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    if (response.status === 401 && token === requestToken) { token = ''; ++epoch; sessionStorage.removeItem('oml-token'); $('login').hidden = false; connected=false; forgetIntegrationSecret(); updateLocks(); throw new Error('Token not accepted. Copy the lamp’s admin token again; your form edits are still here.'); }
    throw new Error(detail.error || `Device returned HTTP ${response.status}`);
  }
  return await (path === 'export' ? response.blob() : response.json());
  } catch(error) {
    if(error.name==='AbortError' || error instanceof TypeError) {
      connected=false; connection('Disconnected — reconnecting'); updateLocks();
      if(path==='export') throw new Error('Download interrupted. The saved trial is still on the lamp; reconnect and download again before clearing it.');
      throw new Error(mutation?'Connection lost during the action. It may have reached the lamp; check its current state before retrying. Nothing is resubmitted automatically.':'Cannot reach the lamp. Stay on its Wi-Fi or home network; your unsaved edits are kept.');
    }
    throw error;
  } finally { clearTimeout(timeout); if(mutation) { mutationBusy=false; updateLocks(); } }
}
function setForm(settings, preserveDirty = true) {
  for (const [name, value] of Object.entries(settings)) {
    const element = $('controls').elements.namedItem(name);
    if (element && (!preserveDirty || !dirtyFields.has(name))) { if (element.type === 'checkbox') element.checked = value; else element.value = value; }
  }
  settingsLoaded=true; updateOutputs(); updateLocks();
}
function updateOutputs() {
    const simple=document.body.dataset.interface==='simple';
    for(const element of $('controls').elements) if(element.name && (!simpleFields.has(element.name) || element.name==='smoothing_ms')) element.disabled=simple;
    const milliseconds=Number($('controls').elements.namedItem('smoothing_ms').value);
    const validFade=$('controls').elements.namedItem('smoothing_ms').value!=='' && Number.isFinite(milliseconds) && milliseconds>=0 && milliseconds<=30000;
    if(validFade) $('fade-seconds').value=milliseconds/1000;
    for (const input of document.querySelectorAll('input[type=range]')) {
      let value;
      if(input.id==='fade-seconds') value=validFade?(milliseconds===0?'Instant':`${Number((milliseconds/1000).toFixed(3))} seconds`):'Choose a fade time between 0 and 30 seconds';
      else if(input.name==='brightness') value=simple?`${Math.round(Number(input.value)/.125*100)}%`:`${(Number(input.value)*100).toFixed(1)}% PWM`;
      else if(input.name==='saturation') value=`${Math.round(Number(input.value)*100)}%`;
      else if(simple) {
        const hues=[0,28,55,120,180,240,275,315],names=['Red','Orange','Yellow','Green','Cyan','Blue','Purple','Magenta'];
        const distance=h=>Math.min(Math.abs(Number(input.value)-h),360-Math.abs(Number(input.value)-h));
        const nearest=hues.reduce((best,h,i)=>distance(h)<distance(hues[best])?i:best,0);
        value=names[nearest];
      } else value=`${input.value}°`;
      input.nextElementSibling.textContent=value; input.setAttribute('aria-valuetext',value);
    }
    const select=$('controls').elements.namedItem('mode'); const mode=Number(select.value);
    for(const option of select.options) option.hidden=document.body.dataset.interface==='simple' && !simpleModes.has(Number(option.value)) && Number(option.value)!==mode;
    $('mode-description').textContent=(modeDescriptions[mode] || 'Advanced visual mode.')+(!simpleModes.has(mode)&&document.body.dataset.interface==='simple'?' Open Advanced for its detailed controls.':'');
    $('palette-controls').hidden=![7,8].includes(mode);
    updateLocks();
}
function colorAge() {
  if (!current?.color || !token) { $('color-age').textContent = 'No current color snapshot'; return; }
  const color = current.color;
  const seconds = (color.age_ms + colorTransitMs + performance.now() - colorReceivedAt) / 1000;
  $('color-age').textContent = document.body.dataset.interface==='simple'
    ? (!color.valid?'Color output could not be confirmed.':!connected || seconds>5?`Last confirmed color · ${Math.floor(seconds)} seconds ago`:'Color updated just now')
    : `${color.valid ? 'Last transmitted command' : 'Output unknown; last successful command retained'} · frame ${color.frame_id} · ~${seconds.toFixed(1)} s ago${seconds > 5 ? ' · STALE' : ''}`;
}
function showCalibration(c, state) {
  const active = c.active;
  const key = `${c.run_id}:${c.step}`;
  if (key !== calibrationKey) { $('calibration-seen').value = c.expected; calibrationKey = key; }
  $('calibration-state').textContent = `Saved order: ${c.saved_order} (${c.saved_order_confirmed ? 'user-confirmed' : 'not confirmed by this workflow'}) · ${c.phase}${active ? ` · ${c.phase === 'identify' ? 'identify' : 'verify'} ${c.index + 1}/${c.phase === 'identify' ? 3 : 7} · proposed ${c.candidate_order} · ${Math.ceil(c.remaining_ms / 1000)} s left` : ''}`;
  $('calibration-expected').textContent = c.expected;
  $('calibration-start').disabled = active || state.session.active || state.rng_failed || !state.led_ok || !state.network.rf_entropy_ready || calibrationBusy;
  $('calibration-observation').hidden = !active || c.ready;
  const pending = !c.presented || calibrationBusy;
  $('calibration-match').disabled = pending; $('calibration-report').disabled = pending;
  $('calibration-save').hidden = !active || !c.ready;
  $('calibration-save').disabled = pending;
  $('calibration-cancel').hidden = !active;
  $('calibration-cancel').disabled = calibrationBusy;
}
function showState(state) {
  const reconnected=!connected && settingsLoaded;
  const identity=state.duo?.device_mac || state.network?.hostname;
  if((loadedVersion && loadedVersion!==state.version) || (state.api_schema && state.api_schema!==2) || (loadedIdentity && identity && loadedIdentity!==identity)) {
    firmwareChanged=true; notice('Lamp identity or firmware changed. Reload this page before applying changes; no settings were resubmitted.',true);
  }
  if(!loadedVersion) loadedVersion=state.version;
  if(!loadedIdentity) loadedIdentity=identity;
  connected=true; connection(firmwareChanged?'Firmware changed — reload page':'Connected locally');
  if(reconnected && !firmwareChanged) notice('Reconnected locally. Your edits are kept; review the current state before retrying an interrupted action.');
  current = state; colorReceivedAt = performance.now();
  $('login').hidden = true;
  const color = state.color;
  if (!color) throw new Error('Firmware lacks rendered color state; deploy the matching update.');
  const command = color.commanded_rgb;
  const modeOption=[...$('controls').elements.namedItem('mode').options].find(option=>Number(option.value)===color.mode);
  $('current-mode').textContent=`Current mode: ${modeOption?.textContent || 'Advanced mode'}`;
  if(state.smart_home && !['ambient','duo','calibration'].includes(state.smart_home.layer)) {
    const underlying=[...$('controls').elements.namedItem('mode').options].find(option=>Number(option.value)===state.smart_home.underlying_mode);
    $('current-mode').textContent=`${state.smart_home.layer==='quiet'?'Quiet hours':state.smart_home.layer==='protection'?'Protective blackout':'Temporary '+state.smart_home.layer} · underlying: ${underlying?.textContent || 'Advanced mode'}`;
  }
  const maximum=Math.max(...command);
  const preview=maximum>0?command.map(value=>Math.round(value*255/maximum)):[0,0,0];
  $('simple-orb').style.backgroundColor=color.valid?`rgb(${preview.join(', ')})`:'transparent';
  $('simple-orb').setAttribute('aria-label',color.valid?`Color-family preview ${preview.join(', ')}; not optical brightness`:'Color preview unavailable');
  $('hue').textContent = color.logical_hue.toFixed(1);
  $('orb').style.backgroundColor = color.valid ? `rgb(${command.join(', ')})` : 'transparent';
  $('orb').style.boxShadow = 'none';
  $('orb').setAttribute('aria-label', color.valid ? `Commanded RGB ${command.join(', ')}; not optically measured` : 'LED output unknown');
  $('rgb-command').textContent = `Commanded RGB: ${command.join(', ')} · ${color.lit_pixels}/64 pixels lit · ${color.channel_order} wire order`;
  colorAge();
  $('device').textContent = state.rng_failed ? 'RNG health alarm — sampling halted; LEDs off' : state.led_ok ? 'Lamp running independently' : 'LED error';
  const entries = {
    'Entropy source': state.source, 'Firmware': state.version,
    'Walk target hue': `${state.target_hue.toFixed(1)}°`, 'Smoothed walk hue': `${state.hue.toFixed(1)}°`,
    'Logical RGB (before transforms)': color.logical_rgb.join(', '),
    'Uptime': `${Math.floor(state.uptime_s)} s`, 'RNG words': state.rng_words,
    'One-bit fraction': state.rng_words ? (state.rng_ones / (32 * state.rng_words)).toFixed(5) : '—',
    'RNG gross-failure alarm': state.rng_failed ? 'LATCHED' : 'None observed',
    'RF entropy condition': state.network.rf_entropy_ready ? 'Active, no power save' : 'Unavailable',
    'Missed sample slots': state.missed_slots, 'Free heap': `${state.free_heap} bytes`
  };
  if (state.walk) {
    entries['Walk elapsed (this boot/reset)'] = `${(state.walk.elapsed_us / 1e6).toFixed(1)} s`;
    entries['Walk resets / last reason'] = `${state.walk.reset_count} · ${state.walk.last_reset_reason}`;
    entries['Boot identifier'] = state.walk.boot_id;
  }
  if(state.stack) {
    entries['Main stack minimum free'] = `${state.stack.main_free_min_bytes} / ${state.stack.main_size_bytes} bytes`;
    entries['HTTP stack minimum free'] = `${state.stack.http_free_min_bytes} / ${state.stack.http_size_bytes} bytes`;
  }
  $('diagnostics').replaceChildren(...Object.entries(entries).flatMap(([key, value]) => {
    const dt = document.createElement('dt'), dd = document.createElement('dd');
    dt.textContent = key; dd.textContent = value; return [dt, dd];
  }));
  const rng = state.rng;
  if (rng) {
    const modes = ['Fixed ambient', 'Random Walk', 'Walk + timed breathing brightness',
      'Walk + single pixel', 'Fixed manual calibration', 'Walk + RNG activity mask', 'Fixed experiment status',
       'White-to-Color v2', 'Rainbow v2', 'Fixed-N eight-way color outcome'];
    $('rng-mode').textContent = state.calibration.active ? 'Guided calibration overrides the walk display.' :
      `${modes[color.mode]}${!color.lit_pixels ? ' · output is black' : ''}. Use Random Walk (mode 1), LEDs enabled, for the live causality test.`;
    const values = {
      'Source / readiness': `${rng.source} · ${rng.ready ? 'ready (RF contract)' : 'NOT READY'}`,
      'Successful hardware samples': rng.successful_samples,
      'Rejected readiness reads': rng.rejected_reads,
      'Latest 32-bit word': rng.latest_word == null ? 'No samples yet' : rng.latest_word_hex,
      'Latest word ones / zeros': rng.latest_word == null ? '—' : `${rng.ones} / ${rng.zeros}`,
      'Latest net contribution': rng.latest_word == null ? '—' : `${rng.net >= 0 ? '+' : ''}${rng.net} net bits${rng.latest_applied ? ' (applied)' : ' (not applied)'}`,
      'Current window': `${rng.window_id} · ${rng.window_samples} words · net ${rng.window_net}`,
      'Pending target movement': `${rng.pending_movement_deg.toFixed(3)}°`,
      'Last committed movement': rng.last_commit.valid ? `${rng.last_commit.movement_deg.toFixed(3)}° from ${rng.last_commit.samples} words` : 'None yet',
      'Target / smoothed hue': `${rng.target_hue.toFixed(3)}° / ${rng.smoothed_hue.toFixed(3)}°`,
      'Frame walk / logical hue': `${color.walk_hue?.toFixed(3) ?? '—'}° / ${color.logical_hue.toFixed(3)}°`,
      'Final commanded RGB': color.commanded_rgb.join(', '),
      'Frame / transmission': `${color.frame_id} · ${color.valid ? 'successful command' : 'UNKNOWN'}`,
      'RNG health': rng.health_failed ? 'LATCHED FAILURE; sampling halted' : 'No gross failure observed',
      'Three separate clocks': `${rng.sample_hz} words/s · ${rng.accumulation_ms} ms/window · ${rng.frame_hz} frames/s`
    };
    $('rng-diagnostics').replaceChildren(...Object.entries(values).flatMap(([key, value]) => {
      const dt = document.createElement('dt'), dd = document.createElement('dd');
      dt.textContent = key; dd.textContent = value; return [dt, dd];
    }));
  } else $('rng-mode').textContent = 'Live RNG diagnostics require firmware 0.2.1 or later.';
  const palette=state.palette;
  const names=['red','orange','yellow','green','cyan','blue','purple','magenta'];
  const transitions=['none','initial color','activation','stage up','stage down','full color',
    'return to white','clockwise','counterclockwise','white flash','direct-leap arrival'];
  if(palette?.dynamics && [7,8].includes(color.mode)) {
    const d=palette.dynamics;
    const age=palette.color_since_us?Math.max(0,state.uptime_s-palette.color_since_us/1e6).toFixed(1):'—';
    $('palette-state').textContent=`${names[palette.index] || 'white'} · target ${names[palette.target_index]} · ${age} s in color · stage ${palette.level}/4 · last window z=${palette.deviation_z.toFixed(2)} · selections ${d.selections} (${d.target_selections} target) · full activations ${d.completed} · returns to white ${d.returns} · steps ${d.steps} · displacement ${45*d.displacement_steps}° · direct leaps ${d.leaps}`;
    $('palette-history').replaceChildren(...palette.history.map(event => {
      const li=document.createElement('li');
      li.textContent=`${(event.at_us/1e6).toFixed(2)} s uptime · ${transitions[event.kind]} · ${names[event.index] || 'white'} · stage ${event.stage} · sample ${event.sample}`;
      return li;
    }));
  } else {
    $('palette-state').textContent='Choose White-to-Color or Rainbow for palette scoring.';
    $('palette-history').replaceChildren();
  }
  const s = state.session;
  const integrity = s.acquisition_fault ? ` · INTEGRITY FAULT: ${s.rejected_reads} rejected reads, ${s.missed_slots} missed slots${s.acquisition_recovered ? ' · source recovered; fault remains latched' : ''}` : '';
  const finalization = s.schema === 2 && !s.committed && s.available ? ' · incomplete finalization; retain for diagnosis' : '';
  const progress=s.color_outcome?`${s.attempts} / ${s.planned} scheduled attempts`:`${s.count} / ${s.planned} words`;
  const colorProgress=s.color_outcome?` · color choices ${s.color_choices_recorded}/${s.color_choices_scheduled}, ${s.color_choices_missed} missed, ${s.color_hits} hits`:'';
  $('session').textContent = `${s.reason} · ${progress}${s.id ? ` · ${s.id}` : ''}${colorProgress}${integrity}${finalization}`;
  $('network').textContent = `${state.network.ap_ssid} · AP: 192.168.4.1 · LAN: ${state.network.station_ip || 'not connected'} · ${state.network.hostname}.local`;
  const duo=state.duo || {};
  $('duo-state').textContent=`${duo.role || 'disabled'} · device STA MAC: ${duo.device_mac || '—'} · peer: ${duo.peer_mac || '—'} · ${duo.fresh ? 'FRESH' : duo.paired ? 'STALE / DISCONNECTED' : 'UNPAIRED'} · remote ${duo.remote_session_active ? 'trial active' : 'idle'} · epoch ${duo.session_epoch || 0} · received #${duo.sequence_received || 0}${duo.sequence_gap ? ' · SEQUENCE GAP' : ''} · gaps ${duo.gaps_total || 0} · dropped ${duo.discarded_packets || 0} · remote samples ${duo.remote_sample_count || 0} · remote health ones ${duo.remote_health_ones || 0}`;
  showCalibration(state.calibration, state);
  updateLocks();
}
async function poll() {
  if (!token) return;
  if (pollPromise) return pollPromise;
  const requestedEpoch = epoch;
  pollPromise = (async () => {
    const started = performance.now();
    const state = await api('status');
    if (epoch === requestedEpoch && token) {
      colorTransitMs = performance.now() - started; // conservative full request time, no clock synchronization
      showState(state);
      if (!settingsLoaded) setForm(await api('settings'));
    }
  })();
  try { await pollPromise; } catch(error) {
    connected=false; connection(token?'Disconnected — reconnecting':'Token required'); updateLocks(); throw error;
  } finally { pollPromise = null; }
}
async function refresh() { if (pollPromise) await pollPromise.catch(() => {}); await poll(); }
async function change(path, data) {
  ++epoch; // Do not apply a status response that predates this mutation.
  await api(path, data); await refresh();
}
function run(action) { return async event => { event?.preventDefault(); try { await action(); } catch (error) { notice(error.message, true); } }; }
$('auth').addEventListener('submit', run(async () => {
  token = $('token').value.trim(); $('token').value=''; ++epoch; await refresh(); setForm(await api('settings'));
  sessionStorage.setItem('oml-token', token); notice('Connected locally. Apply Settings saves lighting changes; switching views does not.');
}));
$('controls').addEventListener('submit', run(async () => {
  if(applyingSettings || $('lamp-fields').disabled) return;
  applyingSettings=true; updateLocks();
  try {
  const data = {};
  for (const e of $('controls').elements) if (e.name && visibleEdits().includes(e.name)) {
    if(e.type==='checkbox') data[e.name]=e.checked;
    else {
      const value=Number(e.value);
      if(e.value==='' || !Number.isFinite(value) || (e.min!==undefined && e.min!=='' && value<Number(e.min)) || (e.max!==undefined && e.max!=='' && value>Number(e.max)))
        throw new Error(e.name==='smoothing_ms'?'Choose a fade time between 0 and 30 seconds.':'Check the edited values before applying.');
      data[e.name]=value;
    }
  }
  if(!Object.keys(data).length) { notice('No edited settings to apply in this view.'); return; }
  await change('settings', data);
  for(const name of Object.keys(data)) dirtyFields.delete(name);
  updateOutputs(); notice('Settings applied; the running walk was preserved.');
  } finally { applyingSettings=false; updateLocks(); }
}));
$('reload-settings').addEventListener('click',run(async()=>{
  if(dirtyFields.size && !confirm('Discard unsaved lighting edits and reload the lamp’s saved values?')) return;
  const settings=await api('settings'); dirtyFields.clear(); setForm(settings,false);
  await refresh();
  notice('Current lamp settings loaded. Nothing was changed on the lamp.');
}));
$('restart-walk').addEventListener('click', run(async () => {
  if (!current?.walk || current.session.active || current.calibration.active || restartBusy || dirtyFields.size) return;
  restartBusy=true; $('restart-walk').disabled=true;
  try {
    const now = Date.now().toString(16).padStart(12, '0').slice(-12);
    // A request nonce only; this browser randomness is never an acquisition sample.
    const random = Math.floor(Math.random() * 0x1000000).toString(16).padStart(6, '0');
    const sequence = (++restartRequestCounter).toString(16).padStart(6, '0').slice(-6);
    const request_id = `${current.walk.boot_id}${now}${random}${sequence}`;
    await change('walk/restart', { request_id });
    notice('Walk explicitly restarted at the configured starting hue.');
  } finally {
    restartBusy=false;
    updateLocks();
  }
}));
$('trial').addEventListener('submit', run(async () => {
  const data = lockedStudyRequest ? {...lockedStudyRequest} :
    Object.fromEntries(new FormData($('trial')));
  if (!lockedStudyRequest) data.samples = Number(data.samples);
  const mode=Number($('controls').elements.namedItem('mode').value);
  if (mode===9) {
    if (lockedStudyRequest) {
      if (!data.color_outcome || data.samples!==data.color_outcome.blocks*data.color_outcome.words_per_block)
        throw new Error('The locked study plan does not contain a matching fixed-color protocol.');
    } else {
      const blocks=Number($('color-blocks').value), words=Number($('color-words-per-block').value), total=blocks*words;
      if (!Number.isInteger(blocks) || !Number.isInteger(words) || total<32 || total>4096)
        throw new Error('Fixed color budget must be 32–4096 scheduled attempts.');
      data.samples=total;
      data.color_outcome={schema:'fixed-eight-way-color-v1',blocks,words_per_block:words,
        target_index:Number($('color-target').value),palette_version:'open-mind-lamp-palette-v1',
        mapping:'word-low-3-bits-v1',sidedness:$('color-sidedness').value};
    }
  } else if (data.color_outcome) throw new Error('Fixed color requests require visual mode 9.');
  await change('session/start', data); notice('Recording on the device. You may close this page.');
  if (lockedStudyRequest) {
    localStorage.setItem(`oml-study-slot-used:${lockedStudyRequest.study.study_id}:${lockedStudyRequest.study.allocation_id}`,'consumed');
    lockedStudyRequest = null; $('study-request-file').value = ''; lockAssignmentFields(false);
    $('study-request-state').textContent = 'Assigned request consumed for this session; the attempt remains in the host ledger.';
  }
}));
$('study-request-file').addEventListener('change', run(async () => {
  const file=$('study-request-file').files[0]; if (!file) return;
  if (file.size>16384 || current?.session.active || current?.session.available)
    throw new Error('Request too large or a saved/active trial must be handled first.');
  const request=JSON.parse(await file.text());
  const study=request.study;
  const useKey=study ? `oml-study-slot-used:${study.study_id}:${study.allocation_id}` : '';
  const requestKeys=['client_utc','condition','direction','protocol','samples','study',
    ...(request?.color_outcome ? ['color_outcome'] : [])].sort();
  const studyKeys=['allocation_id','allocation_sha256','plan_sha256','status','study_id'].sort();
  const color=request?.color_outcome;
  const colorKeys=['blocks','mapping','palette_version','schema','sidedness','target_index','words_per_block'].sort();
  if (!request || Object.keys(request).sort().join('|')!==requestKeys.join('|') ||
      !study || Object.keys(study).sort().join('|')!==studyKeys.join('|') ||
      !['control','intention'].includes(request.condition) || !['high','low'].includes(request.direction) ||
      typeof request.protocol!=='string' || !request.protocol.length || request.protocol.length>160 || !Number.isInteger(request.samples) ||
      request.samples<32 || request.samples>4096 || !study ||
      !['locked_pilot','locked_confirmatory'].includes(study.status) ||
      !/^[0-9a-f]{64}$/.test(study.plan_sha256) || !/^[0-9a-f]{64}$/.test(study.allocation_sha256) ||
      !/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(study.study_id) ||
      !/^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$/.test(study.allocation_id) ||
      (color && (Object.keys(color).sort().join('|')!==colorKeys.join('|') ||
        color.schema!=='fixed-eight-way-color-v1' || color.palette_version!=='open-mind-lamp-palette-v1' ||
        color.mapping!=='word-low-3-bits-v1' || !Number.isInteger(color.blocks) ||
        !Number.isInteger(color.words_per_block) || color.blocks<1 || color.words_per_block<1 ||
        color.blocks*color.words_per_block!==request.samples || !Number.isInteger(color.target_index) ||
        color.target_index<0 || color.target_index>7 || !['greater','less','two-sided'].includes(color.sidedness))) ||
      localStorage.getItem(useKey)==='consumed')
    throw new Error('Invalid study request. Generate one with the verified host study CLI.');
  lockedStudyRequest=request;
  for (const name of ['condition','direction','protocol','samples']) {
    const element=$('trial').elements.namedItem(name); element.value=request[name]; element.disabled=true;
  }
  $('study-request-state').textContent=`Locked ${study.status} allocation ${study.allocation_id}${color?' · fixed-color outcome M='+color.blocks+', target='+color.target_index:''}; configure mode 9 for color scoring. Do not change the registered plan.`;
  notice('Locked allocation request loaded. Full plan integrity is checked by the host bundle verifier.');
}));
$('stop').addEventListener('click', run(async () => { await change('session/stop', {}); notice('Trial stopped early and marked user_stopped.'); }));
$('export').addEventListener('click', run(async () => {
  const blob = await api('export'); const url = URL.createObjectURL(blob); const link = document.createElement('a');
  link.href = url; link.download = `open-mind-lamp-${current?.session.id || 'retained-trial'}.ndjson`; document.body.append(link); link.click(); link.remove(); setTimeout(() => URL.revokeObjectURL(url), 10000);
  notice('Trial downloaded. Keep the original file for independent analysis.');
}));
$('clear').addEventListener('click', run(async () => {
  if (!confirm('Permanently delete the saved trial? Download and verify it first.')) return;
  await change('session/clear', {}); notice('Saved trial cleared.');
}));
$('wifi').addEventListener('submit', run(async () => { await change('wifi', Object.fromEntries(new FormData($('wifi')))); $('wifi').reset(); notice('Wi-Fi saved. The private AP remains available.'); }));
$('duo-config').addEventListener('submit', run(async () => {
  const form=new FormData($('duo-config'));
  const payload={role:form.get('role'),peer_mac:form.get('peer_mac'),link_key:form.get('link_key')};
  await change('duo/config',payload);
  $('duo-config').elements.namedItem('link_key').value='';
  notice('Duo role and encrypted peer key saved on this board. Configure the other board with the reciprocal MAC and same key.');
}));
$('duo-unpair').addEventListener('click',run(async()=>{
  await change('duo/unpair',{}); notice('Duo peer removed from this board; the other board must be unpaired separately.');
}));
$('recover').addEventListener('click', run(async () => { await change('wifi/recover', {}); notice('Home Wi-Fi forgotten.'); }));
async function calibrate(action, observed) {
  if (calibrationBusy) return;
  calibrationBusy = true;
  if (current) showCalibration(current.calibration, current);
  try {
    const c = current?.calibration;
    const request = action === 'start' ? {} : { run_id: c.run_id, step: c.step, ...(observed ? { observed } : {}) };
    await change(`calibration/${action}`, request);
    if (action === 'save') { dirtyFields.delete('rgb_order'); setForm(await api('settings')); notice('User-confirmed channel ordering saved. Physical spectral color is not measured.'); }
    else notice('Calibration uses your physical observations; settings remain unchanged until Save.');
  } finally {
    calibrationBusy = false;
    if (current) showCalibration(current.calibration, current);
    updateLocks();
  }
}
$('calibration-start').addEventListener('click', run(() => calibrate('start')));
$('calibration-match').addEventListener('click', run(() => calibrate('observe', current.calibration.expected)));
$('calibration-report').addEventListener('click', run(() => calibrate('observe', $('calibration-seen').value)));
$('calibration-save').addEventListener('click', run(() => calibrate('save')));
$('calibration-cancel').addEventListener('click', run(() => calibrate('cancel')));
$('logout').addEventListener('click', () => { token = ''; ++epoch; connected=false; sessionStorage.removeItem('oml-token'); $('login').hidden = false; current = null; $('orb').style.backgroundColor = 'transparent'; $('simple-orb').style.backgroundColor='transparent'; connection('Disconnected'); updateLocks(); colorAge(); notice('Browser disconnected; lamp continues. Calibration times out if left active.'); });
$('theme').addEventListener('click', () => { document.body.classList.toggle('light'); remember('oml-theme', document.body.classList.contains('light') ? 'light' : 'dark'); });
document.body.classList.toggle('light', preference('oml-theme','dark') === 'light');
$('controls').addEventListener('input', event => { if(event.target.name) dirtyFields.add(event.target.name); updateOutputs(); });
for(const view of ['simple','advanced']) $('view-'+view).addEventListener('click',()=>setInterface(view));
$('lighting-help').addEventListener('click',()=>{
  const show=document.body.classList.toggle('show-lighting-help');
  $('lighting-help').setAttribute('aria-pressed',String(show));
  $('lighting-help').textContent=show?'Hide help':'Help';
  $('lighting-help').setAttribute('aria-label',show?'Hide explanations for lighting controls':'Show explanations for lighting controls');
});
$('fade-seconds').addEventListener('input',()=>{
  $('controls').elements.namedItem('smoothing_ms').value=Math.round(Number($('fade-seconds').value)*1000);
  dirtyFields.add('smoothing_ms'); updateOutputs();
});
// Let vertical touch gestures scroll rather than leave an accidental slider draft.
for(const input of document.querySelectorAll('#controls input[type=range]')) {
  let gesture=null;
  const restore=()=>{
    if(!gesture) return;
    const name=input.id==='fade-seconds'?'smoothing_ms':input.name;
    $('controls').elements.namedItem(name).value=gesture.value;
    if(!gesture.dirty) dirtyFields.delete(name);
    updateOutputs();
  };
  input.addEventListener('pointerdown',event=>{
    if(event.pointerType!=='touch') return;
    const name=input.id==='fade-seconds'?'smoothing_ms':input.name;
    gesture={id:event.pointerId,x:event.clientX,y:event.clientY,value:$('controls').elements.namedItem(name).value,dirty:dirtyFields.has(name),direction:null};
  });
  input.addEventListener('pointermove',event=>{
    if(!gesture || event.pointerId!==gesture.id || gesture.direction) return;
    const dx=Math.abs(event.clientX-gesture.x),dy=Math.abs(event.clientY-gesture.y);
    if(Math.max(dx,dy)>10) gesture.direction=dy>dx?'scroll':'adjust';
  });
  input.addEventListener('pointercancel',()=>{restore();gesture=null;});
  input.addEventListener('pointerup',()=>{if(gesture?.direction==='scroll') restore();gesture=null;});
}
const navigation=[...document.querySelectorAll('.mobile-nav a')];
function selectSection(id) { for(const link of navigation) { if(link.hash==='#'+id) link.setAttribute('aria-current','location');else link.removeAttribute('aria-current'); } }
for(const link of navigation) link.addEventListener('click',()=>selectSection(link.hash.slice(1)));
let navigationFrame=false;
window.addEventListener('scroll',()=>{
  if(navigationFrame || window.innerWidth>=1000) return;
  navigationFrame=true;requestAnimationFrame(()=>{
    let section='home';const boundary=Math.min(160,window.innerHeight/3);
    for(const link of navigation) if($(link.hash.slice(1)).getBoundingClientRect().top<=boundary) section=link.hash.slice(1);
    selectSection(section);navigationFrame=false;
  });
},{passive:true});
for(const button of document.querySelectorAll('[data-open-advanced]')) button.addEventListener('click',()=>setInterface('advanced'));
setInterface(preference('oml-view','simple')); updateLocks();
// Do not restore the bottom bar between pointer-down and click: it can cover
// Stop/Apply after a text field loses focus, swallowing the intended action.
const editingPointers=new Set();
function syncEditing() {
  if(editingPointers.size)return;
  document.body.classList.toggle('editing',!!document.activeElement?.matches('input:not([type=range]):not([type=checkbox]),textarea'));
}
document.addEventListener('pointerdown',event=>editingPointers.add(event.pointerId),true);
for(const name of ['pointerup','pointercancel'])document.addEventListener(name,event=>{
  editingPointers.delete(event.pointerId);setTimeout(syncEditing,0);
},true);
window.addEventListener('blur',()=>{editingPointers.clear();setTimeout(syncEditing,0);});
document.addEventListener('focusin',event=>{
  const editing=event.target.matches('input:not([type=range]):not([type=checkbox]),textarea');
  if(editing) document.body.classList.add('editing');
});
document.addEventListener('focusout',()=>setTimeout(syncEditing,0));
window.visualViewport?.addEventListener('resize',()=>{
  const viewport=window.visualViewport;
  document.body.style.setProperty('--keyboard-space',`${Math.max(0,window.innerHeight-viewport.height)}px`);
  const input=document.activeElement;
  if(document.body.classList.contains('editing')) {
    const bounds=input.getBoundingClientRect(), top=viewport.offsetTop+12, bottom=viewport.offsetTop+viewport.height-12;
    if(bounds.bottom>bottom) window.scrollBy({top:bounds.bottom-bottom,behavior:'auto'});
    else if(bounds.top<top) window.scrollBy({top:bounds.top-top,behavior:'auto'});
  }
});
function updateColorBudget() {
  const blocks=Number($('color-blocks').value), words=Number($('color-words-per-block').value);
  const total=blocks*words;
  $('color-budget').textContent=`Fixed budget: ${total} scheduled attempts (${blocks} × ${words} words)${total>4096?' · exceeds the on-device 4096-word cap':''}; scored choice word is reserved from decorative movement.`;
}
for (const id of ['color-blocks','color-words-per-block']) $(id).addEventListener('input',updateColorBudget);
updateColorBudget();
setInterval(colorAge, 500); // Local age display only; no additional API requests.

// Optional panel: read-only refresh, no cloud or automatic credential creation.
let integrationState=null,integrationDirty=false,integrationPolling=false;
function integrationLocks() {
  const locked=!connected || mutationBusy || firmwareChanged || current?.session?.active || current?.calibration?.active;
  $('integration-fields').disabled=locked || !integrationState;
  for(const id of ['integration-clock','integration-rotate']) $(id).disabled=locked || !integrationState;
  const lightLocked=!connected || mutationBusy || firmwareChanged || (current?.session?.active && !integrationState?.visual_audit);
  for(const id of ['integration-test','integration-cancel']) $(id).disabled=lightLocked || !integrationState?.integration?.enabled;
  for(const button of document.querySelectorAll('#integration-alerts button'))button.disabled=lightLocked || !integrationState?.integration?.enabled;
}
async function refreshIntegration() {
  if(!connected || integrationPolling || (!$('integration-panel').open && !$('ha-guide').open))return;
  integrationPolling=true;
  const requestEpoch=epoch,requestToken=token;
  try {
    const state=await api('integrations');
    if(epoch!==requestEpoch || token!==requestToken || !connected)return;
    if(!state.integration || state.api_version!==1) throw new Error('This firmware does not support the smart-light v1 API.');
    $('ha-status').textContent='Smart-light API v1 is supported. Check Home Assistant availability in its Light card; REST has no permanent connection session.';
    integrationState=state;
    $('integration-state').textContent=`${state.integration.enabled?'Local control enabled':'Local control disabled'} · ${state.clock_valid?'Clock set':'Clock needed'} · ${state.schedule_suppressed?'Quiet hours: light suppressed':'Not suppressed'} · output: ${state.output_layer.layer} · ${state.active_overrides} overrides`;
    let alerts=$('integration-alerts');
    if(!alerts){alerts=document.createElement('ul');alerts.id='integration-alerts';$('integration-state').after(alerts);}
    alerts.replaceChildren(...(state.overrides || []).map(alert=>{
      const row=document.createElement('li');row.textContent=`${alert.pattern} · priority ${alert.priority}${alert.selected?' · selected':''} · `;
      const remaining=document.createElement('span');remaining.dataset.expires=String(performance.now()+alert.remaining_s*1000);
      remaining.textContent=`${Math.ceil(alert.remaining_s)} seconds left `;row.append(remaining);
      if(typeof alert.request_id!=='string' || !/^[0-9a-f]{32}$/.test(alert.request_id))return row;
      const cancel=document.createElement('button');cancel.type='button';cancel.textContent='Cancel this alert';
      cancel.addEventListener('click',run(()=>integrationCommand(true,alert.request_id)));row.append(cancel);return row;
    }));
    if(!integrationDirty) {
      const form=$('integration-form').elements,config=state.integration,q=config.schedule;
      for(const key of ['enabled','allow_persistent'])form.namedItem(key).checked=config[key];
      for(const key of ['allow_alerts','allow_urgent'])form.namedItem(key).checked=q[key];
      form.namedItem('schedule_enabled').checked=q.enabled;
      form.namedItem('days').value=q.days;form.namedItem('timezone').value=q.timezone;
      const time=n=>`${String(Math.floor(n/60)).padStart(2,'0')}:${String(n%60).padStart(2,'0')}`;
      form.namedItem('start').value=time(q.start_minute);form.namedItem('end').value=time(q.end_minute);
    }
  } catch(error) {$('integration-state').textContent=error.message;$('ha-status').textContent=error.message;}
  finally {integrationPolling=false;integrationLocks();}
}
function integrationConfig(rotate=false) {
  const form=$('integration-form').elements,minute=name=>{const [h,m]=form.namedItem(name).value.split(':').map(Number);return h*60+m;};
  return {enabled:form.namedItem('enabled').checked,allow_persistent:form.namedItem('allow_persistent').checked,rotate_credential:rotate,
    schedule:{enabled:form.namedItem('schedule_enabled').checked,start_minute:minute('start'),end_minute:minute('end'),
      days:Number(form.namedItem('days').value),timezone:form.namedItem('timezone').value,
      allow_alerts:form.namedItem('allow_alerts').checked,allow_urgent:form.namedItem('allow_urgent').checked,
      allow_manual:integrationState?.integration?.schedule?.allow_manual || false}};
}
async function saveIntegration(rotate=false) {
  if($('integration-fields').disabled)return;
  const requestEpoch=epoch,requestToken=token;
  const result=await api('integrations',integrationConfig(rotate));
  if(epoch!==requestEpoch || token!==requestToken || !connected)return;
  integrationDirty=false;
  if(result.new_credential)showHAKey(result.new_credential);
  await refreshIntegration();notice('Integration settings saved; random acquisition was not changed.');
}
$('integration-panel').addEventListener('toggle',()=>{if($('integration-panel').open)refreshIntegration();});
$('integration-form').addEventListener('input',()=>{integrationDirty=true;});
$('integration-form').addEventListener('submit',run(()=>saveIntegration()));
$('integration-rotate').addEventListener('click',run(async()=>{if(confirm('Replace the integration credential and save the displayed integration settings? Existing automation must reconnect with the new credential.'))await saveIntegration(true);}));
$('integration-clock').addEventListener('click',run(async()=>{await api('integrations/clock',{utc_seconds:Math.floor(Date.now()/1000)});await refreshIntegration();}));
$('integration-reveal').addEventListener('click',()=>{$('integration-token').type=$('integration-token').type==='password'?'text':'password';});
function forgetIntegrationSecret() {$('integration-token').value='';$('integration-token').type='password';$('integration-secret').hidden=true;haCopied=false;}
$('integration-dismiss').addEventListener('click',forgetIntegrationSecret);
$('logout').addEventListener('click',()=>{forgetIntegrationSecret();integrationState=null;integrationLocks();});
async function integrationCommand(cancel=false,target=null) {
  await refreshIntegration();if(!integrationState)throw new Error('Read integration status first.');
  const bytes=new Uint8Array(16);crypto.getRandomValues(bytes);
  const data={request_id:Array.from(bytes,b=>b.toString(16).padStart(2,'0')).join(''),boot_id:integrationState.boot_id,valid_until_ms:integrationState.monotonic_ms+30000};
  if(cancel && target)data.target_id=target;
  if(!cancel)Object.assign(data,{on:true,hue:240,saturation:1,brightness:.16,transition_s:0,duration_s:5,priority:1,pattern:'solid',bypass_quiet:false});
  await api(cancel?'light/v1/cancel':'light/v1/alert',data);await refreshIntegration();
}
$('integration-test').addEventListener('click',run(()=>integrationCommand()));
$('integration-cancel').addEventListener('click',run(()=>integrationCommand(true)));
setInterval(()=>{
  integrationLocks();
  for(const remaining of document.querySelectorAll('#integration-alerts [data-expires]'))remaining.textContent=`${Math.max(0,Math.ceil((Number(remaining.dataset.expires)-performance.now())/1000))} seconds left `;
  if(current?.smart_home && integrationState && (current.smart_home.active_overrides!==integrationState.active_overrides || current.smart_home.layer!==integrationState.output_layer.layer))refreshIntegration();
},1000);
setInterval(refreshIntegration,15000);

// Guided onboarding is presentation plus explicit owner actions, never an auto-pair.
let haCopied=false,haSetupBusy=false;
function showHAKey(value) {
  if(typeof value!=='string' || !/^[0-9a-f]{64}$/.test(value) || value===token)throw new Error('No valid dedicated connection key was returned. Never copy the admin token into Home Assistant.');
  $('integration-token').value=value;$('integration-token').type='password';$('integration-secret').hidden=false;
  $('ha-copy-status').textContent='New connection key ready. Copy it privately before closing this tab.';
  $('ha-guide').open=true;haCopied=false;updateHASetup();
  $('ha-key-step').scrollIntoView({block:'start'});
}
function updateHASetup() {
  const cfg=integrationState?.integration;
  const locked=!connected || firmwareChanged || mutationBusy || haSetupBusy || current?.session?.active || current?.calibration?.active;
  $('ha-enable').disabled=locked || !cfg || cfg.enabled;
  $('ha-create').disabled=locked || !cfg?.enabled;
  $('ha-create').textContent=cfg?.credential_set?'Replace connection key':'Create connection key';
  $('ha-copy').disabled=locked || !$('integration-token').value;
  for(const id of ['ha-test','ha-cancel'])$(id).disabled=locked || !cfg?.enabled;
  const ip=current?.network?.station_ip;
  const networkText=!connected?'Not connected to the lamp. Connect above first.':
    current?.network?.connected && ip && ip!=='0.0.0.0'?`Lamp LAN address: ${ip}. Home Assistant must reach this address on your local network. ${cfg?.enabled?'Local smart-home control is enabled.':'Local smart-home control is not enabled yet.'}`:
    'No home-network address is available. Connect the lamp to home Wi-Fi in Settings first. Its isolated access point alone may not be reachable from Home Assistant.';
  if($('ha-network').textContent!==networkText)$('ha-network').textContent=networkText;
  const count=Number(!!cfg?.enabled)+Number(haCopied)+['ha-installed','ha-added','ha-tested'].filter(id=>$(id).checked).length;
  $('ha-progress').value=count;
  const progressText=`${count} of 5 steps checked — installation and HA tests are your confirmations`;
  if($('ha-progress-text').textContent!==progressText)$('ha-progress-text').textContent=progressText;
}
async function setupHAKey(rotate) {
  if(haSetupBusy)return;
  haSetupBusy=true;updateHASetup();
  try {
  const requestedEpoch=epoch,requestedToken=token;
  const state=await api('integrations');
  if(epoch!==requestedEpoch || token!==requestedToken || !connected)return;
  if(state.api_version!==1 || !state.integration)throw new Error('This firmware lacks smart-light API v1. Use the matching firmware and integration guide.');
  const cfg=state.integration;
  if(rotate && cfg.credential_set && !confirm('Replace the connection key? Existing HA connections must be updated with the new key.'))return;
  if(!rotate && cfg.enabled){integrationState=state;updateHASetup();return;}
  const result=await api('integrations',{enabled:true,allow_persistent:cfg.allow_persistent,schedule:cfg.schedule,rotate_credential:rotate});
  if(epoch!==requestedEpoch || token!==requestedToken || !connected)return;
  if(!rotate)$('integration-form').elements.namedItem('enabled').checked=true;
  if(result.new_credential)showHAKey(result.new_credential);
  await refreshIntegration();updateHASetup();
  notice('Local lighting control is ready. Copy the dedicated connection key privately; schedule settings were preserved.');
  } finally {haSetupBusy=false;updateHASetup();}
}
$('ha-key-step').append($('integration-secret'));
for(const section of ['settings','smart-home']) {
  const link=document.createElement('a');link.href='#ha-connect';link.className='button-link';link.textContent='Connect to Home Assistant';
  $(section).querySelector('h2').after(link);
}
$('ha-guide').addEventListener('toggle',()=>{if($('ha-guide').open)refreshIntegration().then(updateHASetup);});
$('ha-enable').addEventListener('click',run(()=>setupHAKey(false)));
$('ha-create').addEventListener('click',run(()=>setupHAKey(true)));
$('ha-copy').addEventListener('click',run(async()=>{
  const input=$('integration-token'),value=input.value;
  if(!value)return;
  const requestedEpoch=epoch;
  try {
    if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(value);
    else {input.focus();input.select();if(!document.execCommand('copy'))throw new Error('Manual copy needed');}
    if(epoch!==requestedEpoch || input.value!==value)return;
    haCopied=true;$('ha-copy-status').textContent='Connection key copied. Paste it only into Home Assistant’s Integration credential field.';
  } catch {$('ha-copy-status').textContent='This browser blocks automatic copying on local HTTP. Use Show, select the key, then Copy from the browser menu. Keep it private.';}
  updateHASetup();
}));
for(const id of ['ha-installed','ha-added','ha-tested'])$(id).addEventListener('change',updateHASetup);
$('ha-test').addEventListener('click',run(async()=>{await integrationCommand();$('ha-test-status').textContent='The lamp accepted the local test. Quiet hours may suppress it. Test the HA Light card separately to confirm HA connectivity.';}));
$('ha-cancel').addEventListener('click',run(async()=>{await integrationCommand(true);$('ha-test-status').textContent='Temporary output cancelled. Current ambient lighting resumes, subject to quiet hours.';}));
$('logout').addEventListener('click',()=>{haCopied=false;updateHASetup();});
$('integration-dismiss').addEventListener('click',()=>{haCopied=false;updateHASetup();});
setInterval(updateHASetup,1000);updateHASetup();
(async () => { if (token) { try { await poll(); setForm(await api('settings')); } catch (e) { notice(e.message, true); } } })();
// Single in-flight poll, including on a slow ESP32 or disconnected network.
(async function loop() { await new Promise(resolve => setTimeout(resolve, 1500)); try { await poll(); } catch (e) { notice(`Connection: ${e.message}. Lamp remains standalone.`, true); } loop(); })();
