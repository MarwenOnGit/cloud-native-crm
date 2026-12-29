import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useList, useSave, type Customer, type Entity, type Values } from './api'
import { Problem } from './components'
import { label, toLocalInput } from './format'
import type { Config, Field } from './resources'

function initialValue(field: Field, record?: Entity): string {
  const value = record ? (record as unknown as Values)[field.name] : undefined
  if (field.type === 'datetime-local') return toLocalInput(value ?? new Date().toISOString())
  return value ?? (record ? '' : (field.options?.[0] ?? ''))
}

function CustomerPicker() {
  const [q, setQ] = useState('')
  const { data, error } = useList<Customer>('customers', { q, limit: 50 })
  return (
    <>
      <label>
        Find customer
        <input type="search" value={q} onChange={(e) => setQ(e.target.value)} />
      </label>
      <label>
        Customer
        <select name="customer_id" required>
          {data?.items.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </select>
        {data && data.total > data.items.length && (
          <small>
            Showing {data.items.length} of {data.total}. Search to narrow the list.
          </small>
        )}
      </label>
      {error && <Problem error={error} />}
    </>
  )
}

export function RecordDialog<T extends Entity>({
  config,
  record,
  customerId,
  onClose,
}: {
  config: Config<T>
  record?: T
  customerId?: string
  onClose: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const save = useSave(config.resource)
  useEffect(() => dialog.current?.showModal(), [])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const values: Values = {}
    for (const field of config.fields) {
      const value = String(form.get(field.name) ?? '')
      // Send only what changed, so an edit cannot undo someone else's
      if (record && value === initialValue(field, record)) continue
      if (field.type === 'datetime-local') values[field.name] = new Date(value).toISOString()
      else values[field.name] = value || null
    }
    if (!record && config.resource !== 'customers')
      values.customer_id = customerId ?? String(form.get('customer_id'))
    save.mutate({ id: record?.id, values }, { onSuccess: onClose })
  }

  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="dialog-title">
      <form onSubmit={submit}>
        <h2 id="dialog-title">{record ? `Edit ${config.title(record)}` : `New ${config.singular}`}</h2>
        <div className="fields">
          {!record && !customerId && config.resource !== 'customers' && <CustomerPicker />}
          {config.fields.map((field) => {
            const props = {
              name: field.name,
              required: field.required,
              defaultValue: initialValue(field, record),
            }
            return (
              <label key={field.name} className={field.type === 'textarea' ? 'wide' : undefined}>
                {field.label}
                {field.type === 'select' ? (
                  <select {...props}>
                    {field.options?.map((option) => (
                      <option key={option} value={option}>
                        {label(option)}
                      </option>
                    ))}
                  </select>
                ) : field.type === 'textarea' ? (
                  <textarea {...props} rows={3} maxLength={5000} />
                ) : (
                  <input
                    {...props}
                    type={field.type ?? 'text'}
                    maxLength={200}
                    {...(field.type === 'number' && { min: 0, max: 9999999999.99, step: 0.01 })}
                  />
                )}
              </label>
            )
          })}
        </div>
        {save.error && <Problem error={save.error} />}
        <div className="actions">
          <button type="button" onClick={onClose}>
            Cancel
          </button>
          <button className="primary" disabled={save.isPending}>
            Save {config.singular}
          </button>
        </div>
      </form>
    </dialog>
  )
}
