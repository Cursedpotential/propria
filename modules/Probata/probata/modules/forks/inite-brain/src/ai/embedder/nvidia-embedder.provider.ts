import OpenAI from 'openai';
import { Semaphore } from '../../common/semaphore';
import { getAbortSignal } from '../../common/request-context';
import type { EmbedderProvider } from './embedder-provider.interface';
import { providerIdOf, type EmbeddingSpaceConfig } from './embedding-space';

export interface NvidiaEmbedderConfig {
  client: OpenAI;
  space: EmbeddingSpaceConfig;
  concurrency: number;
}

/**
 * Embed NVIDIA retrieval queries and passages in a declared, locally L2-normalized space.
 * Inputs are text and retrieval role; outputs are validated dense vectors in input order.
 * Calls only the supplied NVIDIA client and never falls back to another model or provider.
 */
export class NvidiaEmbedderProvider implements EmbedderProvider {
  readonly providerId: string;
  private readonly limiter: Semaphore;

  constructor(private readonly cfg: NvidiaEmbedderConfig) {
    this.providerId = providerIdOf(cfg.space);
    this.limiter = new Semaphore(cfg.concurrency);
  }

  /** Return the declared model width. */
  getDimensions(): number {
    return this.cfg.space.dim;
  }

  /** Remote inference needs no local model warmup; request failures still propagate. */
  isReady(): boolean {
    return true;
  }

  /** Embed a retrieval query; use embedForRole for stored passages. */
  async embed(text: string): Promise<number[]> {
    return this.embedForRole(text, 'query');
  }

  /** Embed a passage batch, including deterministic zero vectors for empty inputs. */
  async embedMany(texts: string[]): Promise<number[][]> {
    return this.embedManyForRole(texts, 'passage');
  }

  /** Embed one input under the specified asymmetric retrieval role. */
  async embedForRole(text: string, role: 'query' | 'passage'): Promise<number[]> {
    return (await this.embedManyForRole([text], role))[0]!;
  }

  /**
   * Send bounded batches to NVIDIA, validate response indices/widths, and normalize locally.
   * Truncation matches the existing Propria NIM adapter (END); original source is untouched.
   */
  async embedManyForRole(texts: string[], role: 'query' | 'passage'): Promise<number[][]> {
    const out = texts.map(() => new Array<number>(this.cfg.space.dim).fill(0));
    const indices = texts.flatMap((text, i) => (text.trim() ? [i] : []));
    for (let start = 0; start < indices.length; start += 16) {
      const batch = indices.slice(start, start + 16);
      const response = await this.limiter.run(() =>
        this.cfg.client.embeddings.create(
          {
            model: this.cfg.space.model,
            input: batch.map((index) => texts[index]!.trim()),
            encoding_format: 'float',
            // NVIDIA extends the OpenAI embedding body with these fields.
            ...({ input_type: role, truncate: 'END' } as Record<string, string>),
          },
          { signal: getAbortSignal() },
        ),
      );
      if (response.data.length !== batch.length) throw new Error('NVIDIA embedding count mismatch');
      const seen = new Set<number>();
      for (const item of response.data) {
        if (!Number.isInteger(item.index) || item.index < 0 || item.index >= batch.length || seen.has(item.index)) {
          throw new Error('NVIDIA embedding response has invalid or duplicate index');
        }
        seen.add(item.index);
        const vector = item.embedding;
        if (vector.length !== this.cfg.space.dim || vector.some((value) => !Number.isFinite(value))) {
          throw new Error('NVIDIA embedding response has invalid width or values');
        }
        const norm = Math.hypot(...vector);
        if (!Number.isFinite(norm) || norm === 0) throw new Error('NVIDIA embedding response has invalid norm');
        out[batch[item.index]!] = vector.map((value) => value / norm);
      }
    }
    return out;
  }
}
