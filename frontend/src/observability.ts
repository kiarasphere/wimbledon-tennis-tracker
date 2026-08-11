/**
 * Datadog Browser RUM + Logs for Tennis Tracker (Vite/React).
 *
 * Service: tennis-tracker (same as backend APM)
 * Site: us5.datadoghq.com
 *
 * IMPORTANT: read `import.meta.env.VITE_DD_*` via static member access so Vite
 * can inline values at build time. Do not gate on `typeof process !== 'undefined'`
 * or read env via dynamic key lookup — that breaks bundler replacement.
 */

import { datadogLogs } from '@datadog/browser-logs'
import { datadogRum } from '@datadog/browser-rum'

export const SERVICE_DEFAULT = 'tennis-tracker'
export const SITE_DEFAULT = 'us5.datadoghq.com'
export const ENV_DEFAULT = 'dev'
export const VERSION_DEFAULT = '1.0.0'

type EnvMap = Record<string, string | undefined>

export type DatadogBrowserConfig = {
  applicationId?: string
  clientToken?: string
  site: string
  service: string
  env: string
  version: string
  sessionSampleRate: number
  enabled: boolean
}

/** Minimal SDK surfaces used by init/report (real SDK or test doubles). */
export type RumLike = { init: (config: never) => void }
export type LogsLike = {
  init: (config: never) => void
  logger: {
    info: (message: string, context?: object) => void
    error: (message: string, context?: object) => void
  }
}

export type InitDatadogOptions = {
  env?: EnvMap
  config?: Partial<DatadogBrowserConfig>
  datadogRum?: RumLike
  datadogLogs?: LogsLike
  emitStartupLog?: boolean
  silentSkip?: boolean
}

let _initialized = false
let _logs: LogsLike | null = null

function nonEmpty(...values: Array<string | undefined>): string | undefined {
  for (const value of values) {
    if (value != null && String(value).trim() !== '') {
      return String(value).trim()
    }
  }
  return undefined
}

function firstNonEmpty(source: EnvMap, keys: string[]): string | undefined {
  for (const key of keys) {
    const value = source[key]
    if (value != null && String(value).trim() !== '') {
      return String(value).trim()
    }
  }
  return undefined
}

function flagEnabled(raw: string | undefined, defaultValue = true): boolean {
  if (raw == null || String(raw).trim() === '') {
    return defaultValue
  }
  return !['0', 'false', 'no', 'off'].includes(String(raw).trim().toLowerCase())
}

export function readConfig(env?: EnvMap): DatadogBrowserConfig {
  if (env) {
    return {
      applicationId: firstNonEmpty(env, [
        'VITE_DD_APPLICATION_ID',
        'DD_APPLICATION_ID',
        'DD_RUM_APPLICATION_ID',
      ]),
      clientToken: firstNonEmpty(env, [
        'VITE_DD_CLIENT_TOKEN',
        'DD_CLIENT_TOKEN',
        'DD_RUM_CLIENT_TOKEN',
      ]),
      site: firstNonEmpty(env, ['VITE_DD_SITE', 'DD_SITE']) || SITE_DEFAULT,
      service: firstNonEmpty(env, ['VITE_DD_SERVICE', 'DD_SERVICE']) || SERVICE_DEFAULT,
      env: firstNonEmpty(env, ['VITE_DD_ENV', 'DD_ENV']) || ENV_DEFAULT,
      version: firstNonEmpty(env, ['VITE_DD_VERSION', 'DD_VERSION']) || VERSION_DEFAULT,
      sessionSampleRate: Number(
        firstNonEmpty(env, ['VITE_DD_SESSION_SAMPLE_RATE', 'DD_SESSION_SAMPLE_RATE']) || 100,
      ),
      enabled: flagEnabled(firstNonEmpty(env, ['VITE_DD_RUM_ENABLED', 'DD_RUM_ENABLED']), true),
    }
  }

  // Static member access — required for Vite env inlining in the browser bundle.
  return {
    applicationId: nonEmpty(import.meta.env.VITE_DD_APPLICATION_ID),
    clientToken: nonEmpty(import.meta.env.VITE_DD_CLIENT_TOKEN),
    site: nonEmpty(import.meta.env.VITE_DD_SITE) || SITE_DEFAULT,
    service: nonEmpty(import.meta.env.VITE_DD_SERVICE) || SERVICE_DEFAULT,
    env: nonEmpty(import.meta.env.VITE_DD_ENV) || ENV_DEFAULT,
    version: nonEmpty(import.meta.env.VITE_DD_VERSION) || VERSION_DEFAULT,
    sessionSampleRate: Number(nonEmpty(import.meta.env.VITE_DD_SESSION_SAMPLE_RATE) || 100),
    enabled: flagEnabled(nonEmpty(import.meta.env.VITE_DD_RUM_ENABLED), true),
  }
}

export function serviceName(env?: EnvMap): string {
  return readConfig(env).service
}

export function isConfigured(config: DatadogBrowserConfig): boolean {
  return Boolean(config.enabled && config.applicationId && config.clientToken)
}

export function initDatadog(
  options: InitDatadogOptions = {},
): { initialized: boolean; config: DatadogBrowserConfig; reason?: string } {
  const config = { ...readConfig(options.env), ...options.config }

  if (_initialized) {
    return { initialized: true, config, reason: 'already-initialized' }
  }

  if (!isConfigured(config)) {
    if (!options.silentSkip && import.meta.env.DEV) {
      console.info(
        '[tennis-tracker] Datadog RUM skipped (set VITE_DD_APPLICATION_ID + VITE_DD_CLIENT_TOKEN). service=%s',
        config.service,
      )
    }
    return { initialized: false, config, reason: 'missing-credentials-or-disabled' }
  }

  const rum = (options.datadogRum ?? datadogRum) as RumLike
  const logs = (options.datadogLogs ?? datadogLogs) as LogsLike
  if (typeof rum.init !== 'function' || typeof logs.init !== 'function') {
    return { initialized: false, config, reason: 'sdk-unavailable' }
  }

  const common = {
    clientToken: config.clientToken as string,
    site: config.site,
    service: config.service,
    env: config.env,
    version: config.version,
    sessionSampleRate: Number.isFinite(config.sessionSampleRate) ? config.sessionSampleRate : 100,
  }

  rum.init({
    applicationId: config.applicationId as string,
    ...common,
    trackResources: true,
    trackLongTasks: true,
    trackUserInteractions: true,
    defaultPrivacyLevel: 'mask-user-input',
  } as never)

  logs.init({
    ...common,
    forwardErrorsToLogs: true,
    forwardConsoleLogs: ['error'],
    sessionSampleRate: common.sessionSampleRate,
  } as never)

  _logs = logs
  _initialized = true

  if (options.emitStartupLog !== false) {
    logs.logger.info('tennis-tracker Datadog browser instrumentation initialized', {
      service: config.service,
      env: config.env,
      version: config.version,
      site: config.site,
    })
  }

  if (typeof window !== 'undefined') {
    window.__tennisTrackerReportError = (message = 'tennis-tracker verification error') => {
      reportError(String(message), { source: 'manual' })
    }
  }

  return { initialized: true, config }
}

export function reportError(message: string, context: Record<string, unknown> = {}): boolean {
  if (_logs) {
    _logs.logger.error(message, {
      service: serviceName(),
      ...context,
    })
    return true
  }
  return false
}

/** Test-only reset — do not call from application code. */
export function _resetForTests(): void {
  _initialized = false
  _logs = null
  if (typeof window !== 'undefined') {
    delete window.__tennisTrackerReportError
  }
}
