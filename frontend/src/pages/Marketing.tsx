import { useQuery } from '@tanstack/react-query'
import { PageHeader, Problem } from '../components'
import { analyse, MIN_CLICKS } from '../marketing'
import { loadVisits } from '../visits'
import { BarPanel, Tile } from './Dashboard'

// The shop sells in dollars, the deals of the CRM are in dinars
const dollars = new Intl.NumberFormat('en', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })
const percent = (part: number, whole: number) => (whole ? `${Math.round((100 * part) / whole)}%` : '–')

export function Marketing() {
  const { data, error, refetch } = useQuery({
    queryKey: ['activities', 'visits'],
    queryFn: loadVisits,
    refetchInterval: 5_000,
  })
  const result = data && analyse(data)
  return (
    <>
      <PageHeader title="Marketing">
        <a href="/site.html">Open the shop</a>
        <a href="/site.html?heatmap">See the clicks on the shop</a>
      </PageHeader>
      {error && <Problem error={error} retry={refetch} />}
      {!data && !error && <p className="muted">Loading…</p>}
      {result && (
        <>
          <div className="tiles">
            <Tile name="Visits" value={result.visits} note="200 latest at most" />
            <Tile name="Clicks on products" value={result.clicks} note={`Suggestions from ${MIN_CLICKS}`} />
            <Tile name="Orders" value={result.orders} note={`${percent(result.orders, result.visits)} of visits`} />
            <Tile name="Sales" value={dollars.format(result.revenue)} note="Fictional orders" />
          </div>
          <div className="panels">
            <BarPanel
              title="Which kind of new product? Clicks by category"
              unit="Clicks"
              rows={result.categories}
              format={String}
              tick={String}
            />
            <section className="panel">
              <h2>Which advertisement? Results by campaign</h2>
              <table>
                <thead>
                  <tr>
                    <th>Campaign</th>
                    <th className="numeric">Visits</th>
                    <th className="numeric">Buyers</th>
                    <th className="numeric">Sales per visit</th>
                  </tr>
                </thead>
                <tbody>
                  {result.campaigns.map((c) => (
                    <tr key={c.name}>
                      <th scope="row">{c.name}</th>
                      <td className="numeric">{c.visits}</td>
                      <td className="numeric">{percent(c.orders, c.visits)}</td>
                      <td className="numeric">{dollars.format(c.revenue / c.visits)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
          <section className="panel">
            <h2>Which product to promote?</h2>
            <table>
              <thead>
                <tr>
                  <th>Product</th>
                  <th>Category</th>
                  <th className="numeric">Clicks</th>
                  <th className="numeric">Sold</th>
                  <th>Suggestion</th>
                </tr>
              </thead>
              <tbody>
                {result.products.map((p) => (
                  <tr key={p.name}>
                    <th scope="row">{p.name}</th>
                    <td>{p.category}</td>
                    <td className="numeric">{p.clicks}</td>
                    <td className="numeric">{p.sold}</td>
                    <td>{p.suggestion}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
    </>
  )
}
