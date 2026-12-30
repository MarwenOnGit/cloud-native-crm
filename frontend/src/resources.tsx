import type { ReactNode } from 'react'
import { Link } from 'react-router'
import type { Activity, Contact, Customer, Deal, Entity, Resource } from './api'
import { Badge } from './components'
import { formatDay, formatMoment, formatMoney } from './format'
import { PRODUCTS } from './products'
import { read } from './visits'

export const CUSTOMER_STATUSES = ['lead', 'active', 'inactive']
export const STAGES = ['lead', 'qualified', 'proposal', 'negotiation', 'won', 'lost']

export interface Field {
  name: string
  label: string
  type?: 'text' | 'email' | 'tel' | 'number' | 'date' | 'datetime-local' | 'textarea' | 'select'
  required?: boolean
  options?: string[]
}
export interface Config<T extends Entity> {
  resource: Resource
  singular: string
  plural: string
  search?: string
  filter?: { name: string; options: string[] }
  removeLabel: string
  removeWarning: string
  title: (record: T) => string
  columns: { header: string; cell: (record: T) => ReactNode; numeric?: boolean }[]
  fields: Field[]
}

export const customers: Config<Customer> = {
  resource: 'customers',
  singular: 'customer',
  plural: 'Customers',
  search: 'Name, email, interest or city',
  filter: { name: 'status', options: CUSTOMER_STATUSES },
  removeLabel: 'Archive',
  removeWarning: 'It disappears from lists. Its contacts, orders and history are kept.',
  title: (c) => c.name,
  columns: [
    { header: 'Name', cell: (c) => <Link to={`/customers/${c.id}`}>{c.name}</Link> },
    { header: 'Status', cell: (c) => <Badge value={c.status} /> },
    { header: 'Interest', cell: (c) => c.industry },
    { header: 'City', cell: (c) => c.city },
    { header: 'Email', cell: (c) => c.email },
  ],
  fields: [
    { name: 'name', label: 'Name', required: true },
    { name: 'status', label: 'Status', type: 'select', options: CUSTOMER_STATUSES, required: true },
    { name: 'email', label: 'Email', type: 'email' },
    { name: 'phone', label: 'Phone', type: 'tel' },
    { name: 'industry', label: 'Interest', type: 'select', options: ['', ...Object.keys(PRODUCTS)] },
    { name: 'address', label: 'Delivery address' },
    { name: 'city', label: 'City' },
    { name: 'country', label: 'Country' },
    { name: 'notes', label: 'Notes', type: 'textarea' },
  ],
}

export const contacts: Config<Contact> = {
  resource: 'contacts',
  singular: 'contact',
  plural: 'Contacts',
  search: 'Name, email or role',
  removeLabel: 'Delete',
  removeWarning: 'This cannot be undone.',
  title: (c) => `${c.first_name} ${c.last_name}`,
  columns: [
    { header: 'Name', cell: (c) => `${c.first_name} ${c.last_name}` },
    { header: 'Role', cell: (c) => c.job_title },
    { header: 'Email', cell: (c) => c.email },
    { header: 'Phone', cell: (c) => c.phone },
  ],
  fields: [
    { name: 'first_name', label: 'First name', required: true },
    { name: 'last_name', label: 'Last name', required: true },
    { name: 'job_title', label: 'Role' },
    { name: 'email', label: 'Email', type: 'email' },
    { name: 'phone', label: 'Phone', type: 'tel' },
  ],
}

export const deals: Config<Deal> = {
  resource: 'deals',
  singular: 'order',
  plural: 'Orders',
  search: 'Product',
  filter: { name: 'stage', options: STAGES },
  removeLabel: 'Delete',
  removeWarning: 'This cannot be undone.',
  title: (d) => d.title,
  columns: [
    { header: 'Products', cell: (d) => d.title },
    { header: 'Status', cell: (d) => <Badge value={d.stage} /> },
    { header: 'Total', cell: (d) => formatMoney(d.value), numeric: true },
    {
      header: 'Delivery',
      cell: (d) => d.expected_close_date && formatDay(d.expected_close_date),
    },
  ],
  fields: [
    { name: 'title', label: 'Products', required: true },
    { name: 'value', label: 'Total (TND)', type: 'number', required: true },
    { name: 'stage', label: 'Status', type: 'select', options: STAGES, required: true },
    { name: 'expected_close_date', label: 'Delivery', type: 'date' },
  ],
}

export const activities: Config<Activity> = {
  resource: 'activities',
  singular: 'activity',
  plural: 'Activities',
  filter: { name: 'status', options: ['planned', 'done', 'cancelled'] },
  removeLabel: 'Delete',
  removeWarning: 'This cannot be undone.',
  title: (a) => a.subject,
  columns: [
    { header: 'When', cell: (a) => formatMoment(a.due_at) },
    { header: 'Type', cell: (a) => <Badge value={a.type} plain /> },
    { header: 'Subject', cell: (a) => a.subject },
    { header: 'Products looked at', cell: (a) => Object.keys(read(a.notes ?? '').products).join(', ') },
    { header: 'Status', cell: (a) => <Badge value={a.status} /> },
  ],
  fields: [
    { name: 'subject', label: 'Subject', required: true },
    {
      name: 'type',
      label: 'Type',
      type: 'select',
      options: ['call', 'email', 'meeting', 'task', 'note'],
      required: true,
    },
    {
      name: 'status',
      label: 'Status',
      type: 'select',
      options: ['planned', 'done', 'cancelled'],
      required: true,
    },
    { name: 'due_at', label: 'Date and time', type: 'datetime-local', required: true },
    { name: 'notes', label: 'Notes', type: 'textarea' },
  ],
}
