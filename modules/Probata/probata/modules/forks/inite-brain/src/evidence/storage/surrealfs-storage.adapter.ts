import { Injectable } from '@nestjs/common';
import { createHash } from 'node:crypto';
import { Readable } from 'node:stream';
import type { EvidenceStorageAdapter } from './storage-adapter';
import { surrealfsStorageConfig } from './surrealfs-config';
import { TENANT_RE, HASH_RE, parseContentRef } from './content-ref';

/** Stores bytes in the EXISTING hosted SurrealFS DAV bridge; no filesystem staging. */
@Injectable()
export class SurrealFsEvidenceStorageAdapter implements EvidenceStorageAdapter {
  readonly scheme = 'surrealfs';

  belongsToTenant(companyId: string, storageRef: string): boolean {
    return TENANT_RE.test(companyId) && parseContentRef(this.scheme, storageRef)?.companyId === companyId;
  }

  /** Bound facade for callers with explicit tenant authority; no tenant comes from a URL/query. */
  forTenant(companyId: string): EvidenceStorageAdapter {
    if (!TENANT_RE.test(companyId)) throw new Error('Invalid SurrealFS companyId');
    const check = (ref: string): string => {
      if (!this.belongsToTenant(companyId, ref)) throw new Error('SurrealFS tenant mismatch');
      return ref;
    };
    return {
      scheme: this.scheme,
      belongsToTenant: (tenant, ref) => tenant === companyId && this.belongsToTenant(tenant, ref),
      put: (tenant, hash, data) => {
        if (tenant !== companyId) return Promise.reject(new Error('SurrealFS tenant mismatch'));
        return this.put(tenant, hash, data);
      },
      get: (ref) => this.get(check(ref)),
      head: (ref) => this.head(check(ref)),
      exists: (ref) => this.exists(check(ref)),
      delete: (ref) => this.delete(check(ref)),
      probe: () => this.probe(),
    };
  }

  private path(storageRef: string): string {
    const parsed = parseContentRef(this.scheme, storageRef);
    if (!parsed) throw new Error('Invalid SurrealFS storageRef');
    return `/brain/${parsed.companyId}/${parsed.byteHash}`;
  }

  private async request(method: string, path: string, data?: Buffer): Promise<Response> {
    const config = surrealfsStorageConfig();
    if (!config) throw new Error('SurrealFS evidence storage is unconfigured');
    let response: Response;
    try {
      response = await fetch(config.baseUrl + path, {
        method,
        redirect: 'error',
        signal: AbortSignal.timeout(30_000),
        headers: {
          Authorization: `Basic ${Buffer.from(`openlist:${config.password}`).toString('base64')}`,
          'Content-Type': 'application/octet-stream',
          ...(method === 'PROPFIND' ? { Depth: '0' } : {}),
        },
        ...(data === undefined ? {} : { body: new Uint8Array(data) }),
      });
    } catch {
      throw new Error(`SurrealFS DAV ${method} transport failed`);
    }
    if (method !== 'GET' && method !== 'PROPFIND') await response.body?.cancel();
    return response;
  }

  private async failure(method: string, response: Response): Promise<Error> {
    if (!response.bodyUsed) await response.body?.cancel();
    // Never include response bodies, headers, credentials or content in diagnostics.
    return new Error(`SurrealFS DAV ${method} failed (HTTP ${response.status})`);
  }

  private async mkdir(path: string): Promise<void> {
    const response = await this.request('MKCOL', path);
    if (response.status === 405) {
      // Bridge returns 405 only when a path exists; verify it is a collection.
      const existing = await this.request('PROPFIND', path);
      if (existing.status !== 207) throw await this.failure('PROPFIND', existing);
      const xml = await existing.text();
      if (!/<(?:[A-Za-z][\w.-]*:)?collection\s*\//.test(xml)) {
        throw new Error('SurrealFS blob parent is not a collection');
      }
      return;
    }
    if (response.status !== 201 && response.status !== 204) throw await this.failure('MKCOL', response);
  }

  async put(companyId: string, byteHash: string, data: Buffer): Promise<{ storageRef: string; byteLength: number }> {
    if (!TENANT_RE.test(companyId) || !HASH_RE.test(byteHash)) throw new Error('Invalid SurrealFS content address');
    if (createHash('sha256').update(data).digest('hex') !== byteHash) throw new Error('byteHash does not match supplied bytes');
    const storageRef = `surrealfs://${companyId}/${byteHash}`;
    const existing = await this.head(storageRef);
    if (existing) {
      if (existing.byteLength !== data.length) throw new Error('SurrealFS content-address length conflict');
      await this.verifyStored(storageRef, byteHash, data.length);
      return { storageRef, byteLength: data.length };
    }
    await this.mkdir('/brain');
    await this.mkdir(`/brain/${companyId}`);
    const response = await this.request('PUT', this.path(storageRef), data);
    if (![200, 201, 204].includes(response.status)) throw await this.failure('PUT', response);
    await this.verifyStored(storageRef, byteHash, data.length);
    return { storageRef, byteLength: data.length };
  }

  private async verifyStored(storageRef: string, expectedHash: string, expectedLength: number): Promise<void> {
    const stream = await this.get(storageRef);
    const digest = createHash('sha256');
    let length = 0;
    for await (const chunk of stream) {
      length += (chunk as Buffer).length;
      digest.update(chunk as Buffer);
    }
    if (length !== expectedLength || digest.digest('hex') !== expectedHash) {
      throw new Error('SurrealFS stored bytes do not match content address');
    }
  }

  async get(storageRef: string): Promise<Readable> {
    const response = await this.request('GET', this.path(storageRef));
    if (response.status !== 200) throw await this.failure('GET', response);
    if (!response.body) throw new Error('SurrealFS DAV GET returned no stream');
    return Readable.fromWeb(response.body as import('node:stream/web').ReadableStream<Uint8Array>);
  }

  async head(storageRef: string): Promise<{ byteLength: number } | null> {
    const response = await this.request('HEAD', this.path(storageRef));
    if (response.status === 404) return null;
    if (response.status !== 200) throw await this.failure('HEAD', response);
    const raw = response.headers.get('content-length');
    if (raw === null || !/^\d+$/.test(raw) || !Number.isSafeInteger(Number(raw))) {
      throw new Error('SurrealFS DAV HEAD omitted valid byte length');
    }
    return { byteLength: Number(raw) };
  }

  async exists(storageRef: string): Promise<boolean> { return (await this.head(storageRef)) !== null; }

  async delete(storageRef: string): Promise<boolean> {
    const response = await this.request('DELETE', this.path(storageRef));
    if (response.status === 404) return false;
    if (![200, 204].includes(response.status)) throw await this.failure('DELETE', response);
    return true;
  }

  async probe(): Promise<void> {
    // Read-only owner-home check: validates auth, actual storage open and DAV collection response.
    const response = await this.request('PROPFIND', '');
    if (response.status !== 207) throw await this.failure('PROPFIND', response);
    const xml = await response.text();
    if (!/<(?:[A-Za-z][\w.-]*:)?collection\s*\//.test(xml)) throw new Error('SurrealFS DAV home is not a collection');
  }
}
