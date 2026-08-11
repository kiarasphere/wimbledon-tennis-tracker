import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  SERVICE_DEFAULT,
  SITE_DEFAULT,
  _resetForTests,
  initDatadog,
  isConfigured,
  readConfig,
  reportError,
  serviceName,
  type InitDatadogOptions,
} from './observability'

const observabilitySourcePath = join(dirname(fileURLToPath(import.meta.url)), 'observability.ts')

function mockSdk() {
  const calls = {
    rumInit: [] as Array<Record<string, unknown>>,
    logsInit: [] as Array<Record<string, unknown>>,
    errors: [] as Array<{ msg: string; ctx?: Record<string, unknown> }>,
    infos: [] as Array<{ msg: string; ctx?: Record<string, unknown> }>,
  }
  return {
    calls,
    datadogRum: {
      init: (cfg: Record<string, unknown>) => {
        calls.rumInit.push(cfg)
      },
    },
    datadogLogs: {
      init: (cfg: Record<string, unknown>) => {
        calls.logsInit.push(cfg)
      },
      logger: {
        info: (msg: string, ctx?: Record<string, unknown>) => {
          calls.infos.push({ msg, ctx })
        },
        error: (msg: string, ctx?: Record<string, unknown>) => {
          calls.errors.push({ msg, ctx })
        },
      },
    },
  }
}

describe('tennis-tracker Datadog browser observability', () => {
  beforeEach(() => {
    _resetForTests()
  })

  it('defaults service to tennis-tracker and site to us5', () => {
    const config = readConfig({})
    expect(config.service).toBe(SERVICE_DEFAULT)
    expect(config.service).toBe('tennis-tracker')
    expect(config.site).toBe(SITE_DEFAULT)
    expect(config.site).toBe('us5.datadoghq.com')
    expect(serviceName({})).toBe('tennis-tracker')
  })

  it('reads VITE_DD_ env vars from an override map', () => {
    const config = readConfig({
      VITE_DD_APPLICATION_ID: 'app-1',
      VITE_DD_CLIENT_TOKEN: 'token-1',
      VITE_DD_SERVICE: 'tennis-tracker',
      VITE_DD_ENV: 'staging',
      VITE_DD_SITE: 'us5.datadoghq.com',
    })
    expect(config.applicationId).toBe('app-1')
    expect(config.clientToken).toBe('token-1')
    expect(config.env).toBe('staging')
    expect(isConfigured(config)).toBe(true)
  })

  it('is not configured without credentials', () => {
    expect(isConfigured(readConfig({}))).toBe(false)
    const result = initDatadog({ env: {}, silentSkip: true })
    expect(result.initialized).toBe(false)
    expect(result.reason).toBe('missing-credentials-or-disabled')
  })

  it('initializes RUM + logs with unified service tags', () => {
    const { datadogRum, datadogLogs, calls } = mockSdk()
    const result = initDatadog({
      env: {
        VITE_DD_APPLICATION_ID: 'app-id',
        VITE_DD_CLIENT_TOKEN: 'client-token',
        VITE_DD_SERVICE: 'tennis-tracker',
        VITE_DD_ENV: 'dev',
        VITE_DD_VERSION: '1.2.3',
        VITE_DD_SITE: 'us5.datadoghq.com',
      },
      datadogRum,
      datadogLogs,
    } as InitDatadogOptions)

    expect(result.initialized).toBe(true)
    expect(calls.rumInit).toHaveLength(1)
    expect(calls.logsInit).toHaveLength(1)
    expect(calls.rumInit[0]?.service).toBe('tennis-tracker')
    expect(calls.rumInit[0]?.site).toBe('us5.datadoghq.com')
    expect(calls.rumInit[0]?.applicationId).toBe('app-id')
    expect(calls.logsInit[0]?.service).toBe('tennis-tracker')
    expect(calls.logsInit[0]?.forwardErrorsToLogs).toBe(true)
    expect(calls.infos.length).toBeGreaterThanOrEqual(1)
  })

  it('is idempotent', () => {
    const { datadogRum, datadogLogs, calls } = mockSdk()
    const opts = {
      env: {
        VITE_DD_APPLICATION_ID: 'app-id',
        VITE_DD_CLIENT_TOKEN: 'client-token',
      },
      datadogRum,
      datadogLogs,
      silentSkip: true,
    } as InitDatadogOptions
    expect(initDatadog(opts).initialized).toBe(true)
    expect(initDatadog(opts).reason).toBe('already-initialized')
    expect(calls.rumInit).toHaveLength(1)
  })

  it('reportError tags service and uses browser logger', () => {
    const { datadogRum, datadogLogs, calls } = mockSdk()
    initDatadog({
      env: {
        VITE_DD_APPLICATION_ID: 'app-id',
        VITE_DD_CLIENT_TOKEN: 'client-token',
      },
      datadogRum,
      datadogLogs,
      emitStartupLog: false,
    } as InitDatadogOptions)
    expect(reportError('boom', { source: 'test' })).toBe(true)
    expect(calls.errors).toHaveLength(1)
    expect(calls.errors[0]?.msg).toBe('boom')
    expect(calls.errors[0]?.ctx?.service).toBe('tennis-tracker')
  })

  it('sources use static import.meta.env.VITE_DD_* reads (Vite inlining)', () => {
    const source = readFileSync(observabilitySourcePath, 'utf8')
    const codeOnly = source
      .replace(/\/\*[\s\S]*?\*\//g, '')
      .replace(/^\s*\/\/.*$/gm, '')

    expect(codeOnly).toMatch(/import\.meta\.env\.VITE_DD_APPLICATION_ID/)
    expect(codeOnly).toMatch(/import\.meta\.env\.VITE_DD_CLIENT_TOKEN/)
    // Regression: gating on typeof process breaks bundler inlining patterns.
    expect(/typeof process\s*!==\s*['"]undefined['"]/.test(codeOnly)).toBe(false)
    expect(/typeof process\s*===\s*['"]undefined['"]/.test(codeOnly)).toBe(false)
  })

  it('exposes a manual verification helper on window after init', () => {
    const { datadogRum, datadogLogs, calls } = mockSdk()
    initDatadog({
      env: {
        VITE_DD_APPLICATION_ID: 'app-id',
        VITE_DD_CLIENT_TOKEN: 'client-token',
      },
      datadogRum,
      datadogLogs,
      emitStartupLog: false,
    } as InitDatadogOptions)
    expect(typeof window.__tennisTrackerReportError).toBe('function')
    window.__tennisTrackerReportError?.('manual boom')
    expect(calls.errors[0]?.msg).toBe('manual boom')
  })

  it('does not throw when credentials are missing in tests', () => {
    const info = vi.spyOn(console, 'info').mockImplementation(() => {})
    try {
      const result = initDatadog({ env: {}, silentSkip: true })
      expect(result.initialized).toBe(false)
      expect(info).not.toHaveBeenCalled()
    } finally {
      info.mockRestore()
    }
  })
})
