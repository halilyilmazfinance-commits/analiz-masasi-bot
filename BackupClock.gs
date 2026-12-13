function tickAnalizMasasi() {
  const token = PropertiesService.getScriptProperties().getProperty('GH_DISPATCH');
  if (!token) throw Error('GH_DISPATCH eksik');
  const response = UrlFetchApp.fetch('https://api.github.com/repos/halilyilmazfinance-commits/analiz-masasi-bot/actions/workflows/bot.yml/dispatches', {
    method: 'post', contentType: 'application/json', followRedirects: false,
    headers: {Authorization: 'Bearer ' + token, Accept: 'application/vnd.github+json'},
    payload: JSON.stringify({ref: 'main', inputs: {backup_clock: true}}),
    muteHttpExceptions: true
  });
  if (![200, 204].includes(response.getResponseCode())) throw Error('GitHub HTTP ' + response.getResponseCode());
}

function installAnalizMasasi() {
  tickAnalizMasasi();
  const old = ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'tickAnalizMasasi');
  ScriptApp.newTrigger('tickAnalizMasasi').timeBased().everyMinutes(15).create();
  old.forEach(t => ScriptApp.deleteTrigger(t));
}
