import { compareInstants, demoFleet, request, subscribe } from './registry.js?v=delete-1';
import { setupVisual } from './visual.js';
import { icons } from './icons.js';
import { setupSelection } from './selection.js';

const get = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const demo = params.get('mode') === 'demo';
const base = (params.get('api') || 'http://127.0.0.1:8000/api/v1').replace(/\/+$/, '');
const selected = new Set();
const sampleText = get('message').value;
const audio = get('preview');
const sleep = ms => new Promise(resolve => setTimeout(resolve,ms));
let fleet = [], loaded = false, busy = false, intent, ready = false, heard = false, finished = false;
let voice, speaking = false, audioFailure = false;
const selectionUI = setupSelection({
  get, selected, isBusy: () => busy,
  onBatchChange: () => { reset(); renderRegistry(); },
});
const updateMap = setupVisual(get, () => ({fleet,selected}));
icons();
get('source').textContent = demo ? 'Деморежим' : 'Рабочий API';
get('mode').textContent = demo ? 'Подключиться к API' : 'Открыть деморежим';
const switchUrl = new URL(location.href);
switchUrl.searchParams.set('mode', demo ? 'api' : 'demo');
get('mode').href = switchUrl;
for (let i=0;i<78;i++) {
  const bar = document.createElement('b');
  bar.style.height = (4 + Math.abs(Math.sin(i*1.37)*Math.cos(i*.23))*22) + 'px';
  get('wave').append(bar);
}
function element(tag, value, cls) {
  const el = document.createElement(tag);
  el.textContent = value;
  if (cls) el.className = cls;
  return el;
}
let delivery;

function setBadge(badge, text, tone = 'pending') {
  badge.textContent = text;
  badge.className = 'badge ' + tone;
}

function resultState(parent, label) {
  const part = element('div', '', 'result-state');
  const badge = element('span', '', 'badge pending');
  part.append(element('small', label), badge);
  parent.append(part);
  return badge;
}

function startDelivery(op) {
  if (delivery?.id === op.id && !demo) return delivery;
  const title = element('h3', op.body.text);
  title.tabIndex = -1;
  const summary = element('p', '', 'result-summary');
  summary.setAttribute('role', 'status');
  const attempt = { id: op.id, rows: new Map(), title, summary };
  const names = new Map(fleet.map(d => [d.device_id, d.bus_id]));
  const content = [title, summary];
  for (const id of op.body.device_ids) {
    const line = element('div', '', 'result');
    line.dataset.device = id;
    const recipient = element('div', '', 'recipient');
    recipient.append(element('strong', names.get(id) ?? id, 'bus'), element('small', id, 'id'));
    line.append(recipient);
    const publication = resultState(line, 'Публикация');
    const playback = resultState(line, 'Воспроизведение');
    setBadge(publication, 'Отправляем…');
    setBadge(playback, 'Ожидаем отчёт');
    const button = element('button', 'Повторить', 'link');
    button.type = 'button';
    button.hidden = true;
    button.onclick = () => retryBoard(attempt, id);
    line.append(button);
    attempt.rows.set(id, { publication, playback, button, attemptId: null, requestId: null, report: null });
    content.push(line);
  }
  delivery = attempt;
  get('results').replaceChildren(...content);
  updateSummary(attempt);
  return attempt;
}

function updateSummary(attempt) {
  let played = 0, failed = 0, skipped = 0;
  for (const row of attempt.rows.values()) {
    if (row.report?.status === 'played') played++;
    if (row.report?.status === 'failed') failed++;
    if (row.skipped) skipped++;
  }
  const pieces = ['Воспроизведено ' + played + ' из ' + attempt.rows.size];
  const pending = attempt.rows.size - played - failed - skipped;
  if (pending) pieces.push('Без отчёта ' + pending);
  if (failed) pieces.push('Ошибок ' + failed);
  if (skipped) pieces.push('Пропущено ' + skipped);
  attempt.summary.textContent = (demo ? 'Имитация · ' : '') + pieces.join(' · ');
}

