import assert from 'node:assert/strict';
import { test } from 'node:test';
import { readAfterIndexing } from '../indexed-read.js';

test('an immediately created engine instance can be absent from the read index before becoming visible', async () => {
  let calls = 0;
  const result = await readAfterIndexing(async () => {
    if (++calls === 1) throw Object.assign(new Error('not indexed yet'), { status: 404 });
    return { state: 'ACTIVE', processInstanceKey: '1234' };
  });
  assert.equal(calls, 2); assert.equal(result.processInstanceKey, '1234');
});

test('read-index polling preserves authentication and server failures and has a finite missing-instance deadline', async () => {
  for (const status of [401, 403, 500, 404]) {
    const error = Object.assign(new Error('read failed'), { status }); let calls = 0;
    await assert.rejects(readAfterIndexing(async () => { calls++; throw error; }, 0), e => e === error);
    assert.equal(calls, 1);
  }
});
