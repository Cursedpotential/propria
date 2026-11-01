import { createHash } from 'node:crypto';
import { SurrealFsEvidenceStorageAdapter } from '../src/evidence/storage/surrealfs-storage.adapter';
import { surrealfsStorageConfig } from '../src/evidence/storage/surrealfs-config';
import { evidenceStorageScheme, validateEvidenceStorageEnv } from '../src/common/evidence-flags';

const data = Buffer.from([0, 255, 128, 10, 42]);
const hash = createHash('sha256').update(data).digest('hex');
const ref = `surrealfs://tenant_a/${hash}`;
const collection = '<D:multistatus xmlns:D="DAV:"><D:response><D:propstat><D:prop><D:resourcetype><D:collection/></D:resourcetype></D:prop></D:propstat></D:response></D:multistatus>';

describe('Propria existing SurrealFS bridge blob adapter', () => {
  let adapter: SurrealFsEvidenceStorageAdapter;
  let transport: jest.SpyInstance;
  const oldEnv = { ...process.env };
  beforeEach(() => {
    process.env.EVIDENCE_SURREALFS_DAV_URL = 'http://dav.internal:8765/surrealfs-dav';
    process.env.EVIDENCE_SURREALFS_DAV_PASSWORD = 'synthetic-derived-dav-password';
    process.env.EVIDENCE_STORAGE_SCHEME = 'surrealfs';
    adapter = new SurrealFsEvidenceStorageAdapter();
    transport = jest.spyOn(globalThis, 'fetch');
  });
  afterEach(() => { transport.mockRestore(); process.env = { ...oldEnv }; });

  it('stores exact binary bytes under stable tenant/hash address with actual Basic bridge auth', async () => {
    transport.mockResolvedValueOnce(new Response(null, { status: 404 }))
      .mockResolvedValueOnce(new Response(null, { status: 201 }))
      .mockResolvedValueOnce(new Response(null, { status: 201 }))
      .mockResolvedValueOnce(new Response(null, { status: 201 }))
      .mockResolvedValueOnce(new Response(new Uint8Array(data)));
    await expect(adapter.put('tenant_a', hash, data)).resolves.toEqual({ storageRef: ref, byteLength: data.length });
    expect(transport.mock.calls.map((call) => (call[1] as RequestInit).method)).toEqual(['HEAD', 'MKCOL', 'MKCOL', 'PUT', 'GET']);
    const [url, options] = transport.mock.calls[3] as [string, RequestInit];
    expect(url).toBe(`http://dav.internal:8765/surrealfs-dav/brain/tenant_a/${hash}`);
    expect(Buffer.from(options.body as Uint8Array)).toEqual(data);
    expect(options.redirect).toBe('error');
    expect(options.headers).toMatchObject({ Authorization: `Basic ${Buffer.from('openlist:synthetic-derived-dav-password').toString('base64')}`, 'Content-Type': 'application/octet-stream' });
  });

  it('rejects mismatched bytes and malicious tenant/ref coordinates before any transport', async () => {
    await expect(adapter.put('tenant_a', '0'.repeat(64), data)).rejects.toThrow('byteHash');
    await expect(adapter.put('../tenant', hash, data)).rejects.toThrow();
    for (const bad of [`surrealfs://tenant_a/../${hash}`, `surrealfs://tenant_a/${hash}?tenant=other`, `surrealfs://tenant_a/${hash}#x`, `surrealfs://tenant_a/%2e%2e`, `fs://tenant_a/${hash}`]) {
      expect(adapter.belongsToTenant('tenant_a', bad)).toBe(false);
      await expect(adapter.get(bad)).rejects.toThrow();
      await expect(adapter.head(bad)).rejects.toThrow();
      await expect(adapter.delete(bad)).rejects.toThrow();
    }
    const bound = adapter.forTenant('tenant_a');
    const other = `surrealfs://tenant_b/${hash}`;
    expect(() => bound.get(other)).toThrow('tenant mismatch');
    expect(() => bound.head(other)).toThrow('tenant mismatch');
    expect(() => bound.delete(other)).toThrow('tenant mismatch');
    await expect(bound.put('tenant_b', hash, data)).rejects.toThrow('tenant mismatch');
    expect(transport).not.toHaveBeenCalled();
  });

  it('verifies existing content hashes before idempotent success and refuses changed bytes or conflicting size', async () => {
    transport.mockResolvedValueOnce(new Response(null, { headers: { 'content-length': String(data.length) } }))
      .mockResolvedValueOnce(new Response(new Uint8Array(data)));
    await expect(adapter.put('tenant_a', hash, data)).resolves.toEqual({ storageRef: ref, byteLength: data.length });
    expect(transport).toHaveBeenCalledTimes(2);
    transport.mockResolvedValueOnce(new Response(null, { headers: { 'content-length': String(data.length) } }))
      .mockResolvedValueOnce(new Response(new Uint8Array(Buffer.from([1, 2, 3, 4, 5]))));
    await expect(adapter.put('tenant_a', hash, data)).rejects.toThrow('do not match content address');
    transport.mockResolvedValueOnce(new Response(null, { headers: { 'content-length': '99' } }));
    await expect(adapter.put('tenant_a', hash, data)).rejects.toThrow('conflict');
  });

  it('refuses success when PUT readback differs and cancels unused response bodies', async () => {
    const writeResponse = new Response('unused DAV response', { status: 201 });
    const cancel = jest.spyOn(writeResponse.body!, 'cancel');
    transport.mockResolvedValueOnce(new Response(null, { status: 404 }))
      .mockResolvedValueOnce(new Response(null, { status: 201 }))
      .mockResolvedValueOnce(new Response(null, { status: 201 }))
      .mockResolvedValueOnce(writeResponse)
      .mockResolvedValueOnce(new Response(new Uint8Array([1, 2, 3, 4, 5])));
    await expect(adapter.put('tenant_a', hash, data)).rejects.toThrow('do not match content address');
    expect(cancel).toHaveBeenCalledTimes(1);
    const denied = new Response('private upstream body', { status: 403 });
    const cancelDenied = jest.spyOn(denied.body!, 'cancel');
    transport.mockResolvedValueOnce(denied);
    await expect(adapter.get(ref)).rejects.toThrow('HTTP 403');
    expect(cancelDenied).toHaveBeenCalledTimes(1);
  });

  it('streams exact bytes, distinguishes missing from authorization errors, and reports deletion truthfully', async () => {
    transport.mockResolvedValueOnce(new Response(new Uint8Array(data)));
    const stream = await adapter.forTenant('tenant_a').get(ref);
    const chunks: Buffer[] = [];
    for await (const chunk of stream) chunks.push(Buffer.from(chunk));
    expect(Buffer.concat(chunks)).toEqual(data);
    transport.mockResolvedValueOnce(new Response(null, { status: 404 }));
    await expect(adapter.exists(ref)).resolves.toBe(false);
    transport.mockResolvedValueOnce(new Response('sensitive upstream detail', { status: 401 }));
    await expect(adapter.head(ref)).rejects.toThrow('HTTP 401');
    transport.mockResolvedValueOnce(new Response(null, { status: 404 }));
    await expect(adapter.delete(ref)).resolves.toBe(false);
    transport.mockResolvedValueOnce(new Response(null, { status: 204 }));
    await expect(adapter.delete(ref)).resolves.toBe(true);
    transport.mockResolvedValueOnce(new Response(null, { status: 403 }));
    await expect(adapter.delete(ref)).rejects.toThrow('HTTP 403');
  });

  it('validates existing collections and probes actual DAV home without writing', async () => {
    transport.mockResolvedValueOnce(new Response(collection, { status: 207 }));
    await expect(adapter.probe()).resolves.toBeUndefined();
    expect(transport.mock.calls[0][0]).toBe('http://dav.internal:8765/surrealfs-dav');
    expect(transport.mock.calls[0][1]).toMatchObject({ method: 'PROPFIND', headers: { Depth: '0' } });
    transport.mockResolvedValueOnce(new Response(null, { status: 503 }));
    await expect(adapter.probe()).rejects.toThrow('HTTP 503');
    transport.mockResolvedValueOnce(new Response(null, { status: 404 }))
      .mockResolvedValueOnce(new Response(null, { status: 405 }))
      .mockResolvedValueOnce(new Response('<D:multistatus xmlns:D="DAV:"/>', { status: 207 }));
    await expect(adapter.put('tenant_a', hash, data)).rejects.toThrow('not a collection');
  });

  it('fails configuration safely and registers a selected scheme without fs fallback', () => {
    expect(evidenceStorageScheme()).toBe('surrealfs');
    const errors: string[] = [];
    validateEvidenceStorageEnv(process.env, errors);
    expect(errors).toEqual([]);
    for (const url of ['file:///surrealfs-dav', 'http://user:secret@host/surrealfs-dav', 'http://host/surrealfs-dav?tenant=x', 'http://host/elsewhere']) {
      expect(() => surrealfsStorageConfig({ EVIDENCE_SURREALFS_DAV_URL: url, EVIDENCE_SURREALFS_DAV_PASSWORD: 'test' })).toThrow();
    }
    const missing: string[] = [];
    validateEvidenceStorageEnv({ EVIDENCE_STORAGE_SCHEME: 'surrealfs' }, missing);
    expect(missing).toHaveLength(1);
    expect(transport).not.toHaveBeenCalled();
  });
});
