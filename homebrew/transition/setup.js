'use strict';
// In a mixed installation the source owns consent. Never ask a user to stop
// the previous Helper before the destination is ready.
window.offerTransfer = async function (presence, request, launch, current, ui) {
  const home = 'io.github.razdva122.cytvhome';
  const helper = 'io.github.razdva122.cytvhelper';
  const pair = await Promise.all([presence(home), presence(helper)]);
  if (!current()) return true;
  if (pair.every((v) => v === false)) return false;
  const ru = /^ru/i.test(navigator.language);
  const { message, catalog, button } = ui;
  if (!pair.every((v) => v === true)) {
    message.textContent = ru
      ? 'Проверьте оба прежних приложения CYTV.'
      : 'Check both previous CYTV apps.';
    return true;
  }
  let status;
  try {
    status = await request('status', {}, 'luna://' + helper + '.service/');
  } catch (_) {}
  if (!current()) return true;
  if (
    status &&
    status.state &&
    status.state.enabled === false &&
    status.running === false
  ) {
    let next;
    try {
      next = await request('status', {}, 'luna://click.cytv.helper.service/');
    } catch (_) {}
    if (!current()) return true;
    if (next && next.running === true) return false;
    message.textContent = ru
      ? 'Прежний Helper остановлен. Проверьте состояние Home перед переходом.'
      : 'Previous Helper is stopped. Check Home control before transferring.';
    return true;
  }
  message.textContent = ru
    ? 'Сначала обновите прежние Home и Helper. После копирования подтвердите сопряжение LG.'
    : 'Update the previous Home and Helper first. Approve LG pairing after the copy.';
  catalog.hidden = true;
  button.textContent = ru
    ? 'Перенести настройки и Home'
    : 'Transfer settings and Home';
  button.hidden = false;
  button.onclick = () =>
    launch(home, { cytvTransfer: true }, message.textContent);
  button.focus();
  return true;
};
