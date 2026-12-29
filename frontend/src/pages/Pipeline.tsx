import { useState } from 'react'
import { Link } from 'react-router'
import { useCustomerNames, useList, useSave, type Deal } from '../api'
import { PageHeader, Problem } from '../components'
import { formatDay, formatMoney, label } from '../format'
import { RecordDialog } from '../RecordDialog'
import { deals, STAGES } from '../resources'

function Column({ stage, onEdit }: { stage: string; onEdit: (deal: Deal) => void }) {
  const { data, error, refetch } = useList<Deal>('deals', { stage, limit: 50 })
  const names = useCustomerNames(data?.items)
  const move = useSave('deals')
  return (
    <section className="column" aria-label={label(stage)}>
      <h2>
        {label(stage)} <span className="muted">{data?.total}</span>
      </h2>
      {error && <Problem error={error} retry={refetch} />}
      {move.error && <Problem error={move.error} />}
      {data?.items.map((deal) => (
        <article key={deal.id} className="card">
          <button className="link" onClick={() => onEdit(deal)}>
            {deal.title}
          </button>
          <strong>{formatMoney(deal.value)}</strong>
          <Link to={`/customers/${deal.customer_id}`}>
            {names.get(deal.customer_id) ?? 'View customer'}
          </Link>
          {deal.expected_close_date && (
            <small className="muted">Closes {formatDay(deal.expected_close_date)}</small>
          )}
          <select
            aria-label={`Stage of ${deal.title}`}
            value={deal.stage}
            disabled={move.isPending}
            onChange={(e) => move.mutate({ id: deal.id, values: { stage: e.target.value } })}
          >
            {STAGES.map((s) => (
              <option key={s} value={s}>
                {label(s)}
              </option>
            ))}
          </select>
        </article>
      ))}
      {data?.total === 0 && <p className="muted">No deals</p>}
      {data && data.total > data.items.length && (
        <small className="muted">
          Newest {data.items.length} of {data.total}. See all in the list.
        </small>
      )}
    </section>
  )
}

export function Pipeline() {
  const [editing, setEditing] = useState<Deal | 'new' | null>(null)
  return (
    <>
      <PageHeader title="Sales pipeline">
        <Link to="/deals/list">View as list</Link>
        <button className="primary" onClick={() => setEditing('new')}>
          New deal
        </button>
      </PageHeader>
      <div className="board">
        {STAGES.map((stage) => (
          <Column key={stage} stage={stage} onEdit={setEditing} />
        ))}
      </div>
      {editing && (
        <RecordDialog
          config={deals}
          record={editing === 'new' ? undefined : editing}
          onClose={() => setEditing(null)}
        />
      )}
    </>
  )
}
