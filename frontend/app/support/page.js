'use client';

import { Suspense, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { RemoteState, useRemote, useSession } from '../ui/session';
import { displayDate } from '../ui/locale';

export default function SupportPage() { return <Suspense><Support /></Suspense>; }

function Support() {
  const params = useSearchParams();
  const [selected, setSelected] = useState(params.get('ticket_id') || '');
  const { t, language } = useSession();
  const tickets = useRemote('/api/escalations');
  const ticket = useRemote(selected ? '/api/escalations/' + encodeURIComponent(selected) : null);

  return <div className="stack">
    <h1>{t('support')}</h1>
    <div className="ticket-layout">
      <section className="panel"><RemoteState state={tickets} />
        {!!tickets.data?.length && <button className="subtle" onClick={tickets.refresh} lang="en">Refresh tickets</button>}
        {tickets.data?.length ? <ul className="plain-list">{tickets.data.map(item => <li key={item.ticket_id}>
          <button className="subtle ticket-choice" aria-pressed={item.ticket_id === selected}
            onClick={() => setSelected(item.ticket_id)}>
            <span>{item.question}</span><span className="badge">{t(item.status)}</span>
          </button>
          <small>{displayDate(item.created_at, language)}</small>
        </li>)}</ul> : tickets.data && <p>{t('empty')}</p>}
      </section>
      <section className="panel"><RemoteState state={ticket} />
        {ticket.data ? <TicketDetails key={ticket.data.ticket_id} item={ticket.data} refresh={() => {
          ticket.refresh(); tickets.refresh();
        }} /> : !selected && <p lang="en">Select a ticket to see its status and response.</p>}
      </section>
    </div>
  </div>;
}

function TicketDetails({ item, refresh }) {
  const { api, profile, t, language } = useSession();
  const [response, setResponse] = useState('');
  const [staffId, setStaffId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const isExpert = profile.role === 'expert' && item.assigned_expert_id === profile.subject;
  const isAdmin = profile.role === 'admin';
  const active = ['ASSIGNED', 'IN_REVIEW'].includes(item.status);
  const editable = active || item.status === 'PENDING';

  async function update(action, data) {
    setError(''); setBusy(true);
    try {
      await api('/api/escalations/' + encodeURIComponent(item.ticket_id) + '/' + action, {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
      });
      setResponse(''); setStaffId(''); refresh();
    } catch (exc) { setError(exc.message); }
    finally { setBusy(false); }
  }

  return <div className="stack">
    <h2>{item.question}</h2>
    <span className="badge">{t(item.status)}</span>
    <p className="ticket-id">{item.ticket_id}<br /><small>{displayDate(item.created_at, language)}</small></p>
    <p>{item.message}</p>
    {item.status === 'PENDING' && item.language === 'mr' &&
      <p className="warning" lang="en">The supplied expert roster has no Marathi language match.</p>}
    {item.assigned_expert_id && <p lang="en">Assigned expert {item.assigned_expert_id}</p>}
    {item.expert_response && <blockquote>{item.expert_response}</blockquote>}
    {item.resolved_at && <p lang="en">Resolved {displayDate(item.resolved_at, language)}</p>}
    {!!item.history?.length && <ol className="plain-list">{item.history.map((event,index) =>
      <li key={index}>{t(event.new_status)} · {displayDate(event.occurred_at, language)}</li>)}</ol>}
    {error && <p role="alert" className="warning" lang="en">{error}</p>}
    {isExpert && item.status === 'ASSIGNED' && <button disabled={busy} lang="en"
      onClick={() => update('status', { status: 'IN_REVIEW' })}>Start review</button>}
    {isExpert && active && <form className="field" lang="en" onSubmit={event => {
      event.preventDefault(); update('respond', { response: response.trim() });
    }}>
      <label htmlFor="expert-reply">Expert response</label>
      <textarea id="expert-reply" maxLength={3000} required value={response} onChange={e => setResponse(e.target.value)} />
      <button disabled={busy || !response.trim()}>Submit response</button>
    </form>}
    {isAdmin && editable && <form className="field" lang="en" onSubmit={event => {
      event.preventDefault(); update('assign', { expert_id: staffId });
    }}>
      <label htmlFor="expert-id">Expert ID</label>
      <input id="expert-id" pattern="S[0-9]{3}" required value={staffId} onChange={e => setStaffId(e.target.value.toUpperCase())} />
      <button disabled={busy}>Assign expert</button>
    </form>}
    {(isAdmin || isExpert) && item.status === 'ANSWERED' && <button disabled={busy} lang="en" onClick={() => {
      if (window.confirm('Close this expert request?')) update('status', { status: 'CLOSED' });
    }}>Close ticket</button>}
  </div>;
}
