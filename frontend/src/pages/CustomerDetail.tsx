import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { useParams } from 'react-router'
import { request, type Customer } from '../api'
import { Badge, PageHeader, Problem } from '../components'
import { formatDay } from '../format'
import { RecordDialog } from '../RecordDialog'
import { ResourceList } from '../ResourceList'
import { activities, contacts, customers, deals } from '../resources'

export function CustomerDetail() {
  const { id = '' } = useParams()
  const [editing, setEditing] = useState(false)
  const { data, error, refetch } = useQuery({
    queryKey: ['customers', 'one', id],
    queryFn: () => request<Customer>(`customers/${encodeURIComponent(id)}`),
  })

  return (
    <>
      {error && <Problem error={error} retry={refetch} />}
      {data && (
        <>
          <PageHeader
            title={
              <>
                {data.name} <Badge value={data.archived_at ? 'archived' : data.status} />
              </>
            }
          >
            {!data.archived_at && <button onClick={() => setEditing(true)}>Edit customer</button>}
          </PageHeader>
          <dl className="profile">
            {(
              [
                ['Email', data.email],
                ['Phone', data.phone],
                ['Interest', data.industry],
                ['Delivery address', [data.address, data.city, data.country].filter(Boolean).join(', ')],
                ['Customer since', formatDay(data.created_at.slice(0, 10))],
                ['Notes', data.notes],
              ] as const
            ).map(([term, value]) => (
              <div key={term}>
                <dt>{term}</dt>
                <dd>{value || '–'}</dd>
              </div>
            ))}
          </dl>
          {editing && (
            <RecordDialog config={customers} record={data} onClose={() => setEditing(false)} />
          )}
        </>
      )}
      <ResourceList key={`c${id}`} config={contacts} customerId={id} />
      <ResourceList key={`d${id}`} config={deals} customerId={id} />
      <ResourceList key={`a${id}`} config={activities} customerId={id} />
    </>
  )
}
