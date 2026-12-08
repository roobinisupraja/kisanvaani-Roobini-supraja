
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
    if (path === '/api/dashboard') return send({ weather, market: opts.market ?? [answer], schemes: [] });
    if (path === '/api/escalations') return send([current]);
    if (path === '/api/escalations/' + ticketId) return send(current);
    if (path === '/api/escalations/' + ticketId + '/respond') {
      Object.assign(current, { expert_response: req.postDataJSON().response, status: 'ANSWERED' });
      return send(current);
    }
    if (path === '/api/escalations/' + ticketId + '/status') {
      current.status = req.postDataJSON().status;
      return send(current);
    }
    if (path === '/api/images' && method === 'POST') return send(photo, 201);
    if (path === '/api/images') return send([photo]);
    if (opts.forbiddenPhoto && path.startsWith('/api/images/' + photoId)) return send({ detail: 'Image not found.' }, 404);
    if (path === '/api/images/' + photoId) return send(photo);
    if (path === '/api/images/' + photoId + '/analyses') return send((opts.photoAnswers ?? [answer])
      .map((assistant, i) => ({ image_id: photoId, analysis_id: 'history-' + i,
        assistant, created_at: photo.created_at })));
    if (path === '/api/images/' + photoId + '/analyze') {
      if (opts.analyze) return send(await opts.analyze());
      return send({ image_id: photoId, analysis_id: 'a2', assistant: answer, created_at: photo.created_at });
    }
    if (path === '/api/assistant') {
      const question = req.postDataJSON();
      return send(opts.assistantAnswers?.[question.text] ?? { ...answer, language: question.language ?? 'en' });
    }
    if (path === '/api/voice/limits') return send({ max_upload_bytes: opts.voiceLimit ?? 3 * 1024 * 1024 });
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

test('farmer landing stays public during session restoration and offers optional sign-in', async ({ page }) => {
  const calls = await mockApi(page, { sessionUnavailable: true });
  let finishSessionCheck;
  const pending = new Promise(resolve => { finishSessionCheck = resolve; });
  await page.route('**/api/session', async route => {
    await pending;
    await route.fulfill({ status: 503, json: { detail: 'Session service unavailable' } });
  });

  await page.goto('/');
  await expect(page.getByText('KisanVaani farmer dashboard')).toBeVisible();
  await expect(page.getByLabel('Session token')).toHaveCount(0);
  await expect(page.getByText('4850', { exact: true })).toBeVisible();
  await expect(page.getByText('Test Account')).toHaveCount(0);
  expect(calls.every(call => call.path.startsWith('/api/public/'))).toBe(true);
  finishSessionCheck();

  await page.locator('summary').filter({ hasText: 'Profile' }).click();
  await page.getByRole('link', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/\/profile$/);
  await expect(page.getByLabel('Session token')).toBeVisible();
  await page.getByRole('link', { name: 'Back to farmer dashboard' }).click();
  await expect(page.getByText('KisanVaani farmer dashboard')).toBeVisible();
  await expect(page.getByLabel('Session token')).toHaveCount(0);
});

test('market filters cited quotes on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const onion = { ...answer, evidence: [{
    source: { path: 'feeds/prices_latest.json', date: '2026-12-01' },
    facts: { mandi: 'Nashik', commodity: 'onion', modal_price: 2300, unit: 'Rs/quintal' },
  }] };
  await mockApi(page, { market: [answer, onion] });
  await page.goto('/market');
  const table = page.getByRole('table', { name: 'Market prices' });
  await expect(table.getByText('mandi_prices.csv')).toBeVisible();
  await page.getByLabel('Commodity', { exact: true }).selectOption('onion');
  await expect(table.getByText('Nashik')).toBeVisible();
  await expect(table.getByText('Indore')).toHaveCount(0);
  await page.getByLabel('Search quotes').fill('unmatched');
  await expect(page.getByText('No matching quotes')).toBeVisible();
  await page.getByRole('button', { name: 'Clear filters' }).click();
  await page.getByLabel('Market', { exact: true }).selectOption('Indore');
  await expect(table.getByText('Nashik')).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('orders require a farmer session and show only the requested sourced record', async ({ page }) => {
  const order = { ...answer, evidence: [{
    source: { path: 'structured/orders.csv', record: 'O90001' },
    facts: { order_id: 'O90001', item_name: 'Urea', status: 'delivered', delivered_on: '2026-12-01' },
  }] };
  const calls = await mockApi(page, { assistantAnswers: {
    'What is the status of my order O90001?': order,
    'What is the status of my order O90002?': order,
  } });
  await page.goto('/orders');
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  expect(calls.map(call => call.path)).toEqual(['/api/session']);
  await page.getByLabel('Session token').fill(sessionValue);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Orders' })).toBeVisible();
  const field = page.getByLabel('Order ID');
  const submit = page.getByRole('button', { name: 'Find order' });
  await field.fill('O1001');
  await submit.click();
  await expect(page.getByRole('alert').filter({ hasText: 'five digits' })).toBeVisible();
  expect(calls.some(call => call.path === '/api/assistant')).toBe(false);
  await field.fill('O90002');
  await submit.click();
  await expect(page.getByRole('alert').filter({ hasText: 'No order with that ID' })).toBeVisible();
  await expect(page.getByRole('table')).toHaveCount(0);
  await field.fill('O90001');
  await submit.click();
  await expect(page.getByRole('table', { name: 'Recently viewed orders' }).getByText('Urea')).toBeVisible();
});

