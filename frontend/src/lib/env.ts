import { z } from 'zod'

const publicEnvSchema = z.object({
  VITE_APP_ENV: z.enum(['development', 'uat', 'production']).default('development'),
  VITE_API_BASE_URL: z.string().url().default('http://localhost:8000/api/v1'),
  VITE_SUPABASE_URL: z.string().url().optional().or(z.literal('')),
  VITE_SUPABASE_PUBLISHABLE_KEY: z.string().optional().or(z.literal('')),
})

const parsed = publicEnvSchema.safeParse(import.meta.env)

export const publicEnv = parsed.success
  ? {
      appEnv: parsed.data.VITE_APP_ENV,
      apiBaseUrl: parsed.data.VITE_API_BASE_URL.replace(/\/+$/, ''),
      supabaseUrl: parsed.data.VITE_SUPABASE_URL || null,
      supabasePublishableKey: parsed.data.VITE_SUPABASE_PUBLISHABLE_KEY || null,
    }
  : {
      appEnv: 'development' as const,
      apiBaseUrl: 'http://localhost:8000/api/v1',
      supabaseUrl: null,
      supabasePublishableKey: null,
    }
