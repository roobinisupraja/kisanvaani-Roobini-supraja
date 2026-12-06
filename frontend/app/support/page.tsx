'use client';

import { Suspense, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { useSession } from '../../components/session';
import { PageHeading, RemoteState, StatusBadge } from '../../components/primitives';
import { Sources } from '../../components/evidence';
import { errorMessage, type Api } from '../../lib/api';
import { useRemote } from '../../lib/use-remote';
import type { Ticket, TicketUpdate } from '../../lib/types';
import { ClipboardList, Clock3, Inbox, ListChecks } from 'lucide-react';
import { displayDate } from '../../lib/locale';

const loadTickets = (api: Api) => api.tickets();
const loadTicket = (api: Api, id: string) => api.ticket(id);
const groups = ['all', 'pending', 'active', 'resolved'] as const;
type Filter = typeof groups[number];
const filterLabels = { all: 'All cases', pending: 'Pending', active: 'In progress', resolved: 'Resolved' };

export default function SupportPage() { return <Suspense><Support /></Suspense>; }

function Support() {
  const params = useSearchParams();
  const [selected, setSelected] = useState(params.get('ticket_id') || '');
  const { t, language, api, profile } = useSession();
  const [filter, setFilter] = useState<Filter>('all');
  const [feedback, setFeedback] = useState('');
  const tickets = useRemote(api, loadTickets, 'queue');
  const ticket = useRemote(api, loadTicket, selected);
  const staff = !!profile && profile?.role !== 'farmer';
  const cases = tickets.data ?? [];
  const pending = cases.filter(item => item.status === 'PENDING');
  const active = cases.filter(item => item.status === 'ASSIGNED' || item.status === 'IN_REVIEW');
  const resolved = cases.filter(item => item.status === 'ANSWERED' || item.status === 'CLOSED');
  const shown = { all: cases, pending, active, resolved }[filter];

  return <div className="stack">
    <PageHeading title={t('support')} description={staff ? 'Review and manage the cases available to your account.' : 'Track your requests and read responses from cooperative experts.'} />
    {staff && tickets.data && <div className="cards" lang="en">
      <div className="panel queue-stat"><Inbox size={21} aria-hidden /><span>Pending</span><strong>{pending.length}</strong></div>
      <div className="panel queue-stat"><Clock3 size={21} aria-hidden /><span>In progress</span><strong>{active.length}</strong></div>
      <div className="panel queue-stat"><ListChecks size={21} aria-hidden /><span>Resolved</span><strong>{resolved.length}</strong></div>
    </div>}
    {feedback && <p className="confirmation" role="status" lang="en">{feedback}</p>}
    <div className="ticket-layout">
      <section className="panel case-queue">
        <h2 lang="en"><ClipboardList size={19} aria-hidden /> {staff ? 'Case queue' : 'Your requests'}</h2>
        <RemoteState state={tickets} />
        {staff && !!cases.length && <div className="actions case-filters" lang="en">
          {groups.map(group => <button key={group} className="subtle" aria-pressed={filter === group} onClick={() => setFilter(group)}>{filterLabels[group]}</button>)}
        </div>}
        {!!tickets.data?.length && <button className="subtle" onClick={tickets.refresh} lang="en">Refresh tickets</button>}
        {shown.length ? <ul className="plain-list">{shown.map(item => <li key={item.ticket_id}>
          <button className="subtle ticket-choice" aria-pressed={item.ticket_id === selected}
            onClick={() => { setSelected(item.ticket_id); setFeedback(''); }}>
            <span>{item.question}</span><StatusBadge status={item.status} />
          </button>
          <div className="case-meta"><small>{displayDate(item.created_at, language)}</small>
            {staff && item.priority === 'HIGH' && <span className="badge priority" lang="en">High priority</span>}</div>
        </li>)}</ul> : tickets.data && <p>{t('empty')}</p>}
      </section>
      <section className="panel"><RemoteState state={ticket} />
        {ticket.data ? <TicketDetails key={ticket.data.ticket_id} item={ticket.data} refresh={message => {
          setFeedback(message); ticket.refresh(); tickets.refresh();
        }} /> : !selected && <p lang="en">Select a ticket to see its status and response.</p>}
      </section>
    </div>
  </div>;
}

function TicketDetails({ item, refresh }: { item: Ticket; refresh: (message: string) => void }) {
  const { api, profile, t, language } = useSession();
  const [response, setResponse] = useState('');
  const [staffId, setStaffId] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const isExpert = profile?.role === 'expert' && item.assigned_expert_id === profile.subject;
  const isAdmin = profile?.role === 'admin';
  const active = ['ASSIGNED', 'IN_REVIEW'].includes(item.status);
  const editable = active || item.status === 'PENDING';

  async function update(action: 'status' | 'respond' | 'assign', data: TicketUpdate) {
    setError(''); setBusy(true);
    try {
      await api.updateTicket(item.ticket_id, action, data);
      setResponse(''); setStaffId(''); refresh(action === 'respond' ? 'Expert response submitted.' : action === 'assign' ? 'Expert assignment updated.' : 'Case status updated.');
    } catch (exc) { setError(errorMessage(exc)); }
    finally { setBusy(false); }
  }

  return <div className="stack">
    <h2>{item.question}</h2>
    <div className="actions"><StatusBadge status={item.status} />
      {item.priority === 'HIGH' && <span className="badge priority" lang="en">High priority</span>}</div>
    {profile?.role !== 'farmer' && <dl className="fact-grid" lang="en">
      {item.farmer_id && <div><dt>Farmer</dt><dd>{item.farmer_id}</dd></div>}
      {item.district && <div><dt>District</dt><dd>{item.district}</dd></div>}
      {item.category && <div><dt>Category</dt><dd>{item.category.replaceAll('_', ' ')}</dd></div>}
      {item.language && <div><dt>Language</dt><dd>{item.language}</dd></div>}
    </dl>}
    <p className="ticket-id">{item.ticket_id}<br /><small>{displayDate(item.created_at, language)}</small></p>
    <p>{item.message}</p>
    <Sources sources={item.evidence} />
    {item.status === 'PENDING' && item.language === 'mr' &&
      <p className="warning" lang="en">The supplied expert roster has no Marathi language match.</p>}
    {item.assigned_expert_id && <p lang="en">Assigned expert {item.assigned_expert_id}</p>}
    {item.expert_response && <blockquote>{item.expert_response}</blockquote>}
    {item.resolved_at && <p lang="en">Resolved {displayDate(item.resolved_at, language)}</p>}
    {!!item.history?.length && <section><h3 lang="en">Case timeline</h3><ol className="plain-list">{item.history.map((event,index) =>
      <li key={index}>{t(event.new_status)} · {displayDate(event.occurred_at, language)}</li>)}</ol></section>}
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
