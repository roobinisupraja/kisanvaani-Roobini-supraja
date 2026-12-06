
import { expect, test } from '@playwright/test';

const sessionCookie = '__Host-kisanvaani_session';
const sessionValue = 'test-session';

const photoId = '37c7554a-6a42-43a7-881c-b2200dcfc153';
const ticketId = '5c0668cb-a0c1-4135-a687-43a9d9416f98';
const answer = {
  answer: 'The soybean price is 4850 Rs/quintal.', language: 'en', outcome: 'answer',
  evidence: [{ source: { path: 'structured/mandi_prices.csv', date: '2026-12-01' },
    facts: { mandi: 'Indore', commodity: 'soybean', modal_price: 4850, unit: 'Rs/quintal' } }],
};
const weather = { outcome: 'answer', language: 'en', answer: 'District forecast.', evidence: [
  { source: { path: 'feeds/weather/indore.json', date: '2026-12-01T21:00:00+05:30' },
    facts: { district: 'Indore', temp_max_c: 29.6, rain_probability_pct: 0, date: '2026-12-02' } },
] };
const photo = { image_id: photoId, quality: { status: 'pass', width: 800, height: 600 }, created_at: '2026-12-04T10:00:00Z' };
const ticket = {
  ticket_id: ticketId, question: 'Can an expert review this?', status: 'ANSWERED',
  created_at: '2026-12-04T10:00:00Z', resolved_at: '2026-12-04T12:00:00Z',
  assigned_expert_id: 'S101', expert_response: 'Please bring the product label.', message: 'Expert response available.',
  history: [{ new_status: 'ANSWERED', occurred_at: '2026-12-04T12:00:00Z' }],
};
const wav = Buffer.alloc(44 + 3200);
wav.write('RIFF'); wav.writeUInt32LE(wav.length - 8, 4); wav.write('WAVEfmt ', 8);
wav.writeUInt32LE(16, 16); wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22);
wav.writeUInt32LE(16000, 24); wav.writeUInt32LE(32000, 28);
wav.writeUInt16LE(2, 32); wav.writeUInt16LE(16, 34); wav.write('data', 36); wav.writeUInt32LE(3200, 40);

async function mockApi(page, opts = {}) {
  const calls = [];
  const current = { ...ticket, ...(opts.ticket || {}) };
  const role = opts.role || 'farmer';
  await page.route('https://fonts.googleapis.com/**', route => route.abort());
  await page.route('**/api/**', async route => {
    const req = route.request();
    const url = new URL(req.url());
    const publicRoute = url.pathname.startsWith('/api/public/');
    const path = url.pathname.replace('/api/public/', '/api/');
    const method = req.method();
    calls.push({ path: url.pathname, method, query: url.searchParams, data: req.postDataBuffer() });
    const send = (json, status = 200, headers = {}) => route.fulfill({ json, status, headers });
    const headers = await req.allHeaders();
    const cookie = headers.cookie?.split('; ').find(item => item.startsWith(sessionCookie + '='))?.split('=')[1];
    const cookieAttributes = '; Path=/; Secure; HttpOnly; SameSite=Lax';
    const profile = { subject: role === 'farmer' ? 'F0001' : 'S101', name: 'Test Account', role, district: 'Indore', language: 'en' };
    if (path === '/api/session' && method === 'POST') {
      if (headers.authorization !== 'Bearer ' + sessionValue) return send({ detail: 'Valid bearer token required' }, 401);
      return send(profile, 200, { 'Set-Cookie': sessionCookie + '=' + sessionValue + cookieAttributes });
    }
    if (path === '/api/session' && method === 'DELETE') {
      expect(headers['x-kisanvaani-session']).toBe('1');
      return route.fulfill({ status: 204, headers: { 'Set-Cookie': sessionCookie + '=; Max-Age=0' + cookieAttributes } });
    }
    if (path === '/api/session' && opts.sessionUnavailable && calls.length === 1) return send({ detail: 'Profile data is unavailable' }, 503);
    if (cookie === 'expired' || cookie === 'invalid') {
      return send({ detail: { code: 'session_' + cookie, message: 'Your session is ' + cookie + '. Sign in again.' } }, 401,
        { 'Set-Cookie': sessionCookie + '=; Max-Age=0' + cookieAttributes });
    }
    if (!publicRoute && cookie !== sessionValue) return send({ detail: 'Valid bearer token required' }, 401);
    expect(headers.authorization).toBeUndefined();
    if (method === 'POST') expect(headers['x-kisanvaani-session']).toBe('1');
    if (path === '/api/session') return send(profile);
    if (opts.expired && path === '/api/assistant' && req.postDataJSON().text === 'Check the price') {
      return send({ detail: 'Token expired' }, 401);
    }
    if (path === '/api/dashboard') return send({ weather, market: [answer], schemes: [] });
    if (path === '/api/escalations') return send([current]);
    if (path === '/api/escalations/' + ticketId) return send(current);
    if (path === '/api/escalations/' + ticketId + '/respond') {
      Object.assign(current, { expert_response: req.postDataJSON().response, status: 'ANSWERED' });
      return send(current);
    }
    if (path === '/api/images' && method === 'POST') return send(photo, 201);
    if (path === '/api/images') return send([photo]);
    if (opts.forbiddenPhoto && path.startsWith('/api/images/' + photoId)) return send({ detail: 'Image not found.' }, 404);
    if (path === '/api/images/' + photoId) return send(photo);
    if (path === '/api/images/' + photoId + '/analyses') return send([{ image_id: photoId, analysis_id: 'a1',
      assistant: answer, created_at: photo.created_at }]);
    if (path === '/api/images/' + photoId + '/analyze') return send({ assistant: answer });
    if (path === '/api/assistant') {
      const question = req.postDataJSON();
      return send(opts.assistantAnswers?.[question.text] ?? { ...answer, language: question.language });
    }
    if (path === '/api/voice/ask') return opts.voiceDown
      ? send({ detail: { message: 'Voice provider credentials are unavailable.' } }, 503)
      : send({ speech: { transcript: 'Soybean price' }, assistant: answer, audio_status: 'ready',
        audio: { media_type: 'audio/wav', encoding: 'base64', data: wav.toString('base64') } });
    return send({ detail: 'Not found' }, 404);
  });
  return calls;
}

