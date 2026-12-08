import { BookOpen, ChevronDown, Sprout, TrendingUp } from 'lucide-react';
import Link from 'next/link';
import { AdvisoryCard } from '../app/crop-photo/advisory-card';
import { advisoryText, answerLocale } from '../lib/advisory-locale';
import type { Evidence, Language, Turn } from '../lib/types';
import { displayDate, label } from '../lib/locale';
import { AnswerView } from './evidence';
import { Playback } from './recording';
import styles from './assistant.module.css';

function EvidenceFacts({ evidence, language }: { evidence: Evidence[]; language: Language }) {
  return <div className={styles.facts} lang="en">{evidence.map(({ facts, source }, index) => {
    const { modal_price: price, mandi, commodity, date, unit, ...rest } = facts;
    const market = price != null && mandi != null;
    const quoteDate = date ?? source.date;
    const entries = Object.entries(market ? rest : facts).filter(([, value]) => value != null);
    if (!market && !entries.length) return null;
    return <section key={index} className={styles.quote}>
      {market && <div className={styles.quoteHeadline}>
        <span className={styles.quoteIcon}><TrendingUp size={18} aria-hidden /></span>
        <div><strong>{String(mandi)}{commodity != null && ' · ' + commodity}</strong>
          {quoteDate != null && <small>{displayDate(String(quoteDate), language)}</small>}
        </div>
        <div className={styles.price}><strong>{typeof price === 'number' ? price.toLocaleString(language + '-IN') : price}</strong>
          {unit != null && <small>{String(unit)}</small>}
        </div>
      </div>}
      {!!entries.length && <dl className={styles.factList}>{entries.map(([key, value]) => <div key={key}>
        <dt>{key.replaceAll('_', ' ')}</dt><dd>{String(value)}</dd>
      </div>)}</dl>}
    </section>;
  })}</div>;
}

function Citations({ evidence, language, title }: { evidence: Evidence[]; language: Language; title: string }) {
  const sources = new Map(evidence.map(({ source }) => [
    JSON.stringify([source.path, source.record, source.date, source.page, source.section, source.version]), source,
  ]));
  if (!sources.size) return null;
  return <section className={styles.citations} aria-label={title}>
    <h3><BookOpen size={16} aria-hidden /> {title}</h3>
    <ul>{[...sources].map(([key, source]) => <li key={key}>
      <details>
        <summary><span>{source.path.split('/').at(-1)}</span>
          {source.date && <small>{displayDate(source.date, language)}</small>}
          <ChevronDown size={15} aria-hidden />
        </summary>
        <dl lang="en">
          <div><dt>Source path</dt><dd>{source.path}</dd></div>
          {source.record && <div><dt>Record</dt><dd>{source.record}</dd></div>}
          {source.section && <div><dt>Section</dt><dd>{source.section}</dd></div>}
          {source.page != null && <div><dt>Page</dt><dd>{source.page}</dd></div>}
          {source.version != null && <div><dt>Version</dt><dd>{source.version}</dd></div>}
        </dl>
      </details>
    </li>)}</ul>
  </section>;
}

export function AssistantAnswer({ turn }: { turn: Turn }) {
  const { answer } = turn;
  const language = answerLocale(answer.language);
  const text = (key: string) => advisoryText(answer.language, key);
  const evidence = answer.evidence ?? [];
  return <article className={styles.turn} id={'turn-' + turn.id}>
    <h2 className={styles.userMessage} dir="auto">{turn.question}</h2>
    <div className={styles.reply}>
      <p className={styles.identity}><span><Sprout size={19} aria-hidden /></span> KisanVaani</p>
      {answer.photo_advisory ? <>
        <AdvisoryCard answer={answer} />
        {!!answer.photo_advisory.follow_up_questions?.length && turn.imageId &&
          <Link href={'/crop-photo?image_id=' + encodeURIComponent(turn.imageId)}>{text('Continue on the crop photo page')}</Link>}
      </> : <AnswerView answer={answer} facts={false}
        details={evidence.some(hit => Object.values(hit.facts).some(value => value != null)) &&
          <EvidenceFacts evidence={evidence} language={language} />}
        citations={<Citations evidence={evidence} language={language} title={label(language, 'sources')} />} />}
      {!answer.photo_advisory && answer.escalation && !answer.escalation.ticket_id && <p className="muted" lang={language}>
        {answer.escalation.message || text('Expert review recommended.')}
      </p>}
      <Playback audio={turn.audio} />
      {turn.audioStatus === 'unavailable' && <p className="muted" lang={language}>{text('Audio is unavailable. The answer is shown above.')}</p>}
    </div>
  </article>;
}

