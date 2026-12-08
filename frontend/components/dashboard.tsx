'use client';

import Link from 'next/link';
import { ArrowRight, ArrowUpRight, Bell, CloudSun, Droplets, Leaf, MapPin, Package, ScrollText, TrendingUp } from 'lucide-react';
import { useSession } from './session';
import { PageHeading, RemoteState, StatusBadge } from './primitives';
import { displayDate } from '../lib/locale';
import { AnswerView } from './evidence';
import { farmerLinks } from './shell';
import { useRemote } from '../lib/use-remote';
import type { Api } from '../lib/api';
import type { Analysis, Answer } from '../lib/types';
import { MarketBoard } from './market-board';
import { EmptyState, PanelHeading } from './workspace-ui';

const loadOverview = (api: Api) => api.overview();
const loadTickets = (api: Api) => api.tickets(5);
const loadImages = (api: Api) => api.images(4);
async function loadAnalyses(api: Api, ids: string) {
  const groups = await Promise.allSettled(ids.split(',').map(id => api.analyses(id, 3)));
  const error = groups.find(group => group.status === 'rejected');
  if (error) throw error.reason;
  return groups.flatMap(group => group.status === 'fulfilled' ? group.value : [])
    .sort((first, second) => second.created_at.localeCompare(first.created_at)).slice(0, 3);
}

export function Dashboard() {
  const { api, profile, guest, t, language, turns } = useSession();
  const overview = useRemote(api, loadOverview, 'overview');
  const tickets = useRemote(api, loadTickets, guest ? '' : 'open');
  const uploads = useRemote(api, loadImages, 'images');
  const analyses = useRemote<Analysis[]>(api, loadAnalyses, uploads.data?.map(row => row.image_id).join(','));
  const open = tickets.data?.filter(item => ['PENDING', 'ASSIGNED', 'IN_REVIEW'].includes(item.status)) ?? [];
  const advisories = [overview.data?.weather, ...(overview.data?.market ?? [])]
    .filter((answer): answer is Answer => answer?.outcome === 'caveat');

  return <div className="stack dashboard product-page">
    <section className="hero farm-hero">
      <div className="farm-hero-copy">
      {!guest && profile?.district && <p className="hero-location"><MapPin size={16} aria-hidden /> {profile.district}</p>}
      <h1>{t('welcome')}</h1>
      <p className="hero-name">{guest ? 'KisanVaani farmer dashboard' : profile?.name}</p>
      <div className="actions">
        <Link className="button" href="/assistant">{t('ask')} <ArrowRight size={17} aria-hidden /></Link>
        <Link className="button subtle" href="/assistant#voice">{t('speak')}</Link>
      </div>
      </div>
      <div className="farm-hero-image" aria-hidden="true" />
    </section>

    <section aria-labelledby="conditions">
      <h2 id="conditions" className="section-heading" lang="en">Farm overview</h2>
      <RemoteState state={overview} />
      <div className="cards">
        <Snapshot title="weather" href="/weather" answer={overview.data?.weather} busy={overview.busy} />
        <Snapshot title="market" href="/market" answer={overview.data?.market[0]} busy={overview.busy} />
        <section className="panel snapshot">
          <PanelHeading icon={Leaf} title={<Link href="/crop-photo">{t('photo')}<ArrowUpRight size={16} aria-hidden /></Link>} />
          <RemoteState state={analyses} /><RemoteState state={uploads} />
          {analyses.data?.[0] ? <LatestAnalysis analysis={analyses.data[0]} /> :
            !analyses.busy && !uploads.busy && !analyses.error && !uploads.error && <p className="muted" lang="en">Upload a photo to check your crop.</p>}
        </section>
      </div>
    </section>

    <section aria-labelledby="quick-actions">
      <h2 id="quick-actions" className="section-heading" lang="en">Quick actions</h2>
      <div className="quick-actions">
        {[...farmerLinks.slice(1), { href: '/orders', label: 'orders', Icon: Package }].map(({ href, label, Icon }) => <Link className="quick-action" href={href} key={href}>
          <span className="tile-icon"><Icon size={20} aria-hidden /></span>
          <span>{t(label === 'assistant' ? 'ask' : label)}</span><ArrowUpRight className="tile-arrow" size={15} aria-hidden />
        </Link>)}
      </div>
    </section>

    <section className="panel advisory-panel" id="alerts" aria-labelledby="advisories-title">
      <span className="tile-icon gold"><Bell size={20} aria-hidden /></span>
      <div>
        <h2 id="advisories-title" lang="en">Farm advisories</h2>
        {advisories.length ? <ul className="plain-list">{advisories.map((answer, index) => <li key={index}>{answer.answer}</li>)}</ul>
          : <p className="muted" lang="en">{overview.data ? 'No advisories in the current farm overview.' :
            overview.error ? 'Advisories are unavailable.' : t('loading')}</p>}
      </div>
    </section>

    <section aria-labelledby="activity">
      <h2 id="activity" className="section-heading" lang="en">Recent activity</h2>
      <div className="cards">
        <section className="panel"><h2><Link href="/assistant">{t('recent')}</Link></h2>
          {turns.length ? <ul className="plain-list">{turns.slice(-3).reverse().map(turn =>
            <li key={turn.id}><Link href={'/assistant#turn-' + turn.id}>{turn.question}</Link></li>)}</ul> :
            <p className="muted">{t('empty')}</p>}
        </section>
        <section className="panel"><h2><Link href="/crop-photo">{t('photoRecent')}</Link></h2>
          {analyses.data?.length ? <ul className="plain-list">{analyses.data.map(row => <li key={row.analysis_id}><LatestAnalysis analysis={row} /></li>)}</ul>
            : <p className="muted">{uploads.busy || analyses.busy ? t('loading') : analyses.error || uploads.error || t('empty')}</p>}
        </section>
        <section className="panel"><h2><Link href="/support">{t('requests')}</Link></h2><RemoteState state={tickets} />
          {guest ? <p className="muted" lang="en">Sign in to your cooperative account to see expert requests.</p> : open.length ? <ul className="plain-list">{open.map(row => <li key={row.ticket_id}>
            <Link href={'/support?ticket_id=' + row.ticket_id}>{row.question}</Link><br /><StatusBadge status={row.status} />
          </li>)}</ul> : tickets.data && <p className="muted" lang="en">No open requests.</p>}
        </section>
      </div>
    </section>

    {!!overview.data?.schemes.length && <section className="panel"><h2><Link href="/schemes">{t('schemes')}</Link></h2>
      <ul className="scheme-links">{overview.data.schemes.map(item => <li key={item.scheme_id}><Link href="/schemes">{item.name} <ArrowUpRight size={15} aria-hidden /></Link></li>)}</ul>
    </section>}
  </div>;
}