async function login(page, route = '/support') {
  await page.goto(route);
  await page.getByLabel('Session token').fill('test-session');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.locator('summary').filter({ hasText: 'Profile' })).toBeVisible();
}

test('protected routes, sign-in, dashboard data and logout', async ({ page }) => {
  const calls = await mockApi(page);
  await page.goto('/support');
  await expect(page.getByRole('heading', {name:'Sign in'})).toBeVisible();
  expect(calls.map(({ path, method }) => [method, path])).toEqual([['GET', '/api/session']]);
  await page.getByLabel('Session token').fill('bad-session');
  await page.getByRole('button', {name:'Sign in'}).click();
  await expect(page.getByRole('alert').filter({hasText:'Valid bearer token required'})).toBeVisible();
  await page.getByLabel('Session token').fill('test-session');
  await page.getByRole('button', {name:'Sign in'}).click();
  await expect(page.getByRole('heading', {name:'Welcome', exact:true})).toBeVisible();
  await expect(page.locator('.topbar-name')).toContainText('Test Account');
  await expect(page.getByText('29.6 °C')).toBeVisible();
  await expect(page.getByText('4850', {exact:true})).toBeVisible();
  await expect(page.getByText(/indore.json/)).toBeVisible();
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
  expect(await page.evaluate(() => document.cookie)).not.toContain(sessionCookie);
  expect((await page.context().cookies()).find(cookie => cookie.name === sessionCookie)).toMatchObject({
    httpOnly: true, secure: true, sameSite: 'Lax',
  });

  await page.locator('summary').filter({ hasText: 'Profile' }).click();
  await expect(page.getByRole('link', { name: 'Profile' })).toBeVisible();
  await page.getByRole('button', {name:'Sign out'}).click();

  await expect(page.getByRole('heading', {name:'Welcome'})).toBeVisible();
  await expect(page.getByText('Test Account')).toHaveCount(0);
  await expect(page.getByRole('button', {name:'Sign out'})).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Welcome' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toHaveCount(0);
});

async function seedSession(page, value) {
  await page.route('**/__test-session', route => route.fulfill({
    status: 204,
    headers: { 'Set-Cookie': sessionCookie + '=' + value + '; Path=/; Secure; HttpOnly; SameSite=Lax' },
  }), { times: 1 });
  await page.evaluate(() => fetch('/__test-session', { method: 'POST' }));
  expect((await page.context().cookies()).find(cookie => cookie.name === sessionCookie)?.value).toBe(value);
}