function showPlayback(event) {
  if (event.ann_id !== delivery?.id || !['played', 'failed'].includes(event.status)) return;
  const row = delivery.rows.get(event.device_id);
  if (!row || event.attempt_id < row.attemptId) return;
  if (row.requestId && event.attempt_id <= row.retryFrom) return;
  const previous = row.report;
  if (previous && (previous.attempt_id > event.attempt_id ||
      (previous.attempt_id === event.attempt_id && compareInstants(previous.reported_at, event.reported_at) >= 0))) return;
  if (row.attemptId != null && event.attempt_id > row.attemptId) {
    setBadge(row.publication, 'Нет ответа брокера');
    row.publicationStatus = null;
  }
  row.attemptId = event.attempt_id;
  row.report = event;
  const played = event.status === 'played';
  setBadge(row.playback, played ? 'Воспроизведено' : 'Ошибка воспроизведения', played ? 'success' : 'off');
  row.button.hidden = played;
  updateSummary(delivery);
}

async function restorePlayback(attempt) {
  const data = await request(base, '/announcements/' + encodeURIComponent(attempt.id));
  if (delivery === attempt) {
    for (const item of data.playback) showPlayback({ ...item, ann_id: attempt.id });
  }
  return data;
}

function applyPublication(attempt, item, attemptId) {
  const row = attempt.rows.get(item.device_id);
  if (!row || row.attemptId > attemptId) return;
  row.attemptId = attemptId;
  row.publicationStatus = item.status;
  const published = item.status === 'published';
  setBadge(row.publication, published ? 'Принято брокером' : 'Не подтверждена', published ? 'success' : 'off');
  if (row.report?.attempt_id === attemptId) return;
  setBadge(row.playback, 'Ожидаем отчёт');
  row.button.hidden = published;
}

function recheckAfterWait(attempt, items, attemptId) {
  setTimeout(async () => {
    if (delivery !== attempt) return;
    const pending = items.map(item => attempt.rows.get(item.device_id))
      .filter(row => row?.attemptId === attemptId && !row.report && !row.requestId);
    if (!pending.length) return;
    let reachable = true;
    try { await restorePlayback(attempt); } catch { reachable = false; }
    if (delivery !== attempt) return;
    for (const row of pending) {
      if (row.report || row.attemptId !== attemptId || row.requestId) continue;
      setBadge(row.playback, reachable ? 'Пока нет отчёта' : 'Состояние неизвестно');
      row.button.hidden = false;
    }
  }, 20000);
}

