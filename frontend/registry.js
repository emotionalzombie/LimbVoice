export const demoFleet = [17, 23, 42, 56, 68, 75, 81, 94].map(number => ({
  device_id: 'dev-' + number,
  bus_id: String(number).padStart(3, '0'),
  status: [23, 81].includes(number) ? 'offline' : 'online',
}));

// ISO timestamps may omit the fraction or use a different UTC offset.
export function compareInstants(a, b) {
  const millis = Date.parse(a) - Date.parse(b);
  if (millis !== 0) return millis;
  const fraction = value => (value.match(/\.(\d+)/)?.[1] || '').padEnd(6, '0');
  return fraction(a).localeCompare(fraction(b));
}

export async function request(base, path, body, method = body === undefined ? 'GET' : 'POST') {
  let response;
  try {
    response = await fetch(base + path, {
      signal: AbortSignal.timeout(8000),
      cache: 'no-store', method,
      ...(body && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    });
  } catch {
    throw new Error('Сервер не ответил. Проверьте подключение и повторите запрос.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const reason = typeof data.detail === 'string' ? data.detail : data.error?.message;
    throw new Error('HTTP ' + response.status + ' · ' + (reason || 'Проверьте данные запроса.'));
  }
  return data;
}

export function subscribe(base, onSnapshot, onState, onReconnect, onPlayback) {
  const fleet = new Map();
  const removed = new Map();
  let revision = 0;
  let retryDelay = 1200;
  let fallbackRead;

  function apply(device) {
    // PostgreSQL отдаёт микросекунды UTC. Date.parse потерял бы порядок событий внутри миллисекунды.
    const old = fleet.get(device.device_id);
    const deletedAt = removed.get(device.device_id);
    if (device.type === 'device_deleted') {
      if (!deletedAt || compareInstants(device.updated_at, deletedAt) > 0) {
        removed.set(device.device_id, device.updated_at);
      }
      if (old && compareInstants(device.updated_at, old.updated_at) >= 0) {
        fleet.delete(device.device_id);
      }
      return;
    }
    if (deletedAt && compareInstants(device.updated_at, deletedAt) <= 0) return;
    if (!old || compareInstants(device.updated_at, old.updated_at) >= 0) fleet.set(device.device_id, device);
  }

  async function snapshot(buffered = []) {
    const version = ++revision;
    const data = await request(base, '/devices');
    if (version !== revision) return false;
    fleet.clear();
    data.items.forEach(apply);
    buffered.forEach(apply);
    onSnapshot([...fleet.values()]);
    return true;
  }

  function connect() {
    const buffered = [];
    let syncing = true;
    const socket = new WebSocket(base.replace(/^http/, 'ws') + '/ws/dispatcher');
    // HTTP остаётся полезным и когда прокси блокирует или задерживает открытие WebSocket.
    if (!fallbackRead) {
      const reading = snapshot();
      const version = revision;
      fallbackRead = reading.catch(() => {
        if (version === revision) onState('Нет связи с API. Проверьте адрес сервера. Повторяем подключение…');
      }).finally(() => { fallbackRead = null; });
    }
    const handshake = setTimeout(() => {
      if (socket.readyState === WebSocket.CONNECTING) socket.close();
    }, 8500);

    socket.onmessage = ({ data }) => {
      let event;
      try { event = JSON.parse(data); } catch { return; }
      if (event?.type === 'announcement_playback') {
        onPlayback(event);
        return;
      }
      if (!['device_status', 'device_deleted'].includes(event?.type)) return;
      if (syncing) buffered.push(event);
      else {
        apply(event);
        onSnapshot([...fleet.values()]);
      }
    };
    socket.onopen = async () => {
      clearTimeout(handshake);
      try {
        if (!await snapshot(buffered) || socket.readyState !== WebSocket.OPEN) return;
        syncing = false;
        retryDelay = 1200;
        onState('');
        onReconnect();
      } catch { socket.close(); }
    };
    socket.onclose = () => {
      clearTimeout(handshake);
      onState('Поток событий недоступен. Данные могут устареть. Переподключение…');
      setTimeout(connect, retryDelay);
      retryDelay = Math.min(15000, retryDelay * 2);
    };
  }
  connect();
}