test('restores a farmer session on startup and refresh, with one check per load', async ({ page }) => {
  const calls = await mockApi(page);
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Welcome' })).toBeVisible();
  await expect.poll(() => calls.filter(call => call.path === '/api/session').length).toBe(1);
  calls.length = 0;
  await seedSession(page, sessionValue);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Welcome' })).toBeVisible();
  expect(calls.filter(call => call.path === '/api/session')).toHaveLength(1);
  await page.getByRole('link', { name: 'Assistant', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Assistant' })).toBeVisible();
  expect(calls.filter(call => call.path === '/api/session')).toHaveLength(1);
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Assistant' })).toBeVisible();
  expect(calls.filter(call => call.path === '/api/session')).toHaveLength(2);
});

test('restores a cooperative expert session in the scoped queue', async ({ page }) => {
  await mockApi(page, { role: 'expert' });
  await page.goto('/support');
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  await seedSession(page, sessionValue);
  await page.reload();
  await expect(page).toHaveURL(/\/support$/);
  await expect(page.getByRole('heading', { name: 'Expert support' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Crop photo' })).toHaveCount(0);
});

for (const state of ['expired', 'invalid']) {
  test('rejects an ' + state + ' browser session on protected routes', async ({ page }) => {
    const calls = await mockApi(page);
    await page.goto('/support');
    await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
    await seedSession(page, state);
    calls.length = 0;
    await page.goto('/support');
    await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
    await expect(page.getByRole('status')).toContainText(state);
    expect(calls.map(call => call.path)).toEqual(['/api/session']);
    expect((await page.context().cookies()).find(cookie => cookie.name === sessionCookie)).toBeUndefined();
  });
}

test('session check failure can be retried without losing the browser cookie', async ({ page }) => {
  await mockApi(page, { sessionUnavailable: true });
  await page.goto('/support');
  await expect(page.getByRole('alert').filter({ hasText: 'could not check' })).toBeVisible();
  await seedSession(page, sessionValue);
  await page.getByRole('button', { name: 'Retry session check' }).click();
  await expect(page.getByRole('heading', { name: 'Expert support' })).toBeVisible();
});

test('fresh browser opens all public farmer pages and uses only guest APIs', async ({ page }) => {
  const calls = await mockApi(page);
  expect(await page.context().cookies()).toEqual([]);
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Welcome' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toHaveCount(0);
  expect(await page.evaluate(() => localStorage.length + sessionStorage.length)).toBe(0);
  const nav = page.getByRole('navigation', { name: 'Main navigation' });
  for (const name of ['Market prices', 'Weather', 'Schemes', 'Crop photo', 'Assistant']) {
    await nav.getByRole('link', { name, exact: true }).click();
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  }
  await page.getByLabel('Your question').fill('What is the soybean price?');
  await page.getByRole('button', { name: 'Send question' }).click();
  await expect(page.getByRole('heading', { name: 'What is the soybean price?' })).toBeVisible();
  expect(calls.some(call => call.path === '/api/public/assistant')).toBe(true);
  expect(calls.every(call => call.path === '/api/session' || call.path.startsWith('/api/public/'))).toBe(true);
  await nav.getByRole('link', { name: 'Expert support' }).click();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  expect(calls.some(call => call.path === '/api/escalations')).toBe(false);
});

test('assistant history, selected language and image-linked follow-up', async ({ page }) => {
  const calls = await mockApi(page);
  await login(page);
  await page.getByRole('navigation').getByRole('link', {name:'Assistant'}).click();
  await page.getByLabel('Your question').fill('What is the soybean price?');
  await page.getByRole('button', {name:'Send question'}).click();
  await expect(page.getByRole('heading', {name:'What is the soybean price?'})).toBeVisible();
  await expect(page.getByText('mandi_prices.csv', { exact: true })).toBeVisible();
  await page.getByLabel('Assistant answer language', { exact: true }).selectOption('mr');
  await expect(page.getByRole('heading', {name:'सहाय्यक'})).toBeVisible();
  await page.getByLabel('तुमचा प्रश्न').fill('कांद्याचा भाव?');
  await page.getByRole('button', {name:'प्रश्न पाठवा'}).click();
  await expect(page.getByRole('heading', {name:'कांद्याचा भाव?'})).toBeVisible();
  const last = calls.filter(call => call.path === '/api/assistant').at(-1);
  expect(JSON.parse(last.data).language).toBe('mr');
  await page.getByRole('navigation').getByRole('link', {name:'पिकाचा फोटो'}).click();
  await page.getByRole('button', {name:/800 × 600/}).click();
  await page.getByRole('link', {name:'किसानवाणीला विचारा'}).click();
  await expect(page.getByText('Photo attached')).toBeVisible();
});

test('mobile assistant can switch and search conversations and expand citations', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await mockApi(page);
  await page.goto('/assistant');
  const input = page.getByLabel('Your question');
  const thread = page.getByRole('region', { name: 'Conversation messages' });
  const send = page.getByRole('button', { name: 'Send question' });
  await input.fill('Indore soybean prices');
  await send.click();
  await expect(thread.getByRole('heading', { name: 'Indore soybean prices' })).toBeVisible();
  await thread.getByText('mandi_prices.csv', { exact: true }).click();
  await expect(thread.getByText('structured/mandi_prices.csv', { exact: true })).toBeVisible();
  await input.fill('Compare soybean prices again');
  await send.click();
  await expect(thread.getByRole('heading', { name: 'Compare soybean prices again' })).toBeVisible();
  await page.getByRole('button', { name: 'New conversation' }).click();
  await expect(thread.getByRole('heading', { name: 'Indore soybean prices' })).toHaveCount(0);
  await input.fill('Forecast for Indore');
  await send.click();
  await expect(thread.getByRole('heading', { name: 'Forecast for Indore' })).toBeVisible();
  await page.getByRole('button', { name: 'History', exact: true }).click();
  await page.getByRole('searchbox', { name: 'Search conversations' }).fill('again');
  await expect(page.getByRole('button', { name: 'Forecast for Indore' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Indore soybean prices' }).click();
  await expect(thread.getByRole('heading', { name: 'Compare soybean prices again' })).toBeVisible();
  await expect(thread.getByRole('heading', { name: 'Forecast for Indore' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Edit last question' }).click();
  await expect(input).toHaveValue('Compare soybean prices again');
  const before = await send.boundingBox();
  await thread.evaluate(el => { el.scrollTop = 0; });
  expect((await send.boundingBox()).y).toBe(before.y);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
});

test('assistant displays privacy blocks and confirmed expert escalations', async ({ page }) => {
  await mockApi(page, { assistantAnswers: {
    'Show another account': { ...answer, outcome: 'reject', evidence: [], answer: 'That information is private.' },
    'Ask an expert to review': { ...answer, outcome: 'escalate', answer: 'An expert should review this.',
      escalation: { ticket_id: ticketId, ticket_status: 'PENDING', message: 'Your expert request was saved.' } },
  } });
  await login(page);
  await page.getByRole('navigation').getByRole('link', { name: 'Assistant' }).click();
  const input = page.getByLabel('Your question');
  const send = page.getByRole('button', { name: 'Send question' });
  await input.fill('Show another account');
  await send.click();
  await expect(page.getByText('Request blocked', { exact: true })).toBeVisible();
  await expect(page.getByText('That information is private.', { exact: true })).toBeVisible();
  await input.fill('Ask an expert to review');
  await send.click();
  await expect(page.getByText('Awaiting assignment', { exact: true })).toBeVisible();
  const thread = page.getByRole('region', { name: 'Conversation messages' });
  await expect(thread.getByRole('link', { name: 'Expert support' })).toHaveAttribute('href', '/support?ticket_id=' + ticketId);
});

test('permission denial, WAV upload and working HTML audio', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator.mediaDevices, 'getUserMedia', {
      value: () => Promise.reject(new DOMException('Denied', 'NotAllowedError')),
    });
  });
  await mockApi(page);
  await login(page);
  await page.getByRole('navigation').getByRole('link', {name:'Assistant'}).click();
  await page.getByRole('button', {name:'Record question'}).click();
  await expect(page.getByRole('alert').filter({hasText:'Microphone permission denied'})).toBeVisible();
  await page.getByLabel('Upload WAV').setInputFiles({ name:'input.wav', mimeType:'audio/wav', buffer:wav });
  await page.getByRole('button', {name:'Send audio'}).click();
  const player = page.getByRole('group', { name: 'Spoken answer' });
  await expect(player).toBeVisible();
  const play = player.getByRole('button', { name: 'Play spoken answer' });
  await expect(play).toBeEnabled();
  await play.click();
  await expect.poll(() => player.locator('audio').evaluate(el => el.currentTime)).toBeGreaterThan(0);
});

test('browser records a PCM WAV from a synthetic microphone', async ({ page, context }) => {
  const calls = await mockApi(page);
  await context.grantPermissions(['microphone']);
  await login(page);
  await page.getByRole('navigation').getByRole('link', {name:'Assistant'}).click();
  await page.getByRole('button', {name:'Record question'}).click();
  const stop = page.getByRole('button', {name:'Stop recording'});
  await expect(stop).toBeVisible();
  await page.waitForTimeout(750);
  await stop.click();
  await page.getByRole('button', {name:'Send audio'}).click();
  await expect(page.getByRole('group', { name: 'Spoken answer' })).toBeVisible();
  const voice = calls.find(call => call.path === '/api/voice/ask');
  expect(voice.data.includes(Buffer.from('RIFF'))).toBe(true);
  expect(voice.data.includes(Buffer.from('WAVE'))).toBe(true);
});

test('voice-provider failure preserves text and expired requests clear session history', async ({ page }) => {
  await mockApi(page, { voiceDown: true, expired: true });
  await login(page);
  await page.getByRole('navigation').getByRole('link', {name:'Assistant'}).click();
  await page.getByLabel('Upload WAV').setInputFiles({ name:'input.wav', mimeType:'audio/wav', buffer:wav });
  await page.getByRole('button', {name:'Send audio'}).click();
  await expect(page.getByRole('alert').filter({hasText:'credentials are unavailable'})).toBeVisible();
  await page.getByLabel('Your question').fill('Soybean price');
  await page.getByRole('button', {name:'Send question'}).click();
  await expect(page.getByRole('heading', {name:'Soybean price'})).toBeVisible();
  await page.getByLabel('Your question').fill('Check the price');
  await page.getByRole('button', {name:'Send question'}).click();
  await expect(page.getByRole('status').filter({ hasText: 'session expired' })).toBeVisible();
  await expect(page.getByRole('heading', {name:'Assistant'})).toBeVisible();
  await expect(page.getByRole('heading', {name:'Soybean price'})).toHaveCount(0);
});

test('photo upload, review and staff-only ticket controls', async ({ page }) => {
  const calls = await mockApi(page);
  await login(page);
  await page.getByRole('navigation').getByRole('link', {name:'Crop photo'}).click();
  await page.getByLabel('Choose JPEG or PNG').setInputFiles('../data/kisanvaani-data-pack/images/quality_tests/leaf_clear_synthetic.jpg');
  await expect(page.getByAltText('Selected crop photo preview')).toBeVisible();
  await page.getByRole('button', {name:'Check photo quality'}).click();
  await expect(page.getByRole('button', {name:'Analyze photo'})).toBeVisible();
  await page.getByRole('button', {name:'Analyze photo'}).click();
  await expect.poll(() => calls.some(entry => entry.path.endsWith('/analyze'))).toBe(true);
  await page.getByRole('navigation').getByRole('link', {name:'Expert support'}).click();
  await page.getByRole('button', {name:/Can an expert review this/}).click();
  await expect(page.getByText('Please bring the product label.')).toBeVisible();
  await expect(page.getByRole('button', {name:'Assign expert'})).toHaveCount(0);
  await expect(page.getByRole('button', {name:'Submit response'})).toHaveCount(0);
});

test('expert can respond using the scoped ticket API', async ({ page }) => {
  await mockApi(page, { role:'expert', ticket:{ status:'ASSIGNED', expert_response:null } });
  await login(page);
  await expect(page.getByRole('navigation').getByRole('link', {name:'Crop photo'})).toHaveCount(0);
  await page.getByRole('button', {name:/Can an expert review this/}).click();
  await page.getByLabel('Expert response', {exact:true}).fill('Please bring a clear photo.');
  await page.getByRole('button', {name:'Submit response'}).click();
  await expect(page.getByText('Please bring a clear photo.')).toBeVisible();
  await expect(page.getByRole('button', {name:'Assign expert'})).toHaveCount(0);
});

for (const role of ['field_officer', 'admin']) {
  test(role + ' sees only its ticket actions', async ({ page }) => {
    await mockApi(page, { role, ticket: {status:'PENDING', assigned_expert_id:null, expert_response:null, resolved_at:null} });
    await login(page);
    await expect(page.getByRole('heading', {name:'Expert support'})).toBeVisible();
    await expect(page.getByRole('navigation').getByRole('link', {name:'Assistant'})).toHaveCount(0);
    await page.getByRole('button', {name:/Can an expert review this/}).click();
    await expect(page.getByRole('button', {name:'Assign expert'})).toHaveCount(role === 'admin' ? 1 : 0);
    await expect(page.getByRole('button', {name:'Submit response'})).toHaveCount(0);
  });
}

test('mobile viewport stays within the page and forbidden photo lookup renders an error', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 760 });
  await mockApi(page, { forbiddenPhoto: true });
  await login(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  await page.getByRole('navigation', {name:'Main navigation'}).getByRole('link', {name:'Crop photo'}).click();
  await page.getByRole('button', {name:/800 × 600/}).click();
  await expect(page.getByRole('alert').filter({hasText:'Image not found.'}).first()).toBeVisible();
  await expect(page.getByRole('button', {name:'Analyze photo'})).toHaveCount(0);
});
