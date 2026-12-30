// Each browser words a failed lazy page import differently.
const CHUNK_ERROR =
  /Failed to fetch dynamically imported module|error loading dynamically imported module|Importing a module script failed|Loading chunk [\w-]+ failed|ChunkLoadError/i

export const isChunkLoadError = (error) =>
  CHUNK_ERROR.test(`${error?.name || ""} ${error?.message || ""}`)
