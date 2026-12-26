'use strict';
const native = typeof window.CYTV !== 'undefined';
function editionName() {
  return edition === 'root' ? 'Root' : 'No-root';
}
function resolveLanguage(tag) {
  const parts = String(tag).replace(/_/g, '-').toLowerCase().split('-'),
    base = parts[0];
  if (base === 'zh') {
    if (parts.includes('hant')) return 'zh-Hant';
    if (parts.includes('hans')) return 'zh-Hans';
    return parts.some((part) => ['tw', 'hk', 'mo'].includes(part))
      ? 'zh-Hant'
      : 'zh-Hans';
  }
  return base === 'pt' ? 'pt-BR' : Object.hasOwn(languages, base) ? base : null;
}
const savedLanguage = localStorage.getItem('cytv-language');
let language = Object.hasOwn(languages, savedLanguage)
  ? savedLanguage
  : (navigator.languages || [navigator.language])
      .map(resolveLanguage)
      .find(Boolean) || 'en';
let screen = 'welcome',
  edition = null,
  action = 'install',
  host = '',
  port = '22';
let discoveryId = null,
  discoveryState = 'idle',
  discoveredTVs = [];
let discoverySequence = 0;
let preparationStep = 0,
  editConnection = false;
const draftKey = 'cytv-no-root-preparation';
let selectedConnection = null,
  rootVariant = null;
let inspectionHost = null,
  detected = null,
  report = null;
let auth = 'password',
  keyReady = native ? CYTV.hasKey() : false;
const checks = new Map();
let recoveryEvidence = [];
let recoveryPlan = null,
  failureHelp = null;
let removalConnection = false,
  restartReview = false;
let running = false,
  resultCode = null,
  logs = [],
  lastCaption = null,
  lastError = null,
  stage = 0,
  pendingPrompt = null,
  hadError = false;
const logLimit = 400;
const preview = !native && new URLSearchParams(location.search).has('preview');
const root = document.getElementById('app');
const dialog = document.getElementById('prompt');
const languagePicker = document.getElementById('language-picker');
const t = (key) => words[language][key];
const paths = {
  down: 'm7 10 5 5 5-5',
  close: 'm6 6 12 12M6 18 18 6',
  tv: 'M3 4h18v13H3zM8 21h8M12 17v4',
  check: 'm5 12 4 4L19 6',
  arrow: 'M5 12h14m-6-6 6 6-6 6',
  back: 'm15 5-7 7 7 7',
  shield: 'M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6zM9 12l2 2 4-4',
  root: 'M8 10V6a4 4 0 0 1 8 0v4M5 10h14v11H5zM12 14v3',
  wifi: 'M2 8a16 16 0 0 1 20 0M5 12a11 11 0 0 1 14 0M8.5 15.5a5.5 5.5 0 0 1 7 0M12 19h0',
  key: 'M15 14a6 6 0 1 0-5-5L3 16v5h5v-3h3v-3z',
  file: 'M14 3H5v18h14V8zM14 3v6h5',
  log: 'M5 4h14v16H5zM8 8h8M8 12h8M8 16h4',
  refresh:
    'M20 7v5h-5M4 17v-5h5M6 7a7 7 0 0 1 12-1l2 3M4 15l2 3a7 7 0 0 0 12-1',
  alert: 'M12 8v5M12 17h0M12 3 2 21h20z',
  play: 'm9 6 10 6-10 6z',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  music: 'M9 18V5l11-2v13M9 18c0 4-6 4-6 0s6-4 6 0M20 16c0 4-6 4-6 0s6-4 6 0'
};
const icon = (name) =>
  `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${paths[name] || paths.tv}"/></svg>`;
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[
        c
      ]
  );
const primary = (label, cmd, ico = 'arrow') =>
  `<button class="primary" data-action="${cmd}"${cmd === 'connect' && !edition ? ' disabled' : ''}>${t(label)}${icon(ico)}</button>`;
function header() {
  return `<header class="header"><div class="brand"><img class="brand-symbol" src="brand-symbol.svg" alt="Clean Your TV"></div><div class="header-right"><span class="platform">${t('android')}</span><button class="language" data-action="language" aria-haspopup="dialog" aria-controls="language-picker" aria-label="${t('languageTitle')}: ${languages[language]}">${language.toUpperCase()}${icon('down')}</button></div></header>`;
}
function showLanguages() {
  readForm();
  languagePicker.innerHTML = `<div class="language-heading"><h2 id="language-title">${t('languageTitle')}</h2><button class="language-close" data-action="close-language" aria-label="${t('languageClose')}">${icon('close')}</button></div><div class="language-list" role="radiogroup" aria-labelledby="language-title">${Object.entries(
    languages
  )
    .map(
      ([code, name]) =>
        `<button class="language-option" role="radio" aria-checked="${language === code}" data-action="select-language" data-language="${code}"><span lang="${code}" translate="no">${name}</span><span class="language-code">${code.toUpperCase()}</span>${language === code ? icon('check') : '<span class="language-check"></span>'}</button>`
    )
    .join('')}</div>`;
  languagePicker.showModal();
  languagePicker.querySelector('[aria-checked=true]').focus();
}
function closeLanguages() {
  languagePicker.close();
  document.querySelector('.language')?.focus();
}
function selectLanguage(code) {
  if (!Object.hasOwn(languages, code)) return;
  language = code;
  localStorage.setItem('cytv-language', language);
  render();
  closeLanguages();
}

