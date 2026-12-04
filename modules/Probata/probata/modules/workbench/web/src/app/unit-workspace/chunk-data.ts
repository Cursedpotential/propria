import { getProfferPreviewContent } from "@/lib/api-client";
import { getContextPackage, type ContextPackageSnapshot } from "@/lib/context-package-client";
import { isHumanPreviewHandle } from "@/lib/human-context";

/** Read one exact package chunk page using its existing native or Proffer transport.
 * Inputs: selected handle, opaque continuation and abort signal. Output: existing chunk-card
 * DTO preserving all chunk fields and source/generation references. Effects: authenticated GETs
 * only. Dispatch by the declared handle contract; never retry against another store or source.
 */
export async function readWorkspaceChunks(
  handle: string,
  cursor: string,
  signal: AbortSignal
): Promise<ContextPackageSnapshot> {
  if (isHumanPreviewHandle(handle)) return getContextPackage(handle, "chunks", cursor, signal);
  const value = await getProfferPreviewContent(handle, "LIVE", undefined, cursor || undefined, 50, signal);
  const source = value.package;
  const generation = value.chunk_generation;
  if (!source.source_version_ref || value.attempt.source_version_ref !== source.source_version_ref) {
    throw new Error("Chunk reader returned inconsistent source versions.");
  }
  if (value.chunks.length && !generation)
    throw new Error("Chunk reader returned chunks without their recorded generation.");
  return {
    package_ref: handle,
    source_ref: source.original_ref ?? "",
    source_version_ref: source.source_version_ref,
    source_type: source.declared_format,
    revision: generation?.generation_ref ?? value.attempt.projection_ref,
    metadata: { package: source, attempt: value.attempt, chunk_generation: generation },
    sections: [
      {
        id: "chunks",
        label: "Chunks",
        available: Boolean(generation),
        count: generation?.chunk_count ?? null,
        reason: generation
          ? null
          : "This source has no recorded chunk generation. Existing records are not newly processed chunks.",
      },
    ],
    items: value.chunks.map((chunk) => ({
      id: chunk.chunk_ref,
      kind: "chunk",
      label: `Chunk ${chunk.index + 1}`,
      fields: { ...chunk, chunk_generation: generation },
      source_refs: [
        {
          source_ref: source.original_ref,
          source_version_ref: source.source_version_ref,
          generation_ref: generation?.generation_ref,
          locator_ref: chunk.locator_ref,
          byte_start: chunk.byte_start,
          byte_end: chunk.byte_end,
        },
      ],
      edges: [],
      review_state: "unreviewed",
      revision: generation?.generation_ref ?? value.attempt.projection_ref,
      capabilities: [],
    })),
    next_cursor: value.next_chunk_cursor,
  };
}
