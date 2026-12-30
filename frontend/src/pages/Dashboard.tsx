import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { request, useCustomerNames, type Dashboard as Data } from '../api'
import { Badge, PageHeader, Problem } from '../components'
import { formatCompact, formatMoment, formatMoney, label } from '../format'

export function Tile({ name, value, note }: { name: string; value?: string | number; note?: string }) {
  return (
    <div className="tile">
      <span>{name}</span>
      <strong>{value ?? '–'}</strong>
      <small>{value === undefined ? 'Unavailable' : note}</small>
    </div>
  )
}

interface Row {
  name: string
  value: number
}

export function BarPanel({
  title,
  rows,
  unit,
  format,
  tick,
}: {
  title: string
  rows?: Row[]
  unit: string
  format: (value: number) => string
  tick: (value: number) => string
}) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      {!rows ? (
        <p className="empty">This data is unavailable right now.</p>
      ) : (
        <>
          <ResponsiveContainer width="100%" height={48 + rows.length * 44}>
            <BarChart data={rows} layout="vertical" margin={{ right: 56 }} accessibilityLayer>
              <CartesianGrid horizontal={false} stroke="var(--grid)" />
              <XAxis
                type="number"
                tickFormatter={tick}
                allowDecimals={false}
                stroke="var(--axis)"
                tick={{ fill: 'var(--muted)', fontSize: 12 }}
              />
              <YAxis
                type="category"
                dataKey="name"
                width={112}
                tickLine={false}
                stroke="var(--axis)"
                tick={{ fill: 'var(--muted)', fontSize: 13 }}
              />
              <Tooltip
                cursor={{ fill: 'var(--hover)' }}
                formatter={(value) => [format(Number(value)), unit]}
                contentStyle={{
                  background: 'var(--surface)',
                  border: '1px solid var(--border)',
                  borderRadius: 8,
                }}
                itemStyle={{ color: 'var(--ink)' }}
              />
              <Bar dataKey="value" fill="var(--series)" barSize={20} radius={[0, 4, 4, 0]} isAnimationActive={false}>
                <LabelList
                  dataKey="value"
                  position="right"
                  formatter={(value) => tick(Number(value))}
                  fill="var(--ink)"
                  fontSize={12}
                />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
          <details>
            <summary>Show as table</summary>
            <table>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.name}>
                    <th scope="row">{row.name}</th>
                    <td className="numeric">{format(row.value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      )}
    </section>
  )
}

export function Dashboard() {
  const { data, error, refetch } = useQuery({
    queryKey: ['dashboard'],
    queryFn: () => request<Data>('dashboard'),
    refetchInterval: 30_000,
  })
  const names = useCustomerNames(data?.recent_activities ?? [])
  if (!data)
    return (
      <>
        <PageHeader title="Dashboard" />
        {error ? <Problem error={error} retry={refetch} /> : <p className="muted">Loading…</p>}
      </>
    )

  const { customers, deals, activities } = data
  return (
    <>
      <PageHeader title="Dashboard" />
      {error && <Problem error={error} retry={refetch} />}
      {data.unavailable.length > 0 && (
        <Problem
          error={new Error(`Unavailable: ${data.unavailable.join(', ').replaceAll('_', ' ')}`)}
          retry={refetch}
        />
      )}
      <div className="tiles">
        <Tile name="Customers" value={customers?.total} note={`${customers?.by_status.active} buyers`} />
        <Tile name="Open orders" value={deals?.active} note="Not delivered or cancelled yet" />
        <Tile
          name="Value of open orders"
          value={deals && formatMoney(deals.pipeline_value) || undefined}
          note={deals ? `${formatMoney(deals.won_value)} delivered` : undefined}
        />
        <Tile
          name="Delivered"
          value={deals ? (deals.win_rate === null ? '–' : `${Math.round(deals.win_rate * 100)}%`) : undefined}
          note="Of finished orders"
        />
        <Tile
          name="Planned activities"
          value={activities?.planned}
          note={`${activities?.overdue} overdue`}
        />
      </div>
      <div className="panels">
        <BarPanel
          title="Order value by status (TND)"
          unit="Value"
          rows={deals?.by_stage.map((s) => ({
            name: `${label(s.stage)} (${s.count})`,
            value: Number(s.value),
          }))}
          format={formatMoney}
          tick={formatCompact}
        />
        <BarPanel
          title="Customers by status"
          unit="Customers"
          rows={
            customers
              ? Object.entries(customers.by_status).map(([s, value]) => ({ name: label(s), value }))
              : undefined
          }
          format={String}
          tick={String}
        />
      </div>
      <section className="panel">
        <h2>Recent activities</h2>
        {data.recent_activities?.length === 0 && <p className="empty">No activities yet.</p>}
        {!data.recent_activities && <p className="empty">This data is unavailable right now.</p>}
        <ul className="feed">
          {data.recent_activities?.map((a) => (
            <li key={a.id}>
              <Badge value={a.type} plain />
              <span>{a.subject}</span>
              <Link to={`/customers/${a.customer_id}`}>
                {names.get(a.customer_id) ?? 'View customer'}
              </Link>
              <time dateTime={a.due_at}>{formatMoment(a.due_at)}</time>
              <Badge value={a.status} />
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}
