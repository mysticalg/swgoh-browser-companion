import {chromium as browserType} from '@playwright/test';

// Desktop checks may use the installed Windows browser. CI uses the pinned
// Playwright Chromium installed by the workflow, with software WebGL.
function launchOptions(options = {}) {
  const result = {...options};
  if (process.platform !== 'win32') {
    if (['chrome', 'msedge'].includes(result.channel)) delete result.channel;
    if (result.executablePath === 'C:/Program Files/Google/Chrome/Application/chrome.exe') delete result.executablePath;
    result.args = (result.args || []).map(arg => arg === '--use-angle=d3d11' ? '--use-angle=swiftshader' : arg);
    result.args = [...new Set([...result.args, '--enable-unsafe-swiftshader', '--disable-dev-shm-usage'])];
  }
  if (process.env.SWGOH_TEST_BROWSER_CHANNEL) {
    delete result.executablePath;
    result.channel = process.env.SWGOH_TEST_BROWSER_CHANNEL;
  }
  if (process.env.SWGOH_TEST_BROWSER_EXECUTABLE) {
    delete result.channel;
    result.executablePath = process.env.SWGOH_TEST_BROWSER_EXECUTABLE;
  }
  return result;
}

export const chromium = {
  launch: options => browserType.launch(launchOptions(options)),
  launchPersistentContext: (directory, options) => browserType.launchPersistentContext(directory, launchOptions(options)),
};
