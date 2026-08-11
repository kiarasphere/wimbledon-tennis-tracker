/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_DD_APPLICATION_ID?: string
  readonly VITE_DD_CLIENT_TOKEN?: string
  readonly VITE_DD_SITE?: string
  readonly VITE_DD_SERVICE?: string
  readonly VITE_DD_ENV?: string
  readonly VITE_DD_VERSION?: string
  readonly VITE_DD_SESSION_SAMPLE_RATE?: string
  readonly VITE_DD_RUM_ENABLED?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

interface Window {
  __tennisTrackerReportError?: (message?: string) => void
}