async function retryBoard(attempt, deviceId) {
  const row = attempt.rows.get(deviceId);
  if (delivery !== attempt || row.button.disabled) return;
  if (!row.requestId) {
    row.requestId = crypto.randomUUID();
    row.retryFrom = row.attemptId;
    row.report = null;
  }
  row.button.disabled = true;
  setBadge(row.publication, 'Проверяем попытку…');
  setBadge(row.playback, 'Ожидаем отчёт');
  updateSummary(attempt);
  try {
    const data = await request(base, '/announcements/' + encodeURIComponent(attempt.id) + '/send', {
      device_id: deviceId, request_id: row.requestId,
    });
    if (delivery !== attempt) return;
    row.requestId = null;
    row.button.textContent = 'Повторить';
    applyPublication(attempt, data.items[0], data.attempt_id);
    recheckAfterWait(attempt, data.items, data.attempt_id);
  } catch (error) {
    if (delivery !== attempt) return;
    setBadge(row.publication, 'Результат неизвестен', 'off');
    row.button.textContent = 'Проверить попытку';
    row.button.hidden = row.report?.status === 'played';
    status(error.message);
  } finally {
    row.button.disabled = false;
  }
  restorePlayback(attempt).catch(() => {});
}
function status(message) { get('status').textContent = message; }
function controls() {
  selectionUI.refresh();
  get('prepare').disabled = busy || !selected.size || !get('message').value.trim() || (ready && !audioFailure);
  get('message').readOnly = busy;
  get('send').disabled = !heard || finished || busy || (!demo && !intent?.id);
  get('clear').disabled = busy || !selected.size;
  get('length').textContent = get('message').value.length + ' симв.';
  get('targets').textContent = 'Адресаты · ' + (fleet.filter(d => selected.has(d.device_id)).map(d => d.bus_id).join(', ') || 'не выбраны');
  get('count').textContent = selected.size;
  get('wave').classList.toggle('ready',ready);
  for (const input of get('devices').querySelectorAll('input')) input.disabled = busy;
}
function reset() {
  intent = null;
  ready = heard = finished = audioFailure = false;
  if (speaking) speechSynthesis.cancel();
  speaking = false;
  voice = null;
  audio.pause();
  audio.removeAttribute('src');
  audio.load();
  audio.hidden = get('speak').hidden = true;
  get('audio-state').textContent = 'Ожидание';
  get('prepare').lastElementChild.textContent = 'Подготовить аудио';
  status(selected.size ? 'Проверьте текст и подготовьте аудио.' : 'Выберите адресатов в реестре.');
  controls();
}
function renderRegistry() {
  const table = get('devices'), focused = document.activeElement?.dataset.device;
  const query = get('search').value.trim().toLowerCase(), filter = get('filter').value;
  const visible = fleet.filter(d => (!filter || d.status === filter) && (d.bus_id+' '+d.device_id).toLowerCase().includes(query));
  const rows = visible.map(d => {
    const row = document.createElement('tr'), input = document.createElement('input');
    input.type = 'checkbox';
    input.dataset.device = d.device_id;
    input.checked = selected.has(d.device_id);
    input.disabled = busy;
    input.setAttribute('aria-label', 'Борт ' + d.bus_id + ', ' + d.device_id);
    input.onchange = () => {
      if (input.checked) selected.add(d.device_id); else selected.delete(d.device_id);
      reset();
      updateMap();
    };
    const target = document.createElement('label');
    target.className = 'check-target';
    target.append(input);
    row.insertCell().append(target);
    row.append(element('td',d.bus_id,'bus'),element('td',d.device_id,'id'));
    row.insertCell().append(element('span',d.status === 'online' ? 'На связи' : 'Без связи','badge' + (d.status === 'offline' ? ' off' : '')));
    return row;
  });
  table.replaceChildren(...rows);
  selectionUI.update(visible);
  if (focused) Array.from(table.querySelectorAll('input')).find(input => input.dataset.device === focused)?.focus({preventScroll:true});
  get('empty').hidden = !!visible.length;
  get('empty').textContent = fleet.length ? 'Совпадений нет. Измените поиск или фильтр.' : loaded ? 'В реестре пока нет бортов.' : 'Ожидаем реестр…';
  get('shown').textContent = 'Показано ' + visible.length + ' из ' + fleet.length;
  for (const [id,n] of [['total',fleet.length],['online',fleet.filter(d=>d.status==='online').length],['offline',fleet.filter(d=>d.status==='offline').length]]) get(id).textContent = loaded ? n : '—';
  controls();
  updateMap();
}
const deletingBoards = new Set();
function deleteBoardButton(device) {
  const button = element('button', 'Удалить', 'link delete-board');
  button.type = 'button';
  button.disabled = deletingBoards.has(device.device_id);
  button.setAttribute('aria-label', 'Удалить борт ' + device.bus_id);
  button.onclick = () => removeBoard(device);
  return button;
}

async function removeBoard(device) {
  const id = device.device_id;
  if (demo || deletingBoards.has(id)) return;
  if (!window.confirm('Удалить борт ' + device.bus_id + ' из реестра?')) return;
  deletingBoards.add(id);
  const result = get('register-status');
  result.textContent = 'Удаляем борт…';
  renderFleetManagement();
  try {
    await request(base, '/devices/' + encodeURIComponent(id), undefined, 'DELETE');
    snapshot(fleet.filter(item => item.device_id !== id));
    result.textContent = 'Борт ' + device.bus_id + ' удалён.';
  } catch (error) {
    result.textContent = error.message;
  } finally {
    deletingBoards.delete(id);
    renderFleetManagement();
  }
}

function renderFleetManagement() {
  const rows = fleet.map(device => {
    const row = element('tr', '');
    row.append(
      element('td', device.bus_id, 'bus'),
      element('td', device.device_id, 'id'),
      element('td', device.status === 'online' ? 'На связи' : 'Без связи'),
    );
    const actions = element('td', '');
    actions.append(deleteBoardButton(device));
    row.append(actions);
    return row;
  });
  get('fleet-rows').replaceChildren(...rows);
}

function showFleetManagement(open) {
  get('fleet-panel').hidden = !open;
  get('dispatch-panel').hidden = open;
  get('fleet-tab').setAttribute('aria-pressed', String(open));
  get('dispatch-tab').setAttribute('aria-pressed', String(!open));
}