test('staff accounts cannot use farmer order lookup', async ({ page }) => {
  const calls = await mockApi(page, { role: 'admin' });
  await login(page);
  await page.getByRole('heading', { name: 'Expert support' }).waitFor();
  await page.goto('/orders');
  await expect(page.getByText('Farmer account required')).toBeVisible();
  await expect(page.getByLabel('Order ID')).toHaveCount(0);
  expect(calls.some(call => call.path.endsWith('/assistant'))).toBe(false);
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

test('automatic language detection leaves the text request unset and an explicit choice carries into voice', async ({ page }) => {
  const hindi = 'कपास में नुकसान क्यों है?';
  const calls = await mockApi(page, { assistantAnswers: {
    [hindi]: { ...answer, answer: 'इलाज से पहले कृषि अधिकारी से जाँच करवाएँ।', language: 'hi' },
  } });
  await page.goto('/assistant');
  const selector = page.getByLabel('Assistant answer language');
  await expect(selector).toHaveValue('');
  await page.getByLabel('Your question').fill(hindi);
  await page.getByRole('button', { name: 'Send question' }).click();
  await expect(page.getByText('इलाज से पहले कृषि अधिकारी से जाँच करवाएँ।')).toBeVisible();
  expect(JSON.parse(calls.find(call => call.path.endsWith('/assistant')).data)).not.toHaveProperty('language');
  await selector.selectOption('ta');
  await page.getByLabel('Upload WAV').setInputFiles({ name: 'input.wav', mimeType: 'audio/wav', buffer: wav });
  await page.getByRole('button', { name: 'Send audio' }).click();
  await expect.poll(() => calls.find(call => call.path.endsWith('/voice/ask'))?.query.get('language')).toBe('ta');
  await expect(selector).toHaveValue('ta');
});

test('Hindi photo advisory keeps the card in Hindi and leaves citation metadata unchanged', async ({ page }) => {
  const localized = { ...answer, language: 'hi', outcome: 'escalate', evidence: [],
    photo: { status: 'ready', crop: 'cotton', vision: { observations: [{ part: 'fruit', symptom: 'holes' }] } },
    photo_advisory: { crop: 'cotton', evidence_status: 'limited', inspection_steps: ['खराब हिस्से की तस्वीर लें।'],
      explanations: [{ title: 'गुलाबी सुंडी', matching_signs: ['टिंडे में छेद।'], unverified_signs: [],
        checks: ['हरे टिंडे देखें।'], source: { path: 'knowledge/cotton.docx', section: '1. Pink bollworm' } }],
      follow_up_questions: [{ id: 'cotton_flowers', prompt: 'क्या फूल मुड़े हैं?', kind: 'single',
        options: [{ id: 'yes', label: 'हाँ' }] }] },
  };
  await mockApi(page, { photoAnswers: [localized] });
  await page.goto('/crop-photo?image_id=' + photoId);
  await expect(page.getByRole('heading', { name: 'नुकसान की वजह क्या हो सकती है?' })).toBeVisible();
  await expect(page.getByText('क्या फूल मुड़े हैं?')).toBeVisible();
  await expect(page.getByText('खराब हिस्से की तस्वीर लें।')).toBeVisible();
  await page.getByText('स्रोत देखें', { exact: true }).click();
  await expect(page.getByText(/cotton.docx.*1. Pink bollworm/)).toBeVisible();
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

test('recorder retries the public limits request before opening the microphone', async ({ page, context }) => {
  await page.addInitScript(() => {
    const media = navigator.mediaDevices;
    const getUserMedia = media.getUserMedia.bind(media);
    window.micRequests = 0;
    media.getUserMedia = options => {
      window.micRequests += 1;
      return getUserMedia(options);
    };
  });
  const calls = await mockApi(page);
  let first = true;
  await page.route('**/api/public/voice/limits', route => {
    if (!first) return route.fallback();
    first = false;
    return route.fulfill({ status: 404, json: { detail: 'Not Found' } });
  });
  await context.grantPermissions(['microphone']);
  await page.goto('/assistant');
  const record = page.getByRole('button', { name: 'Record question' });
  await record.click();
  await expect(page.getByRole('alert').filter({ hasText: 'Could not load the recording size limit' })).toBeVisible();
  expect(await page.evaluate(() => window.micRequests)).toBe(0);
  await record.click();
  await expect(page.getByText('Listening', { exact: true })).toBeVisible();
  await expect(page.locator('[class*="waveform"] span')).toHaveCount(11);
  expect(await page.evaluate(() => window.micRequests)).toBe(1);
  expect(calls.filter(call => call.path === '/api/public/voice/limits')).toHaveLength(1);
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

test('browser records past 25 seconds, animates the microphone, and sends the complete PCM WAV on Stop', async ({ page, context }) => {
  test.setTimeout(65_000);
  await page.addInitScript(() => {
    const media = navigator.mediaDevices;
    const getUserMedia = media.getUserMedia.bind(media);
    window.recordingTracks = [];
    media.getUserMedia = async options => {
      const stream = await getUserMedia(options);
      window.recordingTracks.push(...stream.getTracks());
      return stream;
    };
    const close = AudioContext.prototype.close;
    window.closedAudioContexts = 0;
    AudioContext.prototype.close = function () {
      window.closedAudioContexts += 1;
      return close.call(this);
    };
  });
  const calls = await mockApi(page);
  await context.grantPermissions(['microphone']);
  await login(page);
  await page.getByRole('navigation').getByRole('link', {name:'Assistant'}).click();
  await page.getByRole('button', {name:'Record question'}).click();
  const stop = page.getByRole('button', {name:'Stop recording'});
  await expect(stop).toBeVisible();
  const waveform = page.locator('[class*="waveform"]');
  await expect(waveform.locator('span')).toHaveCount(11);
  await expect.poll(() => waveform.locator('span').first().evaluate(bar => bar.style.transform)).toContain('scaleY(');
  await page.waitForTimeout(26_000);
  await expect(stop).toBeEnabled();
  expect(calls.filter(call => call.path === '/api/voice/ask')).toHaveLength(0);
  await stop.click();
  await expect(waveform).toHaveCount(0);
  await expect(page.getByRole('group', { name: 'Spoken answer' })).toBeVisible();
  const voice = calls.find(call => call.path === '/api/voice/ask');
  const riff = voice.data.indexOf(Buffer.from('RIFF'));
  expect(riff).toBeGreaterThanOrEqual(0);
  expect(voice.data.toString('ascii', riff + 8, riff + 12)).toBe('WAVE');
  expect(voice.data.readUInt32LE(riff + 40) / 32000).toBeGreaterThan(25);
  await expect.poll(() => page.evaluate(() =>
    [window.recordingTracks[0].readyState, window.closedAudioContexts])).toEqual(['ended', 1]);
});

test('microphone processing failure releases the capture and permits another attempt', async ({ page, context }) => {
  await page.addInitScript(() => {
    const Worklet = AudioWorkletNode;
    window.captureNodes = [];
    window.AudioWorkletNode = class extends Worklet {
      constructor(...args) {
        super(...args);
        window.captureNodes.push(this);
      }
    };
  });
  await mockApi(page);
  await context.grantPermissions(['microphone']);
  await login(page);
  await page.getByRole('navigation').getByRole('link', {name:'Assistant'}).click();
  await page.getByRole('button', {name:'Record question'}).click();
  await expect(page.getByText('Listening', { exact: true })).toBeVisible();
  await page.evaluate(() => window.captureNodes[0].dispatchEvent(new Event('processorerror')));
  await expect(page.getByRole('alert').filter({ hasText: 'audio processing failed' })).toBeVisible();
  await expect(page.getByText('Listening', { exact: true })).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => window.captureNodes[0].context.state)).toBe('closed');
  await page.getByRole('button', {name:'Record question'}).click();
  await expect(page.getByText('Listening', { exact: true })).toBeVisible();
  await page.getByRole('navigation').getByRole('link', { name: 'Market' }).click();
  await expect.poll(() => page.evaluate(() => window.captureNodes[1].context.state)).toBe('closed');
});

test('recorder explains the byte limit and retains the audio for a network retry', async ({ page, context }) => {
  const calls = await mockApi(page, { voiceLimit: 16_044 });
  let interrupted = false;
  await page.route('**/api/voice/ask?*', route => {
    if (interrupted) return route.fallback();
    interrupted = true;
    return route.abort('failed');
  });
  await context.grantPermissions(['microphone']);
  await login(page);
  await page.getByRole('navigation').getByRole('link', { name: 'Assistant' }).click();
  await page.getByRole('button', { name: 'Record question' }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'reached the upload size limit' })).toBeVisible();
  await expect(page.getByText('Listening', { exact: true })).toHaveCount(0);
  expect(interrupted).toBe(false);
  const submit = page.getByRole('button', { name: 'Send audio' });
  await submit.click();
  await expect(page.getByRole('alert').filter({ hasText: 'Check your connection' })).toBeVisible();
  await submit.click();
  await expect(page.getByRole('group', { name: 'Spoken answer' })).toBeVisible();
  const recording = calls.find(call => call.path === '/api/voice/ask').data;
  expect(recording.readUInt32LE(recording.indexOf(Buffer.from('RIFF')) + 40)).toBe(16_000);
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

test('photo retry reuses the uploaded ID, blocks duplicate submits and displays partial observations', async ({ page }) => {
  let attempts = 0;
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  const calls = await mockApi(page, { analyze: async () => {
    attempts += 1;
    if (attempts === 2) await pending;
    const failed = attempts === 1;
    return { image_id: photoId, analysis_id: 'retry-' + attempts, created_at: photo.created_at,
      assistant: { ...answer, outcome: 'escalate', confidence: 0, evidence: [],
        photo: failed ? { status: 'vision_failed', failure_category: 'temporary' } :
          { status: 'ready', vision: { observations: [{ part: 'leaf', symptom: 'holes' }] } },
        safety_decisions: [{ code: 'ESCALATION_REQUIRED', reason: failed ? 'vision_failed' : 'photo_retrieval_failed' }] } };
  } });
  await page.goto('/crop-photo?image_id=' + photoId);
  await page.getByRole('button', { name: 'Analyze photo' }).click();
  await expect(page.getByText("We couldn't analyze this image right now.", { exact: false })).toBeVisible();
  await expect(page.getByText('vision_failed', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Response confidence 0%')).toHaveCount(0);
  await page.getByRole('button', { name: 'Retry analysis' }).evaluate(button => {
    button.form.requestSubmit();
    button.form.requestSubmit();
  });
  try {
    await expect(page.getByRole('button', { name: 'Retrying analysis…' })).toBeDisabled();
    await expect.poll(() => attempts).toBe(2);
  } finally {
    release();
  }
  await expect(page.getByText("We reviewed your photo, but couldn't check the guidance right now.", { exact: false })).toBeVisible();
  await expect(page.getByText(/leaf.*holes/)).toBeVisible();
  expect(calls.filter(call => call.method === 'POST').map(call => call.path))
    .toEqual(Array(2).fill('/api/public/images/' + photoId + '/analyze'));
});

test('photo advisory separates limited evidence, expert review, and retake on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const photoAnswer = { ...answer, outcome: 'escalate', confidence: 0.82, evidence: [] };
  await mockApi(page, { photoAnswers: [
    { ...photoAnswer, photo: { status: 'ready', crop: 'cotton', vision: {
      limitations: ['partial_view'],
      observations: [{ part: 'fruit', symptom: 'holes', severity: 'minor', affected_areas: 2 }],
    } }, photo_advisory: { crop: 'cotton', evidence_status: 'limited',
      comparison: 'One reviewed explanation fits some of the signs.',
      inspection_steps: ['Photograph each affected part separately.'], explanations: [{
      title: 'Pink bollworm', provenance: 'synthetic_training',
      source: { path: 'knowledge/crops/cotton_pest_guide_en.docx', section: '1. Pink bollworm', version: 2 },
      category: 'pest', rationale: 'Holes alone cannot distinguish the cause.',
      publisher: 'KrishiSathi Cooperative (synthetic)', regions: ['Maharashtra'],
      matching_signs: ['Holes on the fruit or boll.'], unverified_signs: ['Twisted flowers.'],
      checks: ['Look for flowers twisted into a rosette shape.'],
    }] }, escalation: { ticket_id: ticketId } },
    { ...photoAnswer, photo: { status: 'ready', crop: 'maize' },
      photo_advisory: { crop: 'maize', evidence_status: 'expert_review', explanations: [],
        evidence_gap: 'unsupported_crop' } },
    { ...photoAnswer, outcome: 'clarify', photo: { status: 'retake' } },
  ] });
  await page.goto('/crop-photo?image_id=' + photoId);
  await expect(page.getByText('Evidence limited', { exact: true })).toBeVisible();
  await expect(page.getByText('Expert review required', { exact: true })).toBeVisible();
  await expect(page.getByText('Clearer photo needed', { exact: true })).toBeVisible();
  await expect(page.getByText(/about 2 affected areas/)).toBeVisible();
  await expect(page.getByText(/partial view/)).toBeVisible();
  await expect(page.getByText('What to inspect')).toBeVisible();
  await expect(page.getByText('Holes alone cannot distinguish the cause.')).toBeVisible();
  await expect(page.getByText('Photograph each affected part separately.')).toBeVisible();
  await expect(page.getByText(/This crop has no reviewed photo guide/)).toBeVisible();
  const headings = await page.locator('article').first().getByRole('heading').allTextContents();
  expect(headings.indexOf('What could be causing the damage?')).toBeLessThan(headings.indexOf('What the image shows'));
  await expect(page.getByRole('link', { name: 'View your expert support request' })).toBeVisible();
  await expect(page.getByText('Response confidence 82%')).toHaveCount(0);
  await page.getByText('View source', { exact: true }).click();
  await expect(page.getByText(/Synthetic training reference.*cotton_pest_guide_en.docx/)).toBeVisible();
  await expect(page.getByText(/KrishiSathi Cooperative.*Maharashtra/)).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('photo follow-up submits saved analysis answers and preserves the previous result', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const vision = { status: 'ready', crop: 'cotton', vision: { observations: [{ part: 'leaf', symptom: 'holes' }] } };
  const prior = { ...answer, outcome: 'escalate', evidence: [], photo: vision,
    photo_advisory: { crop: 'cotton', evidence_status: 'expert_review', explanations: [], follow_up_questions: [
      { id: 'cotton_holes', prompt: 'Where can you see holes?', kind: 'multiple', options: [
        { id: 'bolls', label: 'Green bolls' }, { id: 'leaves', label: 'Leaves' }, { id: 'not_sure', label: 'Not sure' },
      ] },
      { id: 'distribution', prompt: 'Optional field note', kind: 'text', options: [] },
    ] } };
  const calls = await mockApi(page, { photoAnswers: [prior], analyze: async () => ({
    image_id: photoId, analysis_id: 'follow-up', created_at: photo.created_at,
    assistant: { ...prior, photo: { ...vision, follow_up_answers: [{ question_id: 'cotton_holes', choices: ['not_sure'] }] },
      photo_advisory: { ...prior.photo_advisory, follow_up_questions: [] } },
  }) });
  await page.goto('/crop-photo?image_id=' + photoId);
  await expect(page.getByText('More details needed', { exact: true })).toBeVisible();
  await page.getByRole('checkbox', { name: 'Green bolls' }).check();
  await page.getByRole('checkbox', { name: 'Not sure' }).check();
  await expect(page.getByRole('checkbox', { name: 'Green bolls' })).not.toBeChecked();
  await page.getByRole('textbox', { name: 'Optional field note' }).fill('Two plants');
  await page.getByRole('button', { name: 'Check my answers' }).click();
  await expect(page.getByText('Farmer follow-up answers were considered.')).toBeVisible();
  await expect(page.getByText(/leaf.*holes/)).toHaveCount(2);
  const posts = calls.filter(call => call.method === 'POST');
  expect(posts.map(call => call.path)).toEqual(['/api/public/images/' + photoId + '/analyze']);
  expect(JSON.parse(posts[0].data).follow_up).toEqual({ analysis_id: 'history-0', answers: [
    { question_id: 'cotton_holes', choices: ['not_sure'] }, { question_id: 'distribution', text: 'Two plants' },
  ] });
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
  const close = page.getByRole('button', { name: 'Close ticket' });
  const dialog = page.getByRole('dialog', { name: 'Close this expert request?' });
  await close.click();
  await dialog.getByRole('button', { name: 'Cancel' }).click();
  await expect(dialog).toBeHidden();
  await close.click();
  await dialog.getByRole('button', { name: 'Confirm close' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Case status updated.' })).toBeVisible();
  await expect(close).toHaveCount(0);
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