function LatestAnalysis({ analysis }: { analysis: Analysis }) {
  const { language } = useSession();
  return <><Link href={'/crop-photo?image_id=' + analysis.image_id}>{displayDate(analysis.created_at, language)}</Link>
    <p className="analysis-snippet">{analysis.assistant.answer}</p></>;
}

function Snapshot({ title, href, answer, busy }: { title: 'weather' | 'market'; href: string; answer?: Answer | null; busy: boolean }) {
  const { t, language } = useSession();
  const hit = answer?.evidence[0];
  const facts = hit?.facts;
  const weather = title === 'weather';
  const Icon = weather ? CloudSun : TrendingUp;
  const value = weather ? facts?.temp_max_c : facts?.modal_price;
  return <section className="panel snapshot">
    <PanelHeading icon={Icon} title={<Link href={href}>{t(title)}<ArrowUpRight size={16} aria-hidden /></Link>} />
    {facts && value != null ? <>
      <p className="muted">{facts.district || [facts.commodity, facts.mandi].filter(Boolean).join(' · ')}</p>
      <div className="kpi">{value}{weather ? ' °C' : ''}</div>
      <p className="snapshot-detail" lang="en">{weather && facts.rain_probability_pct != null ?
        <><Droplets size={15} aria-hidden /> {facts.rain_probability_pct}% chance of rain</> : facts.unit}</p>
      {answer?.outcome === 'caveat' && <p className="warning">{answer.answer}</p>}
      <small>{displayDate(String(facts.date || hit.source.date || ''), language)} · {hit.source.path.split('/').at(-1)}</small>
    </> : <p className="muted">{busy ? t('loading') : t('empty')}</p>}
  </section>;
}

export function ResourcePage({ kind }: { kind: 'weather' | 'market' | 'schemes' }) {
  return <Resource kind={kind} />;
}

function Resource({ kind }: { kind: 'weather' | 'market' | 'schemes' }) {
  const { t, api, guest } = useSession();
  const overview = useRemote(api, loadOverview, 'resource');
  const weather = overview.data?.weather;
  const items = kind === 'weather' ? (weather ? [weather] : []) : overview.data?.market ?? [];
  const description = {
    weather: 'District forecast and the evidence behind it.',
    market: 'Compare available mandi prices by crop and market.',
    schemes: guest ? 'Browse agricultural schemes and their published references.' : 'Browse government schemes available to your cooperative account.',
  };
  return <div className="stack product-page">
    <PageHeading title={t(kind)} description={guest && kind === 'weather' ? 'Sample district forecast. Ask KisanVaani for a forecast in another supported district.' : description[kind]} />
    <RemoteState state={overview} />
    {kind === 'market' && overview.data && <MarketBoard key={String(guest)} answers={overview.data.market} />}
    {kind !== 'market' && <div className="resource-grid">
      {kind === 'schemes' ? overview.data?.schemes.map(scheme => <section className="panel" key={scheme.scheme_id}>
        <PanelHeading icon={ScrollText} title={scheme.name} />
        <p className="muted">{scheme.current_document.split('/').at(-1)}</p>
        <Link className="button subtle" href={'/assistant?question=' + encodeURIComponent('Tell me about ' + scheme.name)}>{t('ask')}</Link>
      </section>) : items.map((answer, index) => <section className="panel weather-report" key={index}>
        <PanelHeading icon={CloudSun} title="District forecast" />
        <AnswerView answer={answer} />
        {guest && <Link className="button subtle" href="/assistant">{t('ask')}</Link>}
      </section>)}
    </div>}
    {kind !== 'market' && overview.data && !(kind === 'schemes' ? overview.data.schemes.length : items.length) &&
      <section className="panel"><EmptyState icon={kind === 'schemes' ? ScrollText : CloudSun} title={t('empty')} /></section>}
  </div>;
}

