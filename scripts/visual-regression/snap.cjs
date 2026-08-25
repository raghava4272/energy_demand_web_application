const { chromium } = require('/tmp/pw-snap/node_modules/playwright');
const OUT = '/Users/ananyanarayani/Downloads/energy demand/app/energy-platform';
const fs = require('fs');

(async () => {
  let log = '';
  try {
    const browser = await chromium.launch({
      executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
      headless: true
    });
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();

    log += 'Navigating to app...\n';
    await page.goto('http://localhost:5173', { waitUntil: 'load', timeout: 20000 });
    log += 'Page loaded. Waiting for map...\n';
    await page.waitForTimeout(6000);
    await page.screenshot({ path: `${OUT}/screenshot-initial.png` });
    log += 'Shot 1: initial saved\n';

    // Fill in coordinates
    await page.click('button:has-text("Enter Coords")');
    await page.waitForTimeout(500);
    await page.fill('input[placeholder*="51.5074"]', '51.5074');
    await page.fill('input[placeholder*="-0.1278"]', '-0.1278');
    await page.click('button:has-text("Go to Location")');
    await page.waitForTimeout(3000);
    await page.screenshot({ path: `${OUT}/screenshot-location.png` });
    log += 'Shot 2: location selected saved\n';

    await browser.close();
    fs.writeFileSync(`${OUT}/snap-status.txt`, 'SUCCESS\n' + log);
  } catch(e) {
    fs.writeFileSync(`${OUT}/snap-status.txt`, 'FAILED: ' + e.message + '\n' + log);
  }
})();
