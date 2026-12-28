import { QueryClient } from '@tanstack/react-query'
import { ApiError } from './api-client'

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        refetchOnWindowFocus: false,
        retryDelay: (attemptIndex) => Math.min(2000 * 2 ** attemptIndex, 8000),
        retry: (failureCount, error) => {
          if (error instanceof ApiError) {
            if (
              error.kind === 'unauthorized' ||
              error.kind === 'forbidden' ||
              error.kind === 'not_found' ||
              error.kind === 'validation'
            ) {
              return false
            }
          }
          return failureCount < 2
        },
      },
      mutations: {
        retry: false,
      },
    },
  })
}
