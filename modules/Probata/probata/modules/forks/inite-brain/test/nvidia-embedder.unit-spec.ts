import OpenAI from 'openai';
import { ConfigService } from '@nestjs/config';
import { NvidiaEmbedderProvider } from '../src/ai/embedder/nvidia-embedder.provider';
import { declaredSpace, embeddingSpaceId, spacesCompatible } from '../src/ai/embedder/embedding-space';
import { EmbedderService } from '../src/ai/embedder.service';
import { validateEnv } from '../src/common/env-validation';

const space = declaredSpace('nvidia');
const vector = () => [3, 4, ...new Array(space.dim - 2).fill(0)];
const response = (values = vector()) => ({ data: [{ index: 0, embedding: values }] });

function setup() {
  const create = jest.fn().mockResolvedValue(response());
  const provider = new NvidiaEmbedderProvider({
    client: { embeddings: { create } } as unknown as OpenAI,
    space,
    concurrency: 2,
  });
  return { create, provider };
}

describe('NVIDIA embeddings without network calls', () => {
  it('sends the declared model and query/passage roles, locally normalizing vectors', async () => {
    const { create, provider } = setup();
    expect((await provider.embed('query')).slice(0, 2)).toEqual([0.6, 0.8]);
    await provider.embedMany(['passage']);
    expect(create.mock.calls[0]![0]).toEqual({
      model: space.model, input: ['query'], input_type: 'query', truncate: 'END', encoding_format: 'float',
    });
    expect(create.mock.calls[1]![0].input_type).toBe('passage');
    expect(spacesCompatible(embeddingSpaceId(space), embeddingSpaceId(declaredSpace('openai')))).toBe(false);
    expect(spacesCompatible(embeddingSpaceId(space), embeddingSpaceId(declaredSpace('bge-m3')))).toBe(false);
  });

  it('restores batch order and short-circuits empty inputs', async () => {
    const { create, provider } = setup();
    create.mockResolvedValue({ data: [{ index: 1, embedding: vector() }, { index: 0, embedding: vector().map(v => -v) }] });
    const result = await provider.embedMany(['first', ' ', 'second']);
    expect(result[0]![0]).toBe(-0.6);
    expect(result[1]).toEqual(new Array(space.dim).fill(0));
    expect(result[2]![0]).toBe(0.6);
    create.mockClear();
    await provider.embedMany([' ']);
    expect(create).not.toHaveBeenCalled();
  });

  it.each([
    { data: [] },
    response([1]),
    response(new Array(space.dim).fill(0)),
    response([NaN, ...vector().slice(1)]),
    { data: [{ index: 1, embedding: vector() }] },
    { data: [{ index: 0, embedding: vector() }, { index: 0, embedding: vector() }] },
  ])('rejects malformed response %# instead of persisting it', async (bad) => {
    const { create, provider } = setup();
    create.mockResolvedValue(bad);
    await expect(provider.embedMany(bad.data.length === 2 ? ['a', 'b'] : ['a'])).rejects.toThrow('NVIDIA embedding');
  });

  it('keeps query and passage cache entries separate while retaining write guards', async () => {
    const { create, provider } = setup();
    const service = new EmbedderService(new ConfigService({ EMBEDDER_PROVIDER: 'nvidia', NVIDIA_API_KEY: 'nvapi-test' }));
    // Replace only the SDK-bearing provider with a stubbed equivalent; no HTTP calls.
    Object.assign(service, { primary: provider });
    await service.embed('same');
    await service.embedForWrite('same');
    await service.embedForWrite('same');
    await service.embed('same');
    expect(create.mock.calls.map(call => call[0].input_type)).toEqual(['query', 'passage']);
    expect(service.primaryDimensions()).toBe(space.dim);
    expect(service.primarySpaceId()).toBe(embeddingSpaceId(space));
  });

  it('requires a separate NVIDIA key and rejects another embedding endpoint', () => {
    const env = { SURREALDB_URL: 'https://db.invalid/rpc', SURREALDB_USERNAME: 'test', SURREALDB_PASSWORD: 'test', OPENAI_API_KEY: 'sk-or-test', EMBEDDER_PROVIDER: 'nvidia' };
    expect(() => validateEnv(env)).toThrow('NVIDIA_API_KEY');
    expect(() => validateEnv({ ...env, NVIDIA_API_KEY: 'nvapi-test' })).not.toThrow();
    expect(() => validateEnv({ ...env, NVIDIA_API_KEY: 'nvapi-test', NVIDIA_BASE_URL: 'https://other.invalid' })).toThrow('NVIDIA_BASE_URL');
  });

  it('propagates NVIDIA failure without trying another provider', async () => {
    const { create, provider } = setup();
    create.mockRejectedValue(new Error('unavailable'));
    await expect(provider.embed('query')).rejects.toThrow('unavailable');
    expect(create).toHaveBeenCalledTimes(1);
  });
});
