import { useState } from 'react'
import { Link } from 'react-router'
import { useCustomerNames, useList, useRemove, type Entity } from './api'
import { Problem } from './components'
import { label } from './format'
import { RecordDialog } from './RecordDialog'
import type { Config } from './resources'

const PAGE = 20

export function ResourceList<T extends Entity>({
  config,
  customerId,
}: {
  config: Config<T>
  customerId?: string
}) {
  const [q, setQ] = useState('')
  const [filter, setFilter] = useState('')
  const [offset, setOffset] = useState(0)
  const [editing, setEditing] = useState<T | 'new' | null>(null)
  const { data, error, refetch } = useList<T>(config.resource, {
    q,
    customer_id: customerId,
    limit: PAGE,
    offset,
    ...(config.filter && { [config.filter.name]: filter }),
  })
  const remove = useRemove(config.resource)
  const showCustomer = config.resource !== 'customers' && !customerId
  const names = useCustomerNames(
    showCustomer ? (data?.items as unknown as { customer_id: string }[]) : [],
  )
  const Heading = customerId ? 'h2' : 'h1'

  function confirmRemove(record: T) {
    if (!confirm(`${config.removeLabel} ${config.title(record)}? ${config.removeWarning}`)) return
    remove.mutate(record.id, {
      // Do not stay on a page that no longer exists
      onSuccess: () => data?.items.length === 1 && setOffset(Math.max(0, offset - PAGE)),
    })
  }

  return (
    <section>
      <header className="page-header">
        <Heading>{config.plural}</Heading>
        <div className="actions">
          {config.search && !customerId && (
            <input
              type="search"
              aria-label={`Search ${config.plural.toLowerCase()}`}
              placeholder={config.search}
              value={q}
              onChange={(e) => {
                setQ(e.target.value)
                setOffset(0)
              }}
            />
          )}
          {config.filter && !customerId && (
            <select
              aria-label={`Filter by ${config.filter.name}`}
              value={filter}
              onChange={(e) => {
                setFilter(e.target.value)
                setOffset(0)
              }}
            >
              <option value="">Any {config.filter.name}</option>
              {config.filter.options.map((option) => (
                <option key={option} value={option}>
                  {label(option)}
                </option>
              ))}
            </select>
          )}
          <button className="primary" onClick={() => setEditing('new')}>
            New {config.singular}
          </button>
        </div>
      </header>

      {error && <Problem error={error} retry={refetch} />}
      {remove.error && <Problem error={remove.error} />}
      {!data && !error && <p className="muted">Loading…</p>}
      {data?.total === 0 && (
        <p className="empty">
          {q || filter
            ? `No ${config.plural.toLowerCase()} match this search.`
            : `No ${config.plural.toLowerCase()} yet.`}
        </p>
      )}
      {data && data.items.length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {config.columns.map((c) => (
                  <th key={c.header} className={c.numeric ? 'numeric' : undefined}>
                    {c.header}
                  </th>
                ))}
                {showCustomer && <th>Customer</th>}
                <th>
                  <span className="sr-only">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((record) => {
                const owner = (record as unknown as { customer_id: string }).customer_id
                return (
                  <tr key={record.id}>
                    {config.columns.map((c) => (
                      <td key={c.header} className={c.numeric ? 'numeric' : undefined}>
                        {c.cell(record) || <span className="muted">–</span>}
                      </td>
                    ))}
                    {showCustomer && (
                      <td>
                        <Link to={`/customers/${owner}`}>{names.get(owner) ?? 'View customer'}</Link>
                      </td>
                    )}
                    <td className="row-actions">
                      <button
                        aria-label={`Edit ${config.title(record)}`}
                        onClick={() => setEditing(record)}
                      >
                        Edit
                      </button>
                      <button
                        aria-label={`${config.removeLabel} ${config.title(record)}`}
                        onClick={() => confirmRemove(record)}
                      >
                        {config.removeLabel}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {data && data.total > PAGE && (
        <nav className="pager" aria-label={`${config.plural} pages`}>
          <button disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>
            Previous
          </button>
          <span>
            {offset + 1}–{Math.min(offset + PAGE, data.total)} of {data.total}
          </span>
          <button disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>
            Next
          </button>
        </nav>
      )}
      {editing && (
        <RecordDialog
          config={config}
          record={editing === 'new' ? undefined : editing}
          customerId={customerId}
          onClose={() => setEditing(null)}
        />
      )}
    </section>
  )
}