function operationTitle() {
  return t(
    action === 'recover'
      ? 'recoveryReview'
      : action === 'home-diagnostics'
        ? 'homeDiagnostics'
        : action === 'restore'
          ? 'restore'
          : action === 'uninstall'
            ? 'uninstall'
            : 'statusTool'
  );
}
function step() {
  const installation =
    action === 'install' && !['tools', 'wallpapers'].includes(screen);
  const guided = edition === 'no-root' && selectedConnection !== 'root-ssh';
  const position =
    screen === 'editions' ? 1 : screen === 'preparation' ? 2 : guided ? 3 : 2;
  const total = guided ? 3 : 2;
  const label = installation
    ? t(
        screen === 'editions'
          ? 'choose'
          : screen === 'preparation'
            ? 'prepare'
            : 'reviewConnection'
      )
    : screen === 'wallpapers'
      ? t('wallpapers')
      : screen === 'tools'
        ? t('toolsTitle').replace('<br>', ' ')
        : operationTitle();
  return `<div class="step-header"><button class="back" data-action="back" aria-label="${t('back')}">${icon('back')}</button><span class="step-label">${installation && edition ? position + ' / ' + total + ' · ' : ''}${label}</span>${installation && edition ? `<div class="steps" aria-hidden="true">${Array.from({ length: total }, (_, i) => `<i class="${i < position ? 'current' : ''}"></i>`).join('')}</div>` : ''}</div>`;
}
function tvArt() {
  return `<div class="tv-scene" aria-hidden="true"><div class="tv"><div class="screen"></div><div class="tv-content"><div class="tv-time"><span>Clean Your TV</span><span>20:24</span></div><div><div class="tv-greeting">${t('tvGreeting')}</div><div class="tv-sub">${t('tvSubtitle')}</div></div><div class="dock"><div class="tile">${icon('play')}</div><div class="tile">${icon('tv')}</div><div class="tile">${icon('music')}</div><div class="tile">${icon('grid')}</div><div class="tile">${icon('wifi')}</div></div></div></div><div class="connection-pill">${icon('check')} LG webOS</div></div>`;
}
function validHost(value) {
  return (
    typeof value === 'string' &&
    /^(0|[1-9]\d{0,2})(\.(0|[1-9]\d{0,2})){3}$/.test(value) &&
    value.split('.').every((n) => Number(n) <= 255) &&
    !['0', '127'].includes(value.split('.')[0]) &&
    Number(value.split('.')[0]) < 224
  );
}
function resetDiscovery() {
  discoveryId = null;
  discoveryState = 'idle';
  discoveredTVs = [];
}
function discoveryMessage() {
  const key = {
    scanning: 'scanningTVs',
    empty: 'noTVsFound',
    failed: 'discoveryFailed',
    results: 'chooseTV'
  }[discoveryState];
  return key ? t(key) : '';
}
function discoveryResults() {
  return discoveredTVs
    .map(
      ({ name, host: address }) =>
        `<button class="secondary discovered-tv" data-action="select-tv" data-host="${esc(address)}">${icon('tv')}<span>${esc(name || 'LG webOS')}<small>${esc(address)}</small></span></button>`
    )
    .join('');
}
function discoveryPanel() {
  return `<button class="primary" data-action="discover" aria-disabled="${!!discoveryId || !!inspectionHost}">${icon('wifi')}${t('findTVs')}</button><p class="discovery-status" role="status">${discoveryMessage()}</p><div class="discovery-results">${discoveryResults()}</div>`;
}
function updateDiscovery() {
  const panel = document.getElementById('discovery');
  if (!panel) return;
  panel
    .querySelector('button')
    .setAttribute('aria-disabled', String(!!discoveryId || !!inspectionHost));
  panel.querySelector('.discovery-status').textContent = discoveryMessage();
  panel.querySelector('.discovery-results').innerHTML = discoveryResults();
}
function discover() {
  if (discoveryId || inspectionHost) return;
  discoveryState = 'scanning';
  discoveredTVs = [];
  discoveryId = Date.now().toString(36) + '-' + ++discoverySequence;
  updateDiscovery();
  try {
    if (native) CYTV.discover(discoveryId);
    else
      receiveNative({
        kind: 'discovery',
        requestId: discoveryId,
        devices: [],
        failed: true
      });
  } catch {
    receiveNative({
      kind: 'discovery',
      requestId: discoveryId,
      devices: [],
      failed: true
    });
  }
}
function welcome() {
  const supported = !native || typeof CYTV.discover === 'function';
  const intro = `<section class="intro"><h1>${action === 'install' ? t('hero') : operationTitle()}</h1><p>${t(action === 'install' ? 'subtitle' : 'toolsConnect')}</p></section>`;
  return `${intro}${supported ? `<section id="discovery">${discoveryPanel()}</section>` : action === 'install' ? tvArt() : ''}<form id="welcome-connection" novalidate><label class="field"><span>${t(supported ? 'manualIP' : 'ip')}</span><input id="host" inputmode="decimal" autocomplete="off" spellcheck="false" placeholder="192.168.1.50" value="${esc(host)}" aria-describedby="host-error" aria-invalid="false"><p id="host-error" class="error" hidden></p></label><input id="port" type="hidden" value="${esc(port)}"><p id="port-error" hidden></p><p class="field-help">${t('ipHelp')}</p></form><footer class="bottom"><button class="${supported ? 'secondary' : 'primary setup-tv'}" data-action="inspect" ${inspectionHost ? 'disabled' : ''}>${t(inspectionHost ? 'detecting' : action === 'install' ? 'setupTV' : 'detect')}${icon('wifi')}</button><div class="footnote">${icon('wifi')}${t('networkFoot')}</div>${action === 'install' ? `<div class="home-actions"><button class="secondary" data-action="wallpapers">${icon('grid')}${t('wallpapers')}</button><button class="secondary maintenance-button" data-action="tools">${icon('refresh')}${t('maintenance')}</button></div>` : ''}</footer>`;
}
function editions() {
  return `${step()}<section class="page-intro"><h1>${t(action === 'install' ? 'choose' : 'connectionMethod')}</h1><p>${esc(host)}</p></section><p class="notice" role="status">${t(detected === 'root' ? 'detectedRoot' : detected === 'no-root' ? 'detectedDev' : detected === 'both' ? 'detectedBoth' : 'detectedNone')}</p><p class="notice">${t('editionHelp')}</p><div class="edition-options" role="radiogroup" aria-label="${t(action === 'install' ? 'choose' : 'connectionMethod')}">${['no-root', 'root'].map((e) => `<button class="edition" role="radio" aria-checked="${edition === e}" data-action="edition" data-edition="${e}"><span class="edition-symbol">${icon(e === 'root' ? 'root' : 'shield')}</span><span class="edition-copy"><span class="edition-title">${e === 'root' ? 'Root' : 'No-root'}${detected === e ? ` <span class="connection-match">${t('connectionMatch')}</span>` : ''}</span><p>${t(e === 'root' ? 'rootDesc' : 'noRootDesc')}</p></span><span class="radio-dot" aria-hidden="true"></span></button>`).join('')}</div><footer class="bottom">${primary('editionNext', 'connect')}<div class="footnote">${icon('shield')}${t(action === 'install' ? 'reviewFoot' : 'progressFoot')}</div></footer>`;
}
function guideImage(name) {
  return `<figure class="guide-example"><img src="guide/${name}.png" alt="${esc(t('guideExample'))}"><figcaption>${t('guideNote')}</figcaption></figure>`;
}
const prepSteps = [
  ['Developer Mode', 'devInstall'],
  ['LG Developer', 'devAccount', 'sign-in'],
  ['Dev Mode Status', 'devDesc', 'dev-mode'],
  ['Key Server', 'keyServerDesc', 'key-server']
];
function readDraft() {
  try {
    const draft = JSON.parse(localStorage.getItem(draftKey));
    if (
      validHost(draft?.host) &&
      Number.isInteger(draft.step) &&
      draft.step >= 0 &&
      draft.step <= prepSteps.length &&
      validPort(draft.port)
    )
      return draft;
  } catch {
    /* A missing or unreadable draft starts a fresh guide. */
  }
  return null;
}
function writeDraft(draft) {
  localStorage.setItem(draftKey, JSON.stringify(draft));
}
function validPort(value) {
  return /^\d+$/.test(value) && Number(value) > 0 && Number(value) <= 65535;
}
function enterPreparation(index) {
  preparationStep = index;
  screen = index === prepSteps.length ? 'connection' : 'preparation';
  editConnection = false;
  writeDraft({ host, port, step: index, active: true });
  render();
  document.querySelector('h1')?.focus();
}
function preparation() {
  const [title, body, image] = prepSteps[preparationStep];
  return `${step()}<section class="page-intro preparation"><p class="target">${esc(host)} · No-root</p><p class="prep-count">${preparationStep + 1} / ${prepSteps.length}</p><h1 tabindex="-1">${title}</h1><p>${t(body)}</p>${image ? guideImage(image) : `<div class="prep-store" aria-hidden="true">${icon('tv')}<span>LG Apps</span><strong>Developer Mode</strong></div>`}</section><footer class="bottom">${primary('continue', 'prep-next')}<button class="text-button maintenance-link" data-action="prep-ready">${t('alreadyPrepared')}</button></footer>`;
}
function connectionFields() {
  return `<div class="fields"><label class="field"><span>${t('ip')}</span><input id="host" name="host" inputmode="decimal" autocomplete="off" spellcheck="false" placeholder="192.168.1.50" value="${esc(host)}" ${removalConnection ? 'readonly' : ''} aria-describedby="host-error" aria-invalid="false"><p id="host-error" class="error" hidden></p></label><label class="field port"><span>${t('port')}</span><input id="port" name="port" type="text" inputmode="numeric" value="${esc(port)}" ${removalConnection ? 'readonly' : ''} aria-describedby="port-error"><p id="port-error" class="error" hidden></p></label></div><p class="field-help">${t('ipHelp')}</p>`;
}
function rootCredentials() {
  return `<div class="root-notice">${t('rootNotice')}</div><div class="segment" role="group" aria-label="SSH"><button type="button" data-action="auth" data-auth="password" aria-pressed="${auth === 'password'}">${t('password')}</button><button type="button" data-action="auth" data-auth="key" aria-pressed="${auth === 'key'}">${t('sshKey')}</button></div>${auth === 'key' ? `<button type="button" class="key-button" data-action="import-key">${icon(keyReady ? 'check' : 'file')}<span>${t(keyReady ? 'keyImported' : 'importKey')}</span></button><p class="error" id="key-error" hidden>${t('keyError')}</p><p class="notice">${t('keyPrivate')}</p>` : `<p class="notice">${t('rootHint')}</p>`}`;
}
function connection() {
  const developer = edition === 'no-root' && selectedConnection !== 'root-ssh';
  const summary = `<div class="connection-summary">${icon('tv')}<span><strong>${editionName()}</strong> · <span id="target-endpoint">${esc(host)}:${esc(port)}</span></span></div>`;
  const editor = removalConnection
    ? connectionFields()
    : `<details class="connection-editor" ${editConnection ? 'open' : ''}><summary>${t('changeConnection')}</summary>${connectionFields()}</details>`;
  const guide =
    developer && action === 'install'
      ? `<button type="button" class="text-button" data-action="prep-review">${t('prepare')}</button>`
      : '';
  return `${step()}<section class="page-intro"><h1 tabindex="-1">${action === 'install' ? t('reviewConnection') : operationTitle()}</h1>${summary}</section>${removalConnection ? recoveryDetails() : ''}<form id="connection" novalidate>${editor}${developer ? guide : rootCredentials()}${action === 'install' ? `<p class="notice">${t('pairingHelp')}</p>` : ''}</form><footer class="bottom">${primary(action === 'install' ? 'install' : action === 'restore' ? 'restore' : action === 'uninstall' ? 'uninstall' : 'check', 'start')}<div class="footnote">${icon('shield')}${t(action === 'install' ? 'reviewFoot' : 'progressFoot')}</div></footer>`;
}
function resultText(text) {
  // Log and prompt text may include device output. Link only our exact guide URLs.
  return String(text)
    .split('\n')
    .map((line) => {
      const url = line.trim();
      return /^https:\/\/github\.com\/Razdva122\/clean-your-tv-lg-webos\/blob\/release\/next\/docs\/PRIVACY(?:\.ru)?\.md#[a-z-]+$/.test(
        url
      )
        ? `<a href="${esc(url)}">${esc(t('privacyGuide'))}</a>`
        : esc(line);
    })
    .join('\n');
}
function logLine(entry) {
  return `<span${entry.error ? ' class="error-text"' : ''}>${resultText(entry.text)}</span>`;
}
function logBlock() {
  return `<details class="log"><summary>${icon('log')}${t('log')}</summary><pre id="log-text">${logs.map(logLine).join('\n')}</pre></details>`;
}
function captionText() {
  return (
    lastCaption?.text ||
    t(!logs.length && action === 'install' ? 'prepareService' : 'awaiting')
  );
}
function resetLog() {
  logs = [];
  lastCaption = null;
  lastError = null;
}
function checkRank(e) {
  return (
    { packages: 0, startup: 1, 'home-button': 2 }[e.checkId] ??
    (['fail', 'unknown'].includes(e.status) ? 3 : 4)
  );
}
function checkList() {
  if (!checks.size) return '';
  return `<section class="tv-checks" aria-label="${esc([...checks.values()][0].title || 'TV checks')}"><h3>${esc([...checks.values()][0].title || 'TV checks')}</h3><ul>${[
    ...checks.values()
  ]
    .sort((a, b) => checkRank(a) - checkRank(b))
    .map(
      (e) =>
        `<li data-status="${esc(e.status)}"><span class="check-marker" aria-hidden="true">${{ pass: '✓', fail: '!', unknown: '?', running: '…', pending: '·' }[e.status] || '·'}</span><div><span>${esc(e.label)}</span>${e.detail ? `<p>${esc(e.detail)}</p>` : ''}<span class="check-status">${esc(e.statusText)}</span></div></li>`
    )
    .join('')}</ul></section>`;
}
function isCleanup() {
  return (
    action === 'uninstall' || recoveryPlan?.disposition === 'clean-removal'
  );
}
function restartNeeded() {
  const removal =
    recoveryPlan?.removal &&
    typeof recoveryPlan.removal === 'object' &&
    !Array.isArray(recoveryPlan.removal)
      ? recoveryPlan.removal
      : {};
  return (
    recoveryPlan?.restart_required === true ||
    recoveryPlan?.reason === 'restart-required' ||
    removal.stage === 'restart-required' ||
    removal.reason === 'restart-required'
  );
}
function connectionFailure() {
  if (typeof recoveryPlan?.connection_failure === 'boolean')
    return recoveryPlan.connection_failure;
  return (
    [
      'ssh-unreachable',
      'ssh-access-denied',
      'ssh-refused',
      'ssh-timeout',
      'ssh-protocol',
      'ssh-auth-root',
      'ssh-auth-no-root',
      'ssh-key-file',
      'ssh-identity',
      'developer-key-server',
      'developer-key-unlock',
      'developer-key-response'
    ].includes(failureHelp?.code) ||
    recoveryPlan?.reason === 'connection-interrupted' ||
    recoveryPlan?.removal?.reason === 'connection-interrupted'
  );
}
function restartPresentation() {
  return (
    restartNeeded() &&
    !restartReview &&
    !connectionFailure() &&
    (!recoveryPlan?.removal_action ||
      recoveryPlan.removal_action.condition === 'restart')
  );
}
function removalTitle() {
  if (connectionFailure()) return t('removalConnection');
  if (restartReview) return t('recoveryReview');
  return (
    recoveryPlan.titleText ||
    t(restartPresentation() ? 'restartRemoval' : 'removalPending')
  );
}
function evidenceDetails() {
  if (!recoveryEvidence.length) return '';
  return `<div class="recovery-info" data-recovery-evidence>${recoveryEvidence.map((row) => `<p>${esc(row)}</p>`).join('')}</div>`;
}
function recoveryPanel() {
  return evidenceDetails() + recoveryDetails();
}
function recoveryDetails() {
  if (!recoveryPlan) return '';
  let detail = recoveryPlan.blockerText;
  if (isCleanup()) {
    if (
      [
        'ssh-access-denied',
        'ssh-refused',
        'ssh-timeout',
        'ssh-auth-root',
        'ssh-auth-no-root',
        'ssh-key-file',
        'ssh-identity',
        'developer-key-server',
        'developer-key-unlock',
        'developer-key-response'
      ].includes(failureHelp?.code)
    )
      detail = failureHelp.nextStep;
    else if (connectionFailure()) detail = detail || t('connectionInterrupted');
    else if (restartReview) detail = t('recheckRestart');
    else if (restartPresentation()) detail = t('fullRestart');
    else detail = detail || t('removalUnconfirmed');
  }
  return `<div class="recovery-info">${recoveryPlan.stageText && !restartNeeded() && !connectionFailure() ? `<p>${esc(recoveryPlan.stageText)}</p>` : ''}${detail ? `<p role="status">${esc(detail)}</p>` : ''}${!isCleanup() ? `<p>${esc(recoveryPlan.nextStep)}</p>` : ''}</div>`;
}
function retryThroughRecovery() {
  return (
    recoveryPlan?.removal_action?.action === 'retry-removal' &&
    (action === 'recover' ||
      restartNeeded() ||
      recoveryPlan.reason === 'removal-recheck-required')
  );
}
function removalPrimary() {
  const decision = recoveryPlan?.removal_action?.action;
  if (decision === 'connect-root')
    return primary(
      edition === 'root' ? 'toConnection' : 'connectRoot',
      'connect-root',
      'key'
    );
  if (retryThroughRecovery())
    return primary(
      restartReview ? 'recoveryReview' : 'tryAgain',
      'recover',
      'refresh'
    );
  if (decision === 'retry-removal')
    return primary('tryAgain', 'retry-removal', 'refresh');
  if (decision === 'check')
    return primary('recoveryReview', 'recover', 'refresh');
  return primary('statusTool', 'check-status', 'shield');
}
function canReviewRecovery() {
  return (
    recoveryPlan &&
    recoveryPlan.disposition !== 'no-root-package-check' &&
    ((isCleanup() &&
      (retryThroughRecovery() ||
        recoveryPlan.removal_action?.action === 'check')) ||
      (recoveryPlan.state !== 'complete' &&
        Array.isArray(recoveryPlan.actions) &&
        ((recoveryPlan.state === 'review' &&
          recoveryPlan.actions.includes('check')) ||
          recoveryPlan.actions.includes('continue-removal'))))
  );
}
function recoveryPrimary(recovered) {
  if (recovered) return '';
  if (isCleanup()) return removalPrimary();
  if (canReviewRecovery())
    return primary('recoveryReview', 'recover', 'refresh');
  return primary('statusTool', 'check-status', 'shield');
}
function taskList() {
  if (action !== 'install') return '';
  return `<ol class="task-list">${t('steps')
    .map(
      (label, index) =>
        `<li class="${index < stage ? 'complete' : index === stage ? 'running' : ''}"><span class="task-icon">${index < stage ? icon('check') : index === stage ? '' : index + 1}</span><span>${label}</span></li>`
    )
    .join('')}</ol>`;
}
function operationProgress(title) {
  const name = esc(title.replace('<br>', ' '));
  if (action !== 'install')
    return `<div class="progress-line" role="progressbar" aria-label="${name}"></div>`;
  const count = t('steps').length;
  return `<div class="progress-line stage-meter" role="progressbar" aria-label="${name}" aria-valuemin="1" aria-valuemax="${count}" aria-valuenow="${stage + 1}" aria-valuetext="${stage + 1} / ${count} · ${esc(t('steps')[stage])}">${t(
    'steps'
  )
    .map((_, i) => `<i class="${i <= stage ? 'current' : ''}"></i>`)
    .join('')}</div>`;
}
function progress() {
  const title = t(
    action === 'recover'
      ? 'recoveryReview'
      : action === 'home-diagnostics'
        ? 'homeDiagnostics'
        : action === 'status' || action === 'doctor'
          ? 'statusTitle'
          : action === 'restore'
            ? 'restoreTitle'
            : action === 'uninstall'
              ? 'uninstall'
              : 'progressTitle'
  );
  return `<div class="progress-art" aria-hidden="true">${icon('tv')}<span class="orbit">${icon('wifi')}</span></div><section class="progress-copy center"><h1>${title}</h1><p>${t(action === 'home-diagnostics' ? 'diagnosticProgress' : action === 'install' ? 'progressDesc' : 'maintenanceProgress')}</p><div class="target">${editionName()} <span> / </span> ${esc(host)}</div></section>${operationProgress(title)}<div id="checks">${checkList()}</div><div id="tasks">${taskList()}</div><div id="recovery-details">${recoveryPanel()}</div><p class="live-caption${lastCaption?.error ? ' error-text' : ''}" id="live-caption" role="status" aria-live="polite">${esc(captionText())}</p>${logBlock()}<footer class="bottom"><div class="network-tip">${icon('shield')}<span>${t('progressFoot')}</span></div></footer>`;
}
function resultState() {
  const setup = checks.has('packages');
  const installed =
    checks.get('packages')?.status === 'pass' &&
    checks.get('startup')?.status === 'pass';
  const verified = installed && checks.get('home-button')?.status === 'pass';
  const ok = resultCode === 0 && !hadError;
  const recovered =
    ok &&
    recoveryPlan?.state === 'complete' &&
    !restartNeeded() &&
    (action !== 'uninstall' || recoveryPlan.disposition === 'clean-removal') &&
    (recoveryPlan.disposition !== 'clean-removal' ||
      (recoveryPlan.verified_clean === true && recoveryPlan.removed === true));
  const complete =
    ok &&
    (recoveryPlan ? recovered : action !== 'uninstall' && (!setup || verified));
  const needsReview =
    (!!recoveryPlan && !complete) ||
    (ok && action === 'uninstall' && !complete) ||
    (ok && setup && !verified);
  const cancelled = resultCode === 130;
  const waitingCleanup =
    isCleanup() &&
    !connectionFailure() &&
    (restartNeeded() || recoveryPlan?.waiting === true);
  return {
    setup,
    installed,
    verified,
    ok,
    recovered,
    complete,
    needsReview,
    cancelled,
    waitingCleanup
  };
}
function resultCopy({ setup, verified, ok, recovered, cancelled }) {
  if (recoveryPlan) {
    if (recovered)
      return [esc(recoveryPlan.summary), esc(recoveryPlan.nextStep)];
    if (isCleanup()) return [esc(removalTitle()), esc(t('removalPending'))];
    return [t('recoveryReview'), esc(recoveryPlan.summary)];
  }
  if (ok && setup)
    return [t(verified ? 'homeObserved' : 'tvChecksReview'), t('tvChecksDesc')];
  if (failureHelp) return [esc(failureHelp.title), esc(failureHelp.detail)];
  if (!ok) return [t('failed'), t(cancelled ? 'cancelledDesc' : 'failedDesc')];
  switch (action) {
    case 'install':
      return [t('success'), t('successDesc')];
    case 'home-diagnostics':
      return [t('reportDone'), t('reportDoneDesc')];
    case 'restore':
      return [t('restored'), t('restoredDesc')];
    case 'uninstall':
      return [t('removalPending'), t('removalUnconfirmed')];
    default:
      return [t('statusDone'), t('statusDoneDesc')];
  }
}
function resultActions({ ok, recovered }) {
  const recoveryAction = recoveryPlan ? recoveryPrimary(recovered) : '';
  const canEdit =
    !ok && !recoveryPlan && (!failureHelp || failureHelp.canEditConnection);
  const editFirst =
    canEdit && (failureHelp?.canEditConnection === true || !report);
  const saveReport = report
    ? `<button class="${recoveryAction || editFirst ? 'secondary' : 'primary'}" data-action="save-report">${t('saveReport')}${icon('file')}</button>`
    : '';
  const connection = `<button class="${editFirst ? 'primary' : 'secondary'}" data-action="to-connection">${t('toConnection')}</button>`;
  const done = `<button class="secondary" data-action="home">${t('done')}</button>`;

  if (recoveryPlan) {
    const canReconnect = isCleanup() && !recovered && connectionFailure();
    return `${recoveryAction}${saveReport}${canReconnect ? connection : ''}${done}`;
  }
  if (!ok) {
    return `${editFirst ? connection + saveReport : saveReport + (canEdit ? connection : '')}<button class="text-button maintenance-link" data-action="home">${t('done')}</button>`;
  }
  return report ? saveReport + done : primary('done', 'home', 'check');
}
function result() {
  const state = resultState();
  const { ok, recovered, complete, needsReview, cancelled, waitingCleanup } =
    state;
  const [title, description] = resultCopy(state);
  // Cancellation keeps the current recovery or failure details visible.
  const heading = cancelled ? t('cancelled') : title;
  const installHelp = ok && !recoveryPlan && action === 'install';
  const showObservation =
    !cancelled &&
    (!ok ||
      action === 'doctor' ||
      checks.get('home-button')?.status === 'fail');
  const draft = showObservation ? report?.draft : null;

  return [
    `<div class="result-symbol ${complete ? '' : needsReview ? 'review-symbol' : 'error-symbol'}">${icon(complete ? 'check' : 'alert')}</div>`,
    `<section class="center progress-copy ${!ok && !cancelled && !waitingCleanup ? 'error-result' : ''}"><h1>${heading}</h1><p>${description}</p><div class="target">${editionName()}<span> / </span>${esc(host)}</div></section>`,
    showObservation && report?.observation
      ? `<p class="recovery-info">${esc(report.observation)}</p>`
      : '',
    !ok && !waitingCleanup && lastError
      ? `<p class="error-summary error-text" role="alert">${esc(lastError)}</p>`
      : '',
    checkList(),
    evidenceDetails(),
    recoveryPlan?.stockSurfaceText
      ? `<div class="recovery-info"><p>${esc(recoveryPlan.stockSurfaceText)}</p></div>`
      : '',
    installHelp
      ? `<div class="recovery-info"><h3>${t('recoveryTitle')}</h3><p>${t('recoveryDesc')}</p><div class="gesture"><kbd>Home</kbd> × 3 <span class="muted"> / 2 ${t('seconds')}</span></div></div>`
      : '',
    installHelp && edition === 'no-root'
      ? `<div class="recovery-info"><p>${t('homeHelperHelp')}</p><p>${t('tryHomeHelp')}</p><p>${t('resumeHomeHelp')}</p>${selectedConnection === 'root-ssh' ? '' : `<p>${t('sessionHelp')}</p>`}</div>`
      : '',
    recoveryPlan && !recovered ? recoveryDetails() : '',
    failureHelp && !isCleanup()
      ? `<section class="recovery-info" role="note"><p>${esc(failureHelp.nextStep)}</p></section>`
      : '',
    draft
      ? `<details class="log"><summary>${icon('file')}${esc(draft.title)}</summary><pre>${esc(draft.body)}</pre></details>`
      : '',
    logBlock(),
    installHelp && state.installed
      ? `<a class="github-star" href="https://github.com/Razdva122/clean-your-tv-lg-webos"><span aria-hidden="true">&starf;</span> ${esc(t('githubStar'))}&nbsp;<span aria-hidden="true">&nearr;</span></a>`
      : '',
    `<footer class="bottom">${resultActions(state)}</footer>`
  ].join('');
}
function wallpapers() {
  return `${step()}<section class="page-intro"><h1>${t('wallpapers')}</h1><p>${t('wallpaperInstructions')}</p></section><div class="wallpaper-limit" role="note">${icon('alert')}<p>${t('wallpaperLimit')}</p></div><footer class="bottom"><div class="footnote">${icon('wifi')}${t('networkFoot')}</div></footer>`;
}
function tools() {
  return `${step()}<section class="page-intro"><h1>${t('toolsTitle')}</h1><p>${t('toolsDesc')}</p></section><div class="tools"><button class="tool" data-action="choose-recover">${icon('refresh')}<div><strong>${t('recoveryReview')}</strong><p>${t('recoveryReviewDesc')}</p></div></button><button class="tool" data-action="choose-diagnostics">${icon('log')}<div><strong>${t('homeDiagnostics')}</strong><p>${t('homeDiagnosticsDesc')}</p></div></button><button class="tool" data-action="choose-status">${icon('shield')}<div><strong>${t('statusTool')}</strong><p>${t('statusToolDesc')}</p></div></button><button class="tool" data-action="choose-uninstall">${icon('alert')}<div><strong>${t('uninstall')}</strong><p>${t('uninstallDesc')}</p></div></button><button class="tool" data-action="choose-restore">${icon('refresh')}<div><strong>${t('restore')}</strong><p>${t('restoreToolDesc')}</p></div></button></div><footer class="bottom"><div class="footnote">${icon('key')}${t('keyPrivate')}</div></footer>`;
}
function render() {
  document.documentElement.lang = language;
  root.innerHTML = `<main class="shell">${header()}${preview ? `<div class="preview-banner">${t('preview')}</div>` : ''}${({ welcome, editions, preparation, connection, progress, result, tools, wallpapers }[screen] || welcome)()}</main>`;
  document
    .querySelector('#welcome-connection')
    ?.addEventListener('submit', (e) => {
      e.preventDefault();
      inspectConnection();
    });
  document.querySelector('#connection')?.addEventListener('input', () => {
    if (removalConnection) return;
    const address = document.getElementById('host').value.trim();
    const editedPort = document.getElementById('port').value.trim();
    document.getElementById('target-endpoint').textContent =
      address + ':' + editedPort;
    if (
      action !== 'install' ||
      edition !== 'no-root' ||
      selectedConnection === 'root-ssh' ||
      preparationStep !== prepSteps.length
    )
      return;
    if (!validHost(address) || !validPort(editedPort)) {
      localStorage.removeItem(draftKey);
      return;
    }
    const previous = readDraft();
    const step =
      previous?.host === address
        ? previous.step
        : address === host
          ? preparationStep
          : 0;
    writeDraft({ host: address, port: editedPort, step, active: true });
  });
  document.querySelector('#connection')?.addEventListener('submit', (e) => {
    e.preventDefault();
    start();
  });
}
function readForm() {
  const editor = document.querySelector('.connection-editor');
  if (editor) editConnection = editor.open;
  const input = document.getElementById('host');
  if (input && !removalConnection) {
    if (host !== input.value.trim()) {
      if (screen === 'welcome') edition = null;
      selectedConnection = null;
      rootVariant = null;
    }
    host = input.value.trim();
    port = document.getElementById('port').value.trim();
  }
}
function validate() {
  readForm();
  let valid = true;
  const fields = [
    ['host', validHost(host), 'ipError'],
    ['port', validPort(port), 'portError']
  ];
  for (const [id, ok, key] of fields) {
    document.getElementById(id).setAttribute('aria-invalid', String(!ok));
    const err = document.getElementById(id + '-error');
    err.hidden = ok;
    err.textContent = t(key);
    if (!ok && valid) {
      const editor = document.querySelector('.connection-editor');
      if (editor) editor.open = true;
      document.getElementById(id).focus();
      valid = false;
    }
  }
  if (
    screen === 'connection' &&
    edition === 'root' &&
    auth === 'key' &&
    !keyReady
  ) {
    document.getElementById('key-error').hidden = false;
    valid = false;
  }
  return valid;
}
function inspectConnection() {
  if (inspectionHost || running || !validate()) return;
  selectedConnection = null;
  rootVariant = null;
  edition = null;
  detected = null;
  resetDiscovery();
  inspectionHost = host;
  render();
  if (native) {
    CYTV.inspect(JSON.stringify({ host, port: 22 }));
  } else {
    receiveNative({
      kind: 'inspection',
      host,
      root_ssh: false,
      developer_ssh: false,
      root_port: 22
    });
  }
}
function start(retry = false) {
  if (running || (!retry && !validate())) return;
  if (!native) {
    info(t('previewOnly'));
    return;
  }
  localStorage.removeItem(draftKey);
  preparationStep = 0;
  removalConnection = false;
  running = true;
  recoveryPlan = null;
  recoveryEvidence = [];
  failureHelp = null;
  hadError = false;
  report = null;
  resetLog();
  checks.clear();
  stage = 0;
  resultCode = null;
  screen = 'progress';
  render();
  CYTV.start(
    JSON.stringify({
      host,
      edition,
      port: Number(port),
      action,
      language,
      ...(selectedConnection ? { connection: selectedConnection } : {}),
      ...(rootVariant ? { root_variant: rootVariant } : {}),
      useImportedKey:
        (edition === 'root' || selectedConnection === 'root-ssh') &&
        auth === 'key'
    })
  );
}
function answer(value) {
  if (!pendingPrompt) return;
  const id = pendingPrompt.id;
  pendingPrompt = null;
  dialog.close();
  dialog.innerHTML = '';
  if (native) CYTV.answer(JSON.stringify({ id, value }));
}
function showPrompt(event) {
  dialog.classList.remove('error-state');
  let content = '';
  if (event.kind === 'trust') {
    content = `<div class="dialog-icon">${icon('shield')}</div><h2 id="prompt-title">${t('trustTitle')}</h2><p>${t('trustDesc')}</p><div class="fingerprint">${esc(event.fingerprint)}</div><div class="dialog-actions">${primary('trust', 'trust', 'shield')}<button class="text-button" data-action="cancel-prompt">${t('cancel')}</button></div>`;
  } else if (event.kind === 'secret') {
    const key = event.secretType
      ? event.secretType === 'key'
      : /key|ключ/i.test(event.text) && !/developer/i.test(event.text);
    const isRoot = event.secretType
      ? event.secretType === 'root'
      : /root/i.test(event.text);
    content = `<div class="dialog-icon">${icon('key')}</div><h2 id="prompt-title">${t(key ? 'keySecretTitle' : isRoot ? 'rootSecretTitle' : 'secretTitle')}</h2><p>${t(key ? 'keySecretDesc' : isRoot ? 'rootSecretDesc' : 'secretDesc')}</p>${!key && !isRoot ? guideImage('key-server') : ''}<label class="dialog-label" for="prompt-value">${t(key ? 'keySecretTitle' : isRoot ? 'rootSecretTitle' : 'secretTitle')}</label><input class="prompt-input" id="prompt-value" type="password" autocomplete="off" autocapitalize="off" spellcheck="false"><div class="dialog-actions">${primary('continue', 'secret', 'key')}<button class="text-button" data-action="cancel-prompt">${t('cancel')}</button></div>`;
  } else if (event.kind === 'text') {
    content = `<h2 id="prompt-title">${esc(event.text)}</h2><p id="name-hint">${esc(event.hint)}</p>${event.error ? `<p class="error-summary" id="name-error" role="alert">${esc(event.error)}</p>` : ''}<input class="prompt-input" id="prompt-value" type="text" aria-labelledby="prompt-title" aria-describedby="name-hint${event.error ? ' name-error' : ''}"${event.error ? ' aria-invalid="true"' : ''}><div class="dialog-actions">${primary('continue', 'text-prompt', 'check')}<button class="text-button" data-action="cancel-prompt">${t('cancel')}</button></div>`;
  } else if (Array.isArray(event.options) && event.options.length) {
    content = `<div class="dialog-icon">${icon('log')}</div><h2 id="prompt-title">${t('reviewTitle')}</h2><div class="context" tabindex="0">${resultText(event.context || event.text)}</div><div class="dialog-actions">${event.options.map((option) => `<button class="${option.value === event.defaultChoice ? 'primary' : 'secondary'}" data-action="choice-prompt" data-value="${esc(option.value)}">${esc(option.label)}${option.detail ? `<span>${esc(option.detail)}</span>` : ''}</button>`).join('')}<button class="text-button" data-action="cancel-prompt">${t('cancel')}</button></div>`;
  } else {
    const storageRetry =
      event.reason === 'storage-preflight-failed' &&
      Array.isArray(event.actions) &&
      event.actions.includes('retry-storage-check') &&
      event.confirmLabel;
    const confirm = storageRetry
      ? `<button class="primary" data-action="confirm">${esc(event.confirmLabel)}${icon('refresh')}</button>`
      : primary('continue', 'confirm', 'check');
    content = `<div class="dialog-icon">${icon('log')}</div><h2 id="prompt-title">${t('reviewTitle')}</h2><p>${t('reviewDesc')}</p><div class="context" tabindex="0">${resultText(event.context || event.text)}</div><div class="dialog-actions">${confirm}<button class="text-button" data-action="cancel-prompt">${t('cancel')}</button></div>`;
  }
  dialog.innerHTML = content;
  if (!dialog.open) dialog.showModal();
  setTimeout(
    () =>
      (event.options
        ? Array.from(
            dialog.querySelectorAll('[data-action=choice-prompt]')
          ).find((button) => button.dataset.value === event.defaultChoice)
        : event.defaultNo
          ? dialog.querySelector('[data-action=cancel-prompt]')
          : dialog.querySelector('input,button')
      )?.focus(),
    0
  );
}
function info(message, failed = false) {
  pendingPrompt = null;
  dialog.classList.toggle('error-state', failed);
  dialog.innerHTML = `<div class="dialog-icon">${icon('tv')}</div><h2 id="prompt-title">CYTV</h2><p>${esc(message)}</p><button class="primary" data-action="close-info">OK</button>`;
  if (!dialog.open) dialog.showModal();
}
function appendLog(text, error, fromSnapshot) {
  const entry = { text, error };
  logs.push(entry);
  const evicted = logs.length > logLimit ? logs.shift() : null;
  const previousCaption = lastCaption;
  if (text.trim()) lastCaption = entry;
  else if (evicted === lastCaption) lastCaption = null;
  if (error) lastError = text;
  if (fromSnapshot) return;

  const pre = document.getElementById('log-text');
  if (pre) {
    if (evicted) {
      // The line and its following newline are separate nodes in the pre.
      pre.firstElementChild.nextSibling.remove();
      pre.firstElementChild.remove();
    }
    pre.insertAdjacentHTML(
      'beforeend',
      (pre.firstChild ? '\n' : '') + logLine(entry)
    );
  }
  const live = document.getElementById('live-caption');
  if (live && (lastCaption !== previousCaption || logs.length === 1)) {
    live.textContent = captionText();
    live.classList.toggle('error-text', !!lastCaption?.error);
  }
}
function updatePanel(id, markup) {
  const panel = document.getElementById(id);
  if (panel) panel.innerHTML = markup();
}
function showEditions(event) {
  detected =
    event.root_ssh && event.developer_ssh
      ? 'both'
      : event.root_ssh
        ? 'root'
        : event.developer_ssh
          ? 'no-root'
          : null;
  edition = ['root', 'no-root'].includes(detected) ? detected : null;
  port = edition === 'no-root' ? '9922' : String(event.root_port || 22);
  screen = 'editions';
  render();
}
window.receiveNative = function (event, fromSnapshot = false) {
  if (event.kind === 'discovery') {
    if (!discoveryId || event.requestId !== discoveryId || screen !== 'welcome')
      return;
    discoveryId = null;
    discoveredTVs =
      event.failed || !Array.isArray(event.devices)
        ? []
        : event.devices.filter(
            (device) =>
              validHost(device?.host) && typeof device.name === 'string'
          );
    discoveryState = event.failed
      ? 'failed'
      : discoveredTVs.length
        ? 'results'
        : 'empty';
    updateDiscovery();
  } else if (event.kind === 'inspection-error' || event.kind === 'inspection') {
    if (!inspectionHost || event.host !== inspectionHost) return;
    inspectionHost = null;
    if (screen !== 'welcome') return;
    readForm();
    if (event.host !== host) render();
    else if (event.kind === 'inspection') showEditions(event);
    else {
      render();
      info(t('inspectionError'), true);
    }
  } else if (event.kind === 'started') {
    removalConnection = false;
    restartReview = false;
    running = true;
    recoveryPlan = null;
    recoveryEvidence = [];
    failureHelp = null;
    hadError = false;
    report = null;
    resetLog();
    checks.clear();
    stage = 0;
    screen = 'progress';
    const c = event.config;
    host = c.host;
    edition = c.edition;
    selectedConnection = c.connection || null;
    if (typeof c.useImportedKey === 'boolean')
      auth = c.useImportedKey ? 'key' : 'password';
    rootVariant = c.root_variant || null;
    port = String(c.port || (edition === 'root' ? 22 : 9922));
    action = c.action || 'install';
    if (!fromSnapshot) render();
  } else if (event.kind === 'selected-profile') {
    const p = event.profile;
    if (p.host !== host) return;
    edition = p.edition;
    port = String(p.port);
    selectedConnection = p.connection || null;
    rootVariant = p.root_variant || null;
    checks.clear();
    if (!fromSnapshot) render();
  } else if (event.kind === 'failure-help') {
    failureHelp = event;
    if (!fromSnapshot) updatePanel('recovery-details', recoveryPanel);
  } else if (event.kind === 'recovery-evidence') {
    recoveryEvidence = Array.isArray(event.rows) ? event.rows : [];
    if (!fromSnapshot) updatePanel('recovery-details', recoveryPanel);
  } else if (event.kind === 'recovery-plan') {
    recoveryPlan = event;
    if (event.state === 'complete') recoveryEvidence = [];
    restartReview = fromSnapshot && isCleanup() && restartNeeded();
    if (!fromSnapshot) updatePanel('recovery-details', recoveryPanel);
  } else if (event.kind === 'log') {
    appendLog(String(event.text), false, fromSnapshot);
  } else if (event.kind === 'check') {
    checks.set(event.checkId, event);
    if (!fromSnapshot) updatePanel('checks', checkList);
  } else if (event.kind === 'stage') {
    if (
      !Number.isInteger(event.stage) ||
      event.stage < 0 ||
      event.stage >= t('steps').length
    )
      return;
    stage = Math.max(stage, event.stage);
    if (!fromSnapshot) {
      const meter = document.querySelector('.stage-meter');
      if (meter) meter.outerHTML = operationProgress(t('progressTitle'));
      updatePanel('tasks', taskList);
    }
  } else if (['trust', 'secret', 'text', 'question'].includes(event.kind)) {
    pendingPrompt = event;
    if (!fromSnapshot) showPrompt(event);
  } else if (event.kind === 'answered') {
    if (pendingPrompt?.id === event.id) {
      pendingPrompt = null;
      if (!fromSnapshot) {
        dialog.close();
        dialog.innerHTML = '';
      }
    }
  } else if (event.kind === 'error') {
    if (event.fatal !== false) hadError = true;
    const message = `${t('errorPrefix')}: ${event.text}`;
    appendLog(message, true, fromSnapshot);
  } else if (event.kind === 'finished') {
    running = false;
    resultCode = event.code;
    pendingPrompt = null;
    screen = 'result';
    if (!fromSnapshot) {
      dialog.close();
      dialog.innerHTML = '';
      render();
    }
  } else if (event.kind === 'report-ready') {
    report = event;
    if (!fromSnapshot && screen === 'result') render();
  } else if (event.kind === 'report-saved') {
    info(t('reportSaved'));
  } else if (event.kind === 'report-error') {
    info(t('reportError'), true);
  } else if (event.kind === 'key-imported') {
    keyReady = true;
    render();
  } else if (event.kind === 'key-error') {
    info(t('keyFailed'), true);
  }
};
window.goBack = function () {
  if (languagePicker.open) {
    closeLanguages();
    return;
  }
  if (dialog.open) {
    if (pendingPrompt) answer(null);
    else dialog.close();
    return;
  }
  if (running) return;
  if (removalConnection) {
    removalConnection = false;
    screen = 'result';
    render();
    return;
  }
  readForm();
  const previous = screen;
  if (screen === 'preparation' && preparationStep > 0) {
    enterPreparation(preparationStep - 1);
    return;
  }
  if (
    screen === 'preparation' ||
    (screen === 'connection' &&
      action === 'install' &&
      edition === 'no-root' &&
      !selectedConnection)
  ) {
    const draft = readDraft();
    if (draft) writeDraft({ ...draft, active: false });
  }
  resetDiscovery();
  screen = ['connection', 'preparation'].includes(screen)
    ? 'editions'
    : 'welcome';
  if (screen === 'welcome' && previous !== 'editions') action = 'install';
  render();
};
document.addEventListener('click', (event) => {
  const button = event.target.closest('[data-action]');
  if (!button) return;
  const cmd = button.dataset.action;
  if (cmd === 'language') {
    showLanguages();
  } else if (cmd === 'select-language') {
    selectLanguage(button.dataset.language);
  } else if (cmd === 'close-language') {
    closeLanguages();
  } else if (cmd === 'edition') {
    selectedConnection = null;
    rootVariant = null;
    edition = button.dataset.edition;
    port = edition === 'root' ? '22' : '9922';
    render();
  } else if (cmd === 'discover') {
    discover();
  } else if (cmd === 'select-tv') {
    if (!discoveredTVs.some((device) => device.host === button.dataset.host))
      return;
    document.getElementById('host').value = button.dataset.host;
    inspectConnection();
  } else if (cmd === 'inspect') {
    inspectConnection();
  } else if (cmd === 'connect') {
    editConnection = false;
    if (
      action === 'install' &&
      edition === 'no-root' &&
      selectedConnection !== 'root-ssh'
    ) {
      const draft = readDraft();
      if (draft?.host === host) port = String(draft.port);
      enterPreparation(draft?.host === host ? draft.step : 0);
    } else {
      screen = 'connection';
      render();
    }
  } else if (cmd === 'prep-ready' || cmd === 'prep-next') {
    enterPreparation(
      cmd === 'prep-ready' ? prepSteps.length : preparationStep + 1
    );
  } else if (cmd === 'prep-review') {
    if (validate()) enterPreparation(0);
  } else if (cmd === 'back') {
    goBack();
  } else if (cmd === 'wallpapers') {
    resetDiscovery();
    readForm();
    screen = 'wallpapers';
    render();
  } else if (cmd === 'tools') {
    resetDiscovery();
    readForm();
    screen = 'tools';
    render();
  } else if (
    cmd === 'choose-recover' ||
    cmd === 'choose-status' ||
    cmd === 'choose-restore' ||
    cmd === 'choose-uninstall' ||
    cmd === 'choose-diagnostics'
  ) {
    action =
      cmd === 'choose-uninstall'
        ? 'uninstall'
        : cmd === 'choose-recover'
          ? 'recover'
          : cmd === 'choose-diagnostics'
            ? 'home-diagnostics'
            : cmd === 'choose-status'
              ? 'status'
              : 'restore';
    if (!edition) {
      screen = 'welcome';
      render();
      if (validHost(host)) inspectConnection();
    } else {
      screen = 'connection';
      render();
    }
  } else if (cmd === 'auth') {
    readForm();
    auth = button.dataset.auth;
    render();
  } else if (cmd === 'import-key') {
    readForm();
    if (native) CYTV.importKey();
    else info(t('browserKey'));
  } else if (cmd === 'connect-root') {
    if (edition === 'root') {
      removalConnection = true;
      action = 'recover';
    } else {
      selectedConnection = null;
      rootVariant = null;
      action = 'uninstall';
      edition = 'root';
      port = '22';
    }
    screen = 'connection';
    render();
  } else if (cmd === 'check-status') {
    action = 'status';
    start(true);
  } else if (cmd === 'retry-removal') {
    action = 'uninstall';
    start(true);
  } else if (cmd === 'start') {
    start();
  } else if (cmd === 'trust') {
    answer('yes');
  } else if (cmd === 'choice-prompt') {
    answer(button.dataset.value);
  } else if (cmd === 'confirm') {
    answer('y');
  } else if (cmd === 'secret' || cmd === 'text-prompt') {
    answer(document.getElementById('prompt-value').value);
  } else if (cmd === 'cancel-prompt') {
    answer(null);
  } else if (cmd === 'close-info') {
    dialog.close();
  } else if (cmd === 'to-connection') {
    removalConnection = isCleanup();
    editConnection = !removalConnection;
    if (removalConnection)
      action =
        recoveryPlan?.removal_action?.action === 'retry-removal' &&
        !retryThroughRecovery()
          ? 'uninstall'
          : 'recover';
    screen = 'connection';
    render();
  } else if (cmd === 'save-report') {
    if (native) CYTV.saveReport();
  } else if (cmd === 'home') {
    removalConnection = false;
    action = 'install';
    screen = 'welcome';
    render();
  } else if (cmd === 'recover' || cmd === 'status' || cmd === 'restore') {
    action = cmd;
    if (cmd === 'recover' && canReviewRecovery()) start(true);
    else {
      screen = 'connection';
      render();
    }
  }
});
languagePicker.addEventListener('cancel', (event) => {
  event.preventDefault();
  closeLanguages();
});
languagePicker.addEventListener('keydown', (event) => {
  if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) {
    event.preventDefault();
    const options = [...languagePicker.querySelectorAll('[role=radio]')];
    const current = options.indexOf(document.activeElement);
    const index =
      event.key === 'Home'
        ? 0
        : event.key === 'End'
          ? options.length - 1
          : (current + (event.key === 'ArrowDown' ? 1 : -1) + options.length) %
            options.length;
    options[index].focus();
  }
});
dialog.addEventListener('cancel', (event) => {
  if (pendingPrompt) {
    event.preventDefault();
    answer(null);
  }
});
dialog.addEventListener('keydown', (event) => {
  if (
    event.key === 'Enter' &&
    !event.isComposing &&
    (pendingPrompt?.kind === 'secret' ||
      (pendingPrompt?.kind === 'text' && event.target.id === 'prompt-value'))
  ) {
    event.preventDefault();
    answer(document.getElementById('prompt-value').value);
  }
});
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && isCleanup() && restartNeeded()) {
    restartReview = true;
    if (screen === 'result') render();
  }
});
try {
  const events = native
    ? JSON.parse(CYTV.snapshot()).map((saved) =>
        typeof saved === 'string' ? JSON.parse(saved) : saved
      )
    : [];
  const draft = readDraft();
  if (
    draft?.active === true &&
    (!events.length || events.some((e) => e.kind === 'finished'))
  ) {
    host = draft.host;
    port = String(draft.port);
    edition = 'no-root';
    enterPreparation(draft.step);
  } else {
    for (const event of events) receiveNative(event, true);
    render();
    if (pendingPrompt) showPrompt(pendingPrompt);
  }
} catch {
  render();
  info(t('replayError'), true);
}
if (preview) {
  const mode = new URLSearchParams(location.search).get('preview');
  if (mode === 'editions') {
    host = '192.168.1.50';
    showEditions({ root_ssh: false, developer_ssh: true, root_port: 22 });
  } else if (mode === 'connect' || mode === 'root') {
    edition = mode === 'root' ? 'root' : 'no-root';
    port = edition === 'root' ? '22' : '9922';
    host = '192.168.1.50';
    screen = 'connection';
    render();
  } else if (mode === 'progress') {
    host = '192.168.1.50';
    screen = 'progress';
    stage = 2;
    for (const text of t('steps').slice(0, 3)) appendLog(text, false, true);
    render();
  } else if (mode === 'success') {
    host = '192.168.1.50';
    screen = 'result';
    resultCode = 0;
    render();
  }
}
