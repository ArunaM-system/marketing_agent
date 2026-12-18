/** Smoke test with an isolated loopback server, temporary data and no live credentials. */
import { chromium } from 'playwright';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { strict as assert } from 'node:assert';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const folder = await mkdtemp(join(tmpdir(), 'adople-e2e-'));
const backend = fileURLToPath(new URL('../../backend/', import.meta.url));
const port = Number(process.env.TEST_PORT || 18942);
const url = 'http://127.0.0.1:' + port;
const server = spawn(
  process.env.PYTHON || 'python',
  ['-m', 'uvicorn', 'app.main:app', '--port', String(port), '--host', '127.0.0.1'],
  {
    cwd: backend,
    windowsHide: true,
    stdio: ['ignore', 'ignore', 'pipe'],
    env: { ...process.env, ADOPLE_DB: join(folder, 'run.db'), ANTHROPIC_API_KEY: '', COOKIE_SECURE: 'false' },
  },
);
let browser;
try {
  await new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(Error('Server startup timed out')), 25000);
    server.stderr.on('data', (d) => {
      if (String(d).includes('Uvicorn running')) {
        clearTimeout(t);
        resolve();
      } else if (String(d).includes('ERROR')) console.error(String(d));
    });
    server.once('error', reject);
    server.once('exit', () => {
      clearTimeout(t);
      reject(Error('Server exited'));
    });
  });
  browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } });
  page.setDefaultTimeout(12000);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const button = (name, root = page) => root.getByRole('button', { name, exact: true });
  const click = (name, root) => button(name, root).click();
  const has = (s) => page.getByText(s, { exact: true }).first().waitFor({ state: 'visible' });
  const modal = page.getByRole('dialog');
  const approve = async (label) => {
    await click(label);
    await modal.getByLabel('Reviewer name').fill('Test reviewer');
    await modal.getByRole('checkbox').check();
    await click('Confirm approval', modal);
    await modal.waitFor({ state: 'hidden' });
  };
  await page.goto(url);
  await page.getByLabel('Email address').fill('playwright-owner@example.org');
  await page.getByLabel('Password').fill('PlaywrightPass123');
  await click('Create account');
  await has('Sample run');
  await page.getByRole('textbox', { name: 'New workspace' }).fill('Owner private workspace');
  await click('Create workspace');
  const second = await browser.newContext({ viewport: { width: 1440, height: 960 } });
  const secondPage = await second.newPage();
  await secondPage.goto(url);
  await secondPage.getByLabel('Email address').fill('playwright-member@example.org');
  await secondPage.getByLabel('Password').fill('PlaywrightPass456');
  await secondPage.getByRole('button', { name: 'Create account', exact: true }).click();
  await secondPage.getByText('Sample run', { exact: true }).waitFor({ state: 'visible' });
  assert.equal(await secondPage.getByLabel('Active workspace').locator('option').filter({ hasText: 'Owner private workspace' }).count(), 0);
  await has('Customer insights');
  await has('Marketing strategy and recommendations');
  await has('Sources and evidence');
  await click('Decision-makers');
  await has('Not found yet');
  await page.setViewportSize({ width: 390, height: 844 });
  for (const tab of ['Overview', 'Decision-makers', '30-day plan', 'Drafts']) {
    await click(tab);
    assert(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      tab + ' overflows',
    );
  }
  await page.setViewportSize({ width: 1440, height: 960 });
  await click('New campaign');
  for (const [key, value] of Object.entries({
    company: 'Lakeside Studio',
    website: 'lakeside.example',
    industry: 'Design services',
    market: 'Salem',
  })) {
    await page.locator('input[name="' + key + '"]').fill(value);
  }
  for (const c of ['LinkedIn', 'Google Search', 'SEO', 'WhatsApp', 'Email']) await click(c);
  await click('Run agent');
  await has('Brief only');
  const ownerCampaignId = await page.evaluate(async () => {
    const workspace = await (await fetch('/api/workspace')).json();
    return workspace.runs.find((run) => run.brief.company === 'Lakeside Studio').id;
  });
  await secondPage.reload();
  await secondPage.getByText('Sample run', { exact: true }).waitFor();
  assert.equal(await secondPage.getByText('Lakeside Studio', { exact: true }).count(), 0);
  assert.equal(await secondPage.evaluate(async (id) => (await fetch('/api/runs/' + id)).status, ownerCampaignId), 404);
  await second.close();
  await has('Assumption · validate');
  await click('30-day plan');
  await approve('Review plan');
  await click('Drafts 1');
  await approve('Review draft');
  await click('Edit');
  await page
    .getByLabel('Draft body')
    .fill('Subject: Your design enquiry\n\nHello {{first_name}}, would you like a quote?');
  await click('Save draft');
  await has('Needs review');
  await approve('Review draft');
  await click('Decision-makers');
  await click('Add recipient');
  for (const [name, value] of Object.entries({
    name: 'Test Customer',
    address: 'test@example.org',
    source: 'https://example.org/team',
    consent_date: '2024-12-01',
    proof: 'Test entry',
  })) {
    await modal.locator('[name="' + name + '"]').fill(value);
  }
  for (const input of await modal.getByRole('checkbox').all()) await input.check();
  await click('Save verification');
  await modal.waitFor({ state: 'hidden' });
  await click('Drafts 1');
  await click('Prepare handoff');
  await modal.locator('select').selectOption({ index: 1 });
  await modal.getByLabel('Sender name').fill('Reviewer');
  await modal.getByLabel('Business postal address').fill('100 Example Street');
  await click('Preview message');
  await modal.getByText(/Hello Test,/).waitFor();
  await modal.getByRole('checkbox').check();
  await click('Approve handoff');
  await has('Approved for manual delivery. Nothing has been sent.');
  await click('Close');
  await click('Opt-outs');
  await page.getByLabel('Email address or phone number').fill('TEST@example.org');
  await click('Block destination');
  await has('test@example.org');
  await page.reload();
  await has('Brief only');
  await click('Decision-makers');
  await has('Blocked');
  await click('Export report');
  const [file] = await Promise.all([page.waitForEvent('download'), click('Download report JSON')]);
  assert(file.suggestedFilename().endsWith('.json'));
  const json = JSON.parse(await readFile(await file.path(), 'utf8'));
  assert.equal(json.report.schema_version, 2);
  assert.ok(json.report.research_findings.some((finding) => finding.category === 'customer_pain_point'));
  assert.ok(json.report.marketing_strategy.segment_priorities.length);
  assert.ok(json.report.quality_warnings);
  await click('Export report');
  await page.evaluate(() => { window.__printCalled = false; window.print = () => { window.__printCalled = true; }; });
  await click('Print or save as PDF');
  await page.waitForFunction(() => window.__printCalled === true);
  await page.emulateMedia({ media: 'print' });
  assert(await page.getByText('Customer insights', { exact: true }).isVisible());
  const pdf = await page.pdf({ format: 'A4', printBackground: true });
  assert(pdf.subarray(0, 5).toString() === '%PDF-', 'Print view did not produce a PDF document');
  await page.route('**/api/runs/*', async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const response = await route.fetch();
    const run = await response.json();
    run.report.research_findings.push({
      category: 'company', subject: 'Example source test',
      statement: 'Example company provides industrial design services in Salem.',
      evidence_status: 'sourced_fact', sources: [1], confidence: 'Medium',
    });
    run.sources = [{
      title: 'Company services', url: 'https://example.org/services',
      excerpt: 'Example company provides industrial design services in Salem for regional businesses.',
    }];
    await route.fulfill({ response, json: run });
  });
  await page.reload();
  await page.getByRole('link', { name: '[1]', exact: true }).first().waitFor();
  assert.equal(await page.getByRole('link', { name: '[1]', exact: true }).first().getAttribute('href'), 'https://example.org/services');
  await has('Sourced fact');
  await has('Example company provides industrial design services in Salem for regional businesses.');
  await page.unroute('**/api/runs/*');
  await page.route('**/api/runs/*', async (route) => {
    if (route.request().method() !== 'GET') return route.continue();
    const response = await route.fetch();
    const run = await response.json();
    delete run.report.schema_version;
    delete run.report.research_findings;
    delete run.report.marketing_strategy;
    delete run.report.quality_warnings;
    await route.fulfill({ response, json: run });
  });
  await page.reload();
  await page.getByText('No customer research is available. Legacy reports may not include customer insights.', { exact: true }).waitFor();
  await page.getByText('No strategy synthesis is available in this legacy report.', { exact: true }).waitFor();
  assert.deepEqual(errors, []);
  console.log(
    'Passed: phone layout, sample, local campaign, edit reset, approvals, recipient, handoff, opt-out, persistence and export',
  );
} finally {
  await browser?.close();
  if (server.exitCode === null && server.pid) {
    const exit = once(server, 'exit');
    server.kill();
    await exit;
  }
  await rm(folder, { recursive: true, force: true, maxRetries: 3 });
}
