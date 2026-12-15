import test from 'node:test';
import assert from 'node:assert/strict';
import { UUID_PATTERN, createSessionId, startNewSession } from './chatSession.js';

const STORAGE_KEY = 'src_ai_chat_session_owner-1';

function createFakeStorage() {
  const items = new Map();
  return {
    items,
    getItem: (key) => items.get(key) ?? null,
    setItem: (key, value) => {
      items.set(key, String(value));
    },
  };
}

test('startNewSession returns a valid UUID and stores it under the given key', () => {
  const storage = createFakeStorage();
  const id = startNewSession(storage, STORAGE_KEY);

  assert.match(id, UUID_PATTERN);
  assert.equal(storage.getItem(STORAGE_KEY), id);
  assert.deepEqual([...storage.items.keys()], [STORAGE_KEY]);
});

test('startNewSession returns a different id on every call', () => {
  const storage = createFakeStorage();
  const first = startNewSession(storage, STORAGE_KEY);
  const second = startNewSession(storage, STORAGE_KEY);

  assert.notEqual(first, second);
  assert.equal(storage.getItem(STORAGE_KEY), second);
});

test('startNewSession passes storage errors through to the caller', () => {
  const quotaError = new DOMException('Quota exceeded', 'QuotaExceededError');
  const storage = {
    setItem() {
      throw quotaError;
    },
  };

  assert.throws(() => startNewSession(storage, STORAGE_KEY), (error) => error === quotaError);
});

test('createSessionId returns a valid UUID', () => {
  assert.match(createSessionId(), UUID_PATTERN);
});

test('createSessionId falls back to getRandomValues and sets the UUID v4 bits', () => {
  const original = Object.getOwnPropertyDescriptor(globalThis, 'crypto');
  Object.defineProperty(globalThis, 'crypto', {
    configurable: true,
    value: { getRandomValues: (bytes) => bytes.fill(0xff) },
  });

  try {
    const id = createSessionId();
    assert.equal(id, 'ffffffff-ffff-4fff-bfff-ffffffffffff');
    assert.match(id, UUID_PATTERN);
  } finally {
    Object.defineProperty(globalThis, 'crypto', original);
  }
});
