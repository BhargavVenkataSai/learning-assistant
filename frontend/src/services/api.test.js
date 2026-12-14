import assert from 'node:assert/strict';
import test from 'node:test';
import axios from 'axios';
import api from './api.js';

test('concurrent and delayed 401s share one token rotation', async (t) => {
  const storage = new Map([
    ['access_token', 'expired'],
    ['refresh_token', 'original'],
  ]);
  t.mock.method(axios, 'post', async () => {
    await new Promise(resolve => setImmediate(resolve));
    return { data: { access: 'renewed', refresh: 'rotated' } };
  });
  globalThis.localStorage = {
    getItem: key => storage.get(key) ?? null,
    setItem: (key, value) => storage.set(key, value),
    removeItem: key => storage.delete(key),
  };
  globalThis.window = { location: { href: '' } };
  t.after(() => {
    delete globalThis.localStorage;
    delete globalThis.window;
  });

  let releaseDelayed;
  const delayed = new Promise(resolve => { releaseDelayed = resolve; });
  const previousAdapter = api.defaults.adapter;
  t.after(() => { api.defaults.adapter = previousAdapter; });
  api.defaults.adapter = async config => {
    if (config.headers.Authorization === 'Bearer renewed') {
      return { status: 200, data: {}, config };
    }
    if (config.url === '/delayed') await delayed;
    throw Object.assign(new Error('Expired access token'), { config, response: { status: 401 } });
  };

  const lateRequest = api.get('/delayed');
  const responses = await Promise.all([api.get('/profile'), api.get('/sessions')]);
  releaseDelayed();
  responses.push(await lateRequest);

  assert.deepEqual(responses.map(response => response.status), [200, 200, 200]);
  assert.equal(axios.post.mock.callCount(), 1);
  assert.equal(storage.get('refresh_token'), 'rotated');
  assert.equal(window.location.href, '');
});
