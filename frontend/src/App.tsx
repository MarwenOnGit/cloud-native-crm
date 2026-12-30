import { NavLink, Route, Routes } from 'react-router'
import { CustomerDetail } from './pages/CustomerDetail'
import { Dashboard } from './pages/Dashboard'
import { Marketing } from './pages/Marketing'
import { Pipeline } from './pages/Pipeline'
import { ResourceList } from './ResourceList'
import { activities, contacts, customers, deals } from './resources'

export function App() {
  return (
    <div className="layout">
      <aside>
        <span className="brand">Souk Express</span>
        <nav aria-label="Main">
          <NavLink to="/" end>
            Dashboard
          </NavLink>
          <NavLink to="/marketing">Marketing</NavLink>
          <NavLink to="/customers">Customers</NavLink>
          <NavLink to="/contacts">Contacts</NavLink>
          <NavLink to="/deals">Orders</NavLink>
          <NavLink to="/activities">Activities</NavLink>
        </nav>
      </aside>
      <main>
        <Routes>
          <Route index element={<Dashboard />} />
          <Route path="marketing" element={<Marketing />} />
          <Route path="customers" element={<ResourceList key="customers" config={customers} />} />
          <Route path="customers/:id" element={<CustomerDetail />} />
          <Route path="contacts" element={<ResourceList key="contacts" config={contacts} />} />
          <Route path="deals" element={<Pipeline />} />
          <Route path="deals/list" element={<ResourceList key="deals" config={deals} />} />
          <Route
            path="activities"
            element={
              <>
                <section className="panel">
                  <h2>Clicks on the shop, live</h2>
                  <iframe
                    className="shop-heatmap"
                    title="Heatmap of the shop"
                    src="/site.html?heatmap"
                    // Start at the products. An anchor in the address would scroll the CRM too.
                    onLoad={({ currentTarget: { contentWindow: shop } }) => {
                      const deals = shop?.document.getElementById('deals')?.offsetTop ?? 0
                      shop?.scrollTo(0, deals - (shop.document.querySelector('header')?.offsetHeight ?? 0))
                    }}
                  />
                </section>
                <ResourceList key="activities" config={activities} />
              </>
            }
          />
          <Route path="*" element={<p className="empty">This page does not exist.</p>} />
        </Routes>
      </main>
    </div>
  )
}
