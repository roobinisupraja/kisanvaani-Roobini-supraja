'use client';

import { useState } from 'react';
import { Search, TrendingUp } from 'lucide-react';
import { displayDate } from '../lib/locale';
import type { Answer } from '../lib/types';
import { useSession } from './session';
import { DataTable, EmptyState, PanelHeading } from './workspace-ui';

export function MarketBoard({ answers }: { answers: Answer[] }) {
  const { language } = useSession();
  const [search, setSearch] = useState('');
  const [commodity, setCommodity] = useState('');
  const [market, setMarket] = useState('');
  const rows = answers.flatMap(answer => answer.evidence.flatMap(({ facts, source }) => {
    if (typeof facts.modal_price !== 'number' || !facts.commodity || !facts.mandi) return [];
    const date = String(facts.date ?? source.date ?? '');
    return [{
      key: JSON.stringify([facts.commodity, facts.mandi, facts.variety, date, source.path]),
      commodity: String(facts.commodity), market: String(facts.mandi),
      location: String(facts.district ?? facts.location ?? ''), variety: String(facts.variety ?? ''),
      price: facts.modal_price, unit: String(facts.unit ?? ''), date,
      source: source.path.split('/').at(-1), caveat: answer.outcome === 'caveat',
    }];
  }));
  const quotes = [...new Map(rows.map(row => [row.key, row])).values()];
  const commodities = [...new Set(quotes.map(row => row.commodity))].sort();
  const markets = [...new Set(quotes.map(row => row.market))].sort();
  const term = search.trim().toLocaleLowerCase();
  const filtered = quotes.filter(row => (!commodity || commodity === row.commodity) && (!market || market === row.market)
    && [row.commodity, row.market, row.location, row.variety].some(value => value.toLocaleLowerCase().includes(term)));
  const priceFormat = new Intl.NumberFormat(language + '-IN');

  return <section className="panel data-panel">
    <PanelHeading icon={TrendingUp} title="Mandi quotes" description="Prices reflect the source date shown for each quote." />
    {quotes.length > 0 && <div className="table-filters">
      <div className="field"><label htmlFor="quote-search">Search quotes</label>
        <div className="search-field"><Search size={17} aria-hidden />
          <input id="quote-search" type="search" value={search} onChange={event => setSearch(event.target.value)} placeholder="Commodity, mandi or variety" />
        </div>
      </div>
      <div className="field"><label htmlFor="quote-crop">Commodity</label>
        <select id="quote-crop" value={commodity} onChange={event => setCommodity(event.target.value)}>
          <option value="">All commodities</option>{commodities.map(value => <option key={value}>{value}</option>)}
        </select>
      </div>
      <div className="field"><label htmlFor="quote-market">Market</label>
        <select id="quote-market" value={market} onChange={event => setMarket(event.target.value)}>
          <option value="">All markets</option>{markets.map(value => <option key={value}>{value}</option>)}
        </select>
      </div>
    </div>}
    {filtered.length ? <DataTable title="Market prices" columns={['Commodity', 'Market / location', 'Modal price', 'Quote date', 'Source']}>
      {filtered.map(row => <tr key={row.key}>
        <th scope="row"><strong>{row.commodity}</strong>{row.variety && <small>{row.variety}</small>}</th>
        <td data-label="Market / location">{row.market}{row.location && row.location !== row.market && <small>{row.location}</small>}</td>
        <td data-label="Modal price"><strong className="numeric">{priceFormat.format(row.price)}</strong>{row.unit && <small>{row.unit}</small>}</td>
        <td data-label="Quote date">{displayDate(row.date, language) || 'Date unavailable'}{row.caveat && <small>Check quote freshness</small>}</td>
        <td data-label="Source"><small>{row.source}</small></td>
      </tr>)}
    </DataTable> : <EmptyState icon={Search} title={quotes.length ? 'No matching quotes' : 'No market quotes available'}>
      {quotes.length > 0 && <button className="subtle" onClick={() => { setSearch(''); setCommodity(''); setMarket(''); }}>Clear filters</button>}
    </EmptyState>}
    {answers.filter(answer => answer.outcome === 'caveat').map((answer, index) =>
      <p className="warning quote-note" key={index} lang={answer.language === 'hi-en' ? 'hi' : answer.language}>{answer.answer}</p>)}
  </section>;
}
