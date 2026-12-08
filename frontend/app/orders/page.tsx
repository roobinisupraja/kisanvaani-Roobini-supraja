'use client';

import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { LockKeyhole, Package, Search } from 'lucide-react';
import { errorMessage } from '../../lib/api';
import { displayDate } from '../../lib/locale';
import type { Evidence, Source } from '../../lib/types';
import { Sources } from '../../components/evidence';
import { PageHeading } from '../../components/primitives';
import { useSession } from '../../components/session';
import { DataTable, EmptyState, PanelHeading } from '../../components/workspace-ui';

interface OrderReceipt { evidence: Evidence; sources: Source[] }

export default function OrdersPage() {
  const { profile, guest, t } = useSession();
  return <div className="stack product-page">
    <PageHeading title={t('orders')} description="Check the status and delivery details of cooperative orders." />
    {!guest && profile?.role === 'farmer' ? <OrderLookup /> : <section className="panel">
      <EmptyState icon={LockKeyhole} title="Farmer account required">Orders are available to their owning farmer account.</EmptyState>
    </section>}
  </div>;
}

function OrderLookup() {
  const { api, language } = useSession();
  const [orderId, setOrderId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [ticketId, setTicketId] = useState('');
  const [orders, setOrders] = useState<OrderReceipt[]>([]);

  async function lookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const id = orderId.trim().toUpperCase();
    setError('');
    setTicketId('');
    if (!/^O\d{5}$/.test(id)) {
      setError('Enter an order ID beginning with O followed by five digits.');
      return;
    }
    setBusy(true);
    try {
      const answer = await api.ask('What is the status of my order ' + id + '?', language, '');
      const evidence = answer.evidence.find(item => item.source.path === 'structured/orders.csv' && item.facts.order_id === id);
      if (!evidence || !['answer', 'caveat'].includes(answer.outcome)) {
        setError('No order with that ID is available to your account.');
        setTicketId(answer.escalation?.ticket_id ?? '');
        return;
      }
      const receipt = { evidence, sources: answer.evidence.map(item => item.source) };
      setOrders(previous => [receipt, ...previous.filter(item => item.evidence.facts.order_id !== id)]);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }

  return <>
    <section className="panel stack">
      <PanelHeading icon={Package} title="Find an order" description="Use the order ID from your cooperative receipt." />
      <form className="lookup-form" onSubmit={lookup}>
        <div className="field"><label htmlFor="order-id">Order ID</label>
          <input id="order-id" value={orderId} onChange={event => setOrderId(event.target.value.toUpperCase())}
            autoComplete="off" maxLength={12} required />
        </div>
        <button disabled={busy}><Search size={17} aria-hidden />{busy ? 'Looking up order…' : 'Find order'}</button>
      </form>
      {error && <p className="warning" role="alert">{error}</p>}
      {ticketId && <Link href={'/support?ticket_id=' + encodeURIComponent(ticketId)}>View the expert request</Link>}
    </section>
    <section className="panel data-panel">
      <PanelHeading icon={Package} title="Recent lookups" description="Orders retrieved during this visit." />
      {orders.length === 0 ? <EmptyState icon={Package} title="No orders looked up yet">Enter an order ID to view its status and delivery information.</EmptyState> :
        <DataTable title="Recently viewed orders" columns={['Order', 'Status', 'Ordered', 'Delivery', 'Source']}>
          {orders.map(({ evidence, sources }) => {
            const facts = evidence.facts;
            const delivery = facts.delivered_on || facts.expected_delivery;
            return <tr key={String(facts.order_id)}>
              <th scope="row">{facts.order_id}<small>{facts.item_name}</small></th>
              <td data-label="Status"><span className="badge order-status">{String(facts.status ?? 'Unavailable').replaceAll('_', ' ')}</span></td>
              <td data-label="Ordered">{displayDate(String(facts.ordered_on ?? ''), language) || 'Unavailable'}</td>
              <td data-label="Delivery">{displayDate(String(delivery ?? ''), language) || 'Unavailable'}
                {delivery && <small>{facts.delivered_on ? 'Delivered' : 'Expected'}</small>}
                {facts.delay_reason && <small>{facts.delay_reason}</small>}
              </td>
              <td data-label="Source"><details><summary>View sources</summary><Sources sources={sources} /></details></td>
            </tr>;
          })}
        </DataTable>}
    </section>
  </>;
}