get('fleet-tab').hidden = demo;
get('manage-registry').hidden = demo;
get('manage-registry').onclick = () => {
  showFleetManagement(true);
  get('fleet-tab').focus();
};
get('dispatch-tab').onclick = () => showFleetManagement(false);
get('fleet-tab').onclick = () => showFleetManagement(true);

get('register-board').onsubmit = async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector('button[type="submit"]');
  if (demo || button.disabled) return;
  const input = get('board-number');
  const number = input.value.trim().padStart(3, '0');
  const result = get('register-status');
  const deviceId = 'showcase-' + number;
  button.disabled = input.readOnly = true;
  result.textContent = 'Регистрируем борт…';
  try {
    const device = await request(base, '/devices', {device_id: deviceId, bus_id: number});
    if (!fleet.some(item => item.device_id === deviceId)) snapshot([...fleet, device]);
    result.textContent = 'Борт ' + number + ' добавлен. Статус обновится после подключения агента.';
    form.reset();
  } catch (error) {
    result.textContent = error.message;
  } finally {
    button.disabled = input.readOnly = false;
  }
};

function snapshot(devices) {
  loaded = true;
  fleet = devices.sort((a,b) => a.bus_id.localeCompare(b.bus_id) || a.device_id.localeCompare(b.device_id));
  let changed = false;
  for (const id of selected) if (!fleet.some(d => d.device_id === id)) { selected.delete(id); changed = true; }
  if (changed) reset();
  renderRegistry();
  renderFleetManagement();
}
get('search').oninput = get('filter').onchange = renderRegistry;
get('clear').onclick = () => { selected.clear(); reset(); renderRegistry(); };
get('message').oninput = reset;

