import { createClient, type SupabaseClient } from '@supabase/supabase-js'
import { publicEnv } from './env'

let cachedClient: SupabaseClient | null = null

/**
 * Returns the browser Supabase Auth client, or null when public env values
 * are not configured (e.g., isolated tests or fresh local checkouts).
 *
 * Security boundary: use ONLY for Supabase Auth/session operations.
 * All business mutations go through FastAPI.
 */
export function getSupabaseClient(): SupabaseClient | null {
  if (!publicEnv.supabaseUrl || !publicEnv.supabasePublishableKey) {
    return null
  }
  if (!cachedClient) {
    cachedClient = createClient(
      publicEnv.supabaseUrl,
      publicEnv.supabasePublishableKey,
      {
        auth: {
          flowType: 'pkce',
          autoRefreshToken: true,
          persistSession: true,
          detectSessionInUrl: true,
        },
      }
    )
  }
  return cachedClient
}
