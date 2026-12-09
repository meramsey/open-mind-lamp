// No CDN, telemetry, external fonts, or browser-side RNG driving the lamp.
const $ = id => document.getElementById(id);
let token = sessionStorage.getItem('oml-token') || '';
let current = null;
let pollPromise = null, epoch = 0, calibrationBusy = false, calibrationKey = '';
let colorReceivedAt = 0, colorTransitMs = 0;
let restartRequestCounter = 0;
let restartBusy = false;
let lockedStudyRequest = null;
function lockAssignmentFields(locked) {
  for (const name of ['condition','direction','protocol','samples']) $('trial').elements.namedItem(name).disabled = locked;
}
function notice(message, error = false) {
  $('notice').textContent = message;
  $('notice').classList.toggle('error', error);
}
async function api(path, data) {
  const requestToken = token;
  const response = await fetch(`/api/${path}`, {
    method: data === undefined ? 'GET' : 'POST', cache: 'no-store',
    headers: { Authorization: `Bearer ${requestToken}`, 'Content-Type': 'application/json' },
    ...(data === undefined ? {} : { body: JSON.stringify(data) })
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => ({}));
    if (response.status === 401 && token === requestToken) { token = ''; ++epoch; sessionStorage.removeItem('oml-token'); $('login').hidden = false; }
    throw new Error(detail.error || `Device returned HTTP ${response.status}`);
  }
  return path === 'export' ? response.blob() : response.json();
}
function setForm(settings) {
  for (const [name, value] of Object.entries(settings)) {
    const element = $('controls').elements.namedItem(name);
    if (element) { if (element.type === 'checkbox') element.checked = value; else element.value = value; }
  }
  updateOutputs();
}
function updateOutputs() {
    for (const input of document.querySelectorAll('input[type=range]')) input.nextElementSibling.textContent = input.value;
    $('palette-controls').hidden=![7,8].includes(Number($('controls').elements.namedItem('mode').value));
}
function colorAge() {
  if (!current?.color || !token) { $('color-age').textContent = 'No current color snapshot'; return; }
  const color = current.color;
  const seconds = (color.age_ms + colorTransitMs + performance.now() - colorReceivedAt) / 1000;
  $('color-age').textContent = `${color.valid ? 'Last transmitted command' : 'Output unknown; last successful command retained'} · frame ${color.frame_id} · ~${seconds.toFixed(1)} s ago${seconds > 5 ? ' · STALE' : ''}`;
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
  current = state; colorReceivedAt = performance.now();
  $('login').hidden = true;
  const color = state.color;
  if (!color) throw new Error('Firmware lacks rendered color state; deploy the matching update.');
  const command = color.commanded_rgb;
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
  $('lamp-fields').disabled = s.active || state.calibration.active;
  $('restart-walk').disabled = s.active || state.calibration.active || !state.walk;
  $('trial-fields').disabled = s.active || state.calibration.active || s.available || state.rng_failed || !s.storage_ready;
  const detailsOnly=state.duo?.role==='details_display';
  $('trial-fields').disabled=$('trial-fields').disabled || detailsOnly;
  for (const e of $('duo-config').elements) e.disabled=s.active || state.calibration.active;
  $('duo-unpair').disabled=s.active || state.calibration.active || !state.duo?.paired;
  $('calibration-start').disabled=detailsOnly || s.active || state.rng_failed || !state.led_ok;
  for (const e of $('wifi').elements) e.disabled = s.active || state.calibration.active;
  $('recover').disabled = s.active || state.calibration.active;
  $('stop').disabled = !s.active; $('export').disabled = !s.available || s.active; $('clear').disabled = !s.available || s.active;
  $('network').textContent = `${state.network.ap_ssid} · AP: 192.168.4.1 · LAN: ${state.network.station_ip || 'not connected'} · ${state.network.hostname}.local`;
  const duo=state.duo || {};
  $('duo-state').textContent=`${duo.role || 'disabled'} · device STA MAC: ${duo.device_mac || '—'} · peer: ${duo.peer_mac || '—'} · ${duo.fresh ? 'FRESH' : duo.paired ? 'STALE / DISCONNECTED' : 'UNPAIRED'} · remote ${duo.remote_session_active ? 'trial active' : 'idle'} · epoch ${duo.session_epoch || 0} · received #${duo.sequence_received || 0}${duo.sequence_gap ? ' · SEQUENCE GAP' : ''} · gaps ${duo.gaps_total || 0} · dropped ${duo.discarded_packets || 0} · remote samples ${duo.remote_sample_count || 0} · remote health ones ${duo.remote_health_ones || 0}`;
  showCalibration(state.calibration, state);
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
    }
  })();
  try { await pollPromise; } finally { pollPromise = null; }
}
async function refresh() { if (pollPromise) await pollPromise.catch(() => {}); await poll(); }
async function change(path, data) {
  ++epoch; // Do not apply a status response that predates this mutation.
  await api(path, data); await refresh();
}
function run(action) { return async event => { event?.preventDefault(); try { await action(); } catch (error) { notice(error.message, true); } }; }
$('auth').addEventListener('submit', run(async () => {
  token = $('token').value.trim(); ++epoch; await refresh(); setForm(await api('settings'));
  sessionStorage.setItem('oml-token', token); $('token').value = ''; notice('Connected locally. Changes are saved only when you press Save.');
}));
$('controls').addEventListener('submit', run(async () => {
  const data = {};
  for (const e of $('controls').elements) if (e.name) data[e.name] = e.type === 'checkbox' ? e.checked : Number(e.value);
  await change('settings', data); notice('Settings applied; the running walk was preserved.');
}));
$('restart-walk').addEventListener('click', run(async () => {
  if (!current?.walk || current.session.active || current.calibration.active || restartBusy) return;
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
    $('restart-walk').disabled=!current?.walk || current.session.active || current.calibration.active;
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
    if (action === 'save') { setForm(await api('settings')); notice('User-confirmed channel ordering saved. Physical spectral color is not measured.'); }
    else notice('Calibration uses your physical observations; settings remain unchanged until Save.');
  } finally {
    calibrationBusy = false;
    if (current) showCalibration(current.calibration, current);
  }
}
$('calibration-start').addEventListener('click', run(() => calibrate('start')));
$('calibration-match').addEventListener('click', run(() => calibrate('observe', current.calibration.expected)));
$('calibration-report').addEventListener('click', run(() => calibrate('observe', $('calibration-seen').value)));
$('calibration-save').addEventListener('click', run(() => calibrate('save')));
$('calibration-cancel').addEventListener('click', run(() => calibrate('cancel')));
$('logout').addEventListener('click', () => { token = ''; ++epoch; sessionStorage.removeItem('oml-token'); $('login').hidden = false; current = null; $('orb').style.backgroundColor = 'transparent'; colorAge(); notice('Browser disconnected; lamp continues. Calibration times out if left active.'); });
$('theme').addEventListener('click', () => { document.body.classList.toggle('light'); localStorage.setItem('oml-theme', document.body.classList.contains('light') ? 'light' : 'dark'); });
document.body.classList.toggle('light', localStorage.getItem('oml-theme') === 'light');
$('controls').addEventListener('input', updateOutputs); updateOutputs();
function updateColorBudget() {
  const blocks=Number($('color-blocks').value), words=Number($('color-words-per-block').value);
  const total=blocks*words;
  $('color-budget').textContent=`Fixed budget: ${total} scheduled attempts (${blocks} × ${words} words)${total>4096?' · exceeds the on-device 4096-word cap':''}; scored choice word is reserved from decorative movement.`;
}
for (const id of ['color-blocks','color-words-per-block']) $(id).addEventListener('input',updateColorBudget);
updateColorBudget();
setInterval(colorAge, 500); // Local age display only; no additional API requests.
(async () => { if (token) { try { await poll(); setForm(await api('settings')); } catch (e) { notice(e.message, true); } } })();
// Single in-flight poll, including on a slow ESP32 or disconnected network.
(async function loop() { await new Promise(resolve => setTimeout(resolve, 1500)); try { await poll(); } catch (e) { notice(`Connection: ${e.message}. Lamp remains standalone.`, true); } loop(); })();
