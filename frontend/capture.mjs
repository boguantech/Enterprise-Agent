import { chromium } from '@playwright/test';
import { fileURLToPath } from 'url';
import { dirname } from 'path';

const __filename = fileURLToPath(import.meta.url);
const __dirname = dirname(__filename);

(async () => {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await context.newPage();
  page.on('console', msg => console.log('PAGE LOG:', msg.text()));

  console.log("Navigating to login...");
  await page.goto('http://localhost:3000/login');
  await page.waitForLoadState('networkidle');
  await page.waitForTimeout(2000); // Wait for hydration

  // Fill login
  await page.fill('#login-email', 'acceptance-admin@example.com');
  await page.fill('#login-password', 'Acceptance123!');
  await page.click('button[type="submit"]');

  // Wait for login to complete
  console.log("Waiting for login redirect...");
  try {
    await page.waitForURL('**/settings', { timeout: 10000 });
  } catch (e) {
    console.log("Failed to reach settings or timeout");
  }
  
  const urls = [
    { name: 'offers', path: '/content/offers' },
    { name: 'brands', path: '/content/brands' },
    { name: 'reports', path: '/content/reports' },
    { name: 'content', path: '/content' },
    { name: 'topic', path: '/content/topic' },
    { name: 'article', path: '/content/article' },
    { name: 'script', path: '/content/script' },
    { name: 'image', path: '/content/image' }
  ];

  for (const item of urls) {
    console.log(`Capturing ${item.name}...`);
    await page.goto(`http://localhost:3000${item.path}`);
    await page.waitForTimeout(2000); // Give enough time for network/swr to fetch
    await page.screenshot({ path: `${__dirname}/screenshots/${item.name}.png` });
  }

  await browser.close();
  console.log("Done.");
})();
