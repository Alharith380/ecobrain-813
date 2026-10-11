import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

/**
 * Data loading with the failure state rendered honestly.
 *
 * A failed request shows the guardrail id and rule rather than a generic error.
 * If the API refuses to publish a figure, that refusal is the most informative
 * thing on the screen and it should be the first thing a reader sees.
 */
export function useApi<T>(path: string): {
  data: T | null
  error: string | null
  loading: boolean
} {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    const run = async () => {
      try {
        const res = await fetch(`/api${path}`, { headers: { Accept: 'application/json' } })
        if (!res.ok) {
          let msg = `${res.status} ${res.statusText}`
          try {
            const b = (await res.json()) as {
              error?: string
              guardrail?: string
              rule?: string
              detail?: string
              problems?: string[]
            }
            if (b.guardrail) {
              msg = `GUARDRAIL ${b.guardrail}\n${b.rule ?? ''}\n\n${b.detail ?? b.error ?? ''}`
            } else if (b.problems?.length) {
              msg = `${b.error ?? 'contract_violation'}\n\n${b.problems.join('\n')}`
            } else if (b.error) {
              msg = b.error
            }
          } catch {
            /* the response had no JSON body; the status line is all we have */
          }
          throw new Error(msg)
        }
        const json = (await res.json()) as T
        if (!cancelled) setData(json)
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    run()
    return () => {
      cancelled = true
    }
  }, [path])

  return { data, error, loading }
}

export function Loading({ what }: { what: string }) {
  return <div className="loading">Loading {what}…</div>
}

export function ErrorBox({ error }: { error: string }) {
  return (
    <div className="error-box">
      <strong>The API refused to serve this view.</strong>
      <pre>{error}</pre>
      <p className="small muted" style={{ marginTop: 10, marginBottom: 0 }}>
        This is the designed behaviour, not a crash. If the cause is a guardrail, the API
        declined to publish a figure the evidence does not support. If the cause is a contract
        violation, an artifact does not match <code>contracts/artifact_contracts.json</code>.
      </p>
    </div>
  )
}

/** Uniform three-state rendering so every page handles failure the same way. */
export function Async<T>({
  path,
  what,
  children,
}: {
  path: string
  what: string
  children: (data: T) => ReactNode
}) {
  const { data, error, loading } = useApi<T>(path)
  if (loading) return <Loading what={what} />
  if (error) return <ErrorBox error={error} />
  if (data === null) return <ErrorBox error="no payload returned" />
  return <>{children(data)}</>
}