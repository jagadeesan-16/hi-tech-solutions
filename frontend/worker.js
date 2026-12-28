const API_ORIGIN = 'https://hitech-solutions-api.onrender.com'

export default {
  // Static assets are served directly by Cloudflare's edge (no run_worker_first).
  // This fetch handler exists only as a fallback alongside the ASSETS binding.
  async fetch(request, env) {
    return env.ASSETS.fetch(request)
  },

  // Free Cloudflare Cron Trigger (every 10 minutes) keeps Render Free awake 24/7
  // and pings /api/v1/ready once an hour to keep Supabase PostgreSQL active.
  async scheduled(controller, _env, ctx) {
    const isHourlyDbPing = new Date(controller.scheduledTime).getUTCMinutes() < 10
    const targetUrl = isHourlyDbPing
      ? `${API_ORIGIN}/api/v1/ready`
      : `${API_ORIGIN}/api/v1/health`

    ctx.waitUntil(
      (async () => {
        try {
          const res = await fetch(targetUrl, {
            method: 'GET',
            headers: { 'User-Agent': 'hitech-keepalive-worker/1.0' },
            signal: AbortSignal.timeout(25_000),
          })
          console.log(`Keep-alive ${targetUrl} -> HTTP ${res.status}`)
        } catch (err) {
          console.warn(`Keep-alive ${targetUrl} failed:`, err instanceof Error ? err.message : String(err))
        }
      })()
    )
  },
}
