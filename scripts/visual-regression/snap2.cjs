const { chromium } = require('/tmp/pw-snap/node_modules/playwright');
const OUT = '/Users/ananyanarayani/Downloads/energy demand/app/energy-platform';
const fs = require('fs');

(async () => {
  try {
    const browser = await chromium.launch({
      executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      args: [
        '--no-sandbox',
        '--disable-dev-shm-usage',
        '--use-gl=swiftshader',
        '--enable-webgl',
        '--ignore-gpu-blocklist',
        '--disable-software-rasterizer',
      ],
      headless: true
    });
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await ctx.newPage();

    await page.goto('http://localhost:5173', { waitUntil: 'load', timeout: 20000 });
    // Give Mapbox extra time to request and render tiles
    await page.waitForTimeout(10000);
    await page.screenshot({ path: `${OUT}/screenshot-map.png` });
    fs.writeFileSync(`${OUT}/snap2-status.txt`, 'Shot 1 done\n');

    // Switch to Enter Coords, type London coords
    await page.click('button:has-text("Enter Coords")');
    await page.waitForTimeout(400);
    const latInput = await page.$('input[placeholder*="51.5074"]');
    if (latInput) {
      await latInput.fill('51.5074');
      const lngInput = await page.$('input[placeholder*="-0.1278"]');
      if (lngInput) await lngInput.fill('-0.1278');
      await page.click('button:has-text("Go to Location")');
      await page.waitForTimeout(4000);
    }
    await page.screenshot({ path: `${OUT}/screenshot-form.png` });
    fs.appendFileSync(`${OUT}/snap2-status.txt`, 'Shot 2 done\n');

    await browser.close();
    fs.appendFileSync(`${OUT}/snap2-status.txt`, 'SUCCESS\n');
  } catch(e) {
    fs.writeFileSync(`${OUT}/snap2-status.txt`, 'FAILED: ' + e.message + '\n');
  }
})();
