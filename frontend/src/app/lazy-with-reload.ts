const CHUNK_RELOAD_KEY = 'hitech_chunk_reload_attempted'

/**
 * Wraps a dynamic import() promise so that if a freshly deployed build replaces
 * an old hashed JS chunk, the browser automatically reloads once to grab the latest build.
 */
export async function withChunkReload<T>(importer: () => Promise<T>): Promise<T> {
  try {
    const mod = await importer()
    try {
      sessionStorage.removeItem(CHUNK_RELOAD_KEY)
    } catch {
      // Ignore storage errors in restricted browsing modes.
    }
    return mod
  } catch (error) {
    let alreadyReloaded = false
    try {
      alreadyReloaded = sessionStorage.getItem(CHUNK_RELOAD_KEY) === '1'
      if (!alreadyReloaded) {
        sessionStorage.setItem(CHUNK_RELOAD_KEY, '1')
      }
    } catch {
      // Ignore storage errors; fall through to rethrow.
    }
    if (!alreadyReloaded && typeof window !== 'undefined') {
      window.location.reload()
      return new Promise<T>(() => {})
    }
    throw error
  }
}