function preview(url) {
  ready = true;
  audioFailure = false;
  if (url) {
    audio.src = url;
    audio.hidden = false;
  } else {
    get('speak').hidden = false;
  }
  get('audio-state').textContent = 'Готово';
  status(demo ? 'Прослушайте объявление до конца.' : 'Аудио готово. Прослушайте его до конца, чтобы перейти к отправке.');
}
function listened() {
  if (!ready) return;
  heard = true;
  get('audio-state').textContent = 'Прослушано';
  status('Предпрослушивание завершено. Проверьте адресатов и нажмите «К подтверждению».');
  controls();
}
audio.onended = listened;
function playbackError() {
  if (!ready) return;
  heard = ready = false;
  audioFailure = true;
  get('audio-state').textContent = 'Ошибка звука';
  status(demo ? 'Не удалось воспроизвести звук. Повторите подготовку или верните исходный демотекст.' :
    'Не удалось открыть серверную запись. Проверьте подключение и повторите подготовку.');
  controls();
}
audio.onerror = playbackError;
get('speak').onclick = () => {
  if (!ready || speaking) return;
  const op = intent;
  const utterance = new SpeechSynthesisUtterance(op.body.text);
  utterance.voice = voice;
  utterance.lang = 'ru-RU';
  utterance.onend = () => { if (intent === op) { speaking = false; listened(); } };
  utterance.onerror = () => { if (intent === op) { speaking = false; playbackError(); } };
  speaking = true;
  speechSynthesis.speak(utterance);
};
async function prepare() {
  if (busy || !selected.size) return;
  busy = true;
  ready = heard = audioFailure = false;
  audio.hidden = get('speak').hidden = true;
  intent ??= { body:{client_request_id:crypto.randomUUID(), text:get('message').value.trim(), device_ids:[...selected].sort()} };
  const op = intent;
  controls();
  get('audio-state').textContent = 'Подготовка';
  status('Готовим аудио…');
  try {
    if (demo) {
      await sleep(550);
      if (op !== intent) return;
      if (op.body.text === sampleText) preview('./central-square.wav');
      else {
        voice = window.speechSynthesis?.getVoices().find(v => v.localService && /^ru\b/i.test(v.lang));
        if (!voice) throw new Error('Для своего текста нужен локальный русский голос. Верните демотекст «'+sampleText+'» или подключите API.');
        preview();
      }
    } else {
      if (!op.id) op.id = (await request(base,'/announcements',op.body)).ann_id;
      for (let i=0; i<24 && intent === op; i++) {
        const data = await request(base,'/announcements/'+encodeURIComponent(op.id));
        if (intent !== op) return;
        if (data.audio_state === 'ready' && data.audio_url) {
          preview(new URL(data.audio_url, base + '/').href);
          return;
        }
        if (data.audio_state === 'failed') {
          intent = null;
          throw new Error('Синтез завершился ошибкой. Начните новую подготовку.');
        }
        if (i === 4) status('Сервер ещё готовит звук. Проверяем состояние…');
        await sleep(1000);
      }
      if (op === intent) throw new Error('Звук ещё готовится. Проверьте состояние повторно.');
    }
  } catch (e) {
    if (intent === op || !intent) {
      get('audio-state').textContent = 'Требует внимания';
      get('prepare').lastElementChild.textContent = op.id && intent ? 'Проверить состояние' : 'Повторить подготовку';
      status(e.message);
    }
  } finally {
    busy = false;
    controls();
  }
}
get('prepare').onclick = prepare;
get('send').onclick = () => {
  if (get('send').disabled) return;
  get('confirm').querySelector('h2').textContent = demo ? 'Подтвердить имитацию?' : 'Отправить объявление?';
  get('confirm-note').textContent = demo
    ? 'Демо-операция выполняется локально.'
    : 'Команда будет опубликована для выбранных бортов.';
  get('confirm-text').textContent = intent.body.text;
  selectionUI.confirmRecipients(intent.body.device_ids, fleet);
  get('confirm').showModal();
};
get('cancel').onclick = () => get('confirm').close();
get('commit').onclick = async () => {
  if (get('send').disabled) return;
  const op = intent;
  const attempt = startDelivery(op);
  get('confirm').close();
  if (demo) {
    for (const device of fleet) {
      const row = attempt.rows.get(device.device_id);
      if (!row) continue;
      row.skipped = device.status !== 'online';
      setBadge(row.publication, row.skipped ? 'Пропущено · демо' : 'Принято · демо', row.skipped ? 'off' : 'success');
      setBadge(row.playback, row.skipped ? 'Без связи · демо' : 'Воспроизведено · демо', row.skipped ? 'off' : 'success');
      row.report = row.skipped ? null : { status: 'played' };
    }
    updateSummary(attempt);
    finished = true;
    status('Имитация завершена.');
    controls();
    attempt.title.focus();
    return;
  }
  busy = true;
  controls();
  status('Публикуем команды…');
  try {
    const data = await request(base, '/announcements/' + encodeURIComponent(op.id) + '/send', undefined, 'POST');
    finished = intent === op;
    for (const item of data.items) applyPublication(attempt, item, data.attempt_id);
    recheckAfterWait(attempt, data.items, data.attempt_id);
    status('Публикация завершена. Отчёты бортов обновляются в результатах.');
  } catch (error) {
    for (const row of attempt.rows.values()) {
      if (!row.publicationStatus) setBadge(row.publication, 'Результат неизвестен', 'off');
    }
    status('Ответ об отправке не получен. Повторное подтверждение проверит ту же попытку. ' + error.message);
  } finally {
    busy = false;
    controls();
  }
  attempt.title.focus();
  restorePlayback(attempt).catch(() => {});
};
renderRegistry();
if (demo) {
  window.speechSynthesis?.getVoices();
  snapshot(demoFleet);
} else {
  const connection = message => { get('connection').textContent = message; get('connection').hidden = !message; };
  connection('Подключение к реестру…');
  try {
    const url = new URL(base);
    if (!['http:','https:'].includes(url.protocol)) throw new Error();
    subscribe(base, snapshot, connection, async () => {
      const op = intent;
      const attempt = delivery;
      let saved;
      if (attempt) {
        try {
          saved = await restorePlayback(attempt);
        } catch {
          connection('Не удалось восстановить отчёты бортов. При следующем подключении проверим снова.');
        }
      }
      if (!op?.id || busy || intent !== op) return;
      if (!ready) { prepare(); return; }
      try {
        const data = saved?.ann_id === op.id ? saved : await request(base, '/announcements/' + encodeURIComponent(op.id));
        if (intent !== op) return;
        if (data.audio_state !== 'ready' || !data.audio_url) {
          audio.pause();
          await prepare();
        }
      } catch (e) {
        if (intent === op) {
          audioFailure = true;
          get('prepare').lastElementChild.textContent = 'Проверить состояние';
          status('Не удалось обновить состояние объявления. ' + e.message);
          controls();
        }
      }
    }, showPlayback);
  } catch { connection('Некорректный адрес API. Проверьте параметр api.'); }
}
