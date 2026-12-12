import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import test from 'node:test';

process.env.DATABASE_URL ||= 'postgres://localhost/test';
process.env.JWT_SECRET ||= 'test-secret';
process.env.AI_INTERNAL_KEY ||= 'test-internal-key';
process.env.AI_SERVICE_URL ||= 'http://localhost:8000';

const { default: handler } = await import('../src/vercel.js');

test('exports an Express handler for Vercel', () => {
  assert.equal(typeof handler, 'function');
});

test('serves the health endpoint through the Vercel handler', async () => {
  const server = createServer(handler);
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));

  try {
    const { port } = server.address();
    const response = await fetch(`http://127.0.0.1:${port}/api/v1/health`);

    assert.equal(response.status, 200);
    assert.deepEqual(await response.json(), {
      success: true,
      data: { status: 'ok' },
    });
  } finally {
    await new Promise((resolve, reject) => {
      server.close((error) => (error ? reject(error) : resolve()));
    });
  }
});
