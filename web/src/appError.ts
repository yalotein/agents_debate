// The application error boundary (design 33 section 7.16): an error no page handled replaces the
// page with the error page, which offers Try again.
import { ref } from 'vue'
import { ApiError } from './api/client'

export const appError = ref<ApiError | null>(null)

export function fail(error: unknown): void {
  appError.value = error instanceof ApiError ? error : new ApiError('INTERNAL_ERROR', '')
  if (!(error instanceof ApiError)) console.error(error)
}
