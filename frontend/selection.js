export function setupSelection({ get, selected, isBusy, onBatchChange }) {
  const toggle = get('select-visible');
  const jump = get('jump-editor');
  let visibleIds = [];

  function refresh() {
    const count = visibleIds.filter(id => selected.has(id)).length;
    toggle.checked = count > 0 && count === visibleIds.length;
    toggle.indeterminate = count > 0 && count < visibleIds.length;
    toggle.disabled = !visibleIds.length || isBusy();
    const action = toggle.checked ? 'Снять выбор со всех найденных бортов' : 'Выбрать все найденные борта';
    toggle.title = action;
    toggle.setAttribute('aria-label', action);
    jump.disabled = !selected.size;
  }

  toggle.addEventListener('change', () => {
    if (isBusy()) return;
    for (const id of visibleIds) {
      if (toggle.checked) selected.add(id);
      else selected.delete(id);
    }
    onBatchChange();
  });

  jump.addEventListener('click', () => get('message').focus());

  function update(visibleDevices) {
    visibleIds = visibleDevices.map(device => device.device_id);
    refresh();
  }

  function confirmRecipients(ids, fleet) {
    const container = get('confirm-targets');
    const names = new Map(fleet.map(device => [device.device_id, device.bus_id]));
    const label = document.createElement('strong');
    label.textContent = 'Адресаты (' + ids.length + ')';
    const list = document.createElement('ul');
    for (const id of ids) {
      const row = document.createElement('li');
      const name = names.get(id);
      if (name) row.append('Борт ' + name + ' · ');
      const identifier = document.createElement('code');
      identifier.textContent = id;
      row.append(identifier);
      list.append(row);
    }
    container.replaceChildren(label, list);
  }

  return { update, refresh, confirmRecipients };
}
