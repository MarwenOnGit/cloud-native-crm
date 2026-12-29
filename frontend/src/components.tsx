import type { ReactNode } from 'react'
import { label } from './format'

export function Badge({ value, plain }: { value: string; plain?: boolean }) {
  return <span className={plain ? 'badge' : `badge badge-${value}`}>{label(value)}</span>
}

export function PageHeader({ title, children }: { title: ReactNode; children?: ReactNode }) {
  return (
    <header className="page-header">
      <h1>{title}</h1>
      <div className="actions">{children}</div>
    </header>
  )
}

export function Problem({ error, retry }: { error: Error; retry?: () => void }) {
  return (
    <div className="problem" role="alert">
      <span>{error.message}</span>
      {retry && <button onClick={retry}>Try again</button>}
    </div>
  )
}
