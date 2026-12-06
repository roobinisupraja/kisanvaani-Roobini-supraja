import { MessageSquare, PanelLeft, Plus, Search } from 'lucide-react';
import { useState } from 'react';
import { displayDate } from '../lib/locale';
import type { Language, Turn } from '../lib/types';
import styles from './assistant.module.css';

export interface Conversation {
  id: string;
  turns: Turn[];
}

export function ConversationHistory({ conversations, selected, language, disabled, onNew, onSelect }: {
  conversations: Conversation[];
  selected: string;
  language: Language;
  disabled: boolean;
  onNew: () => void;
  onSelect: (id: string) => void;
}) {
  const [search, setSearch] = useState('');
  const [expanded, setExpanded] = useState(false);
  const query = search.trim().toLocaleLowerCase();
  const groups = new Map<string, Conversation[]>();
  for (const conversation of conversations) {
    if (query && !conversation.turns.some(turn => turn.question.toLocaleLowerCase().includes(query))) continue;
    const date = displayDate(new Date(conversation.turns.at(-1)!.createdAt).toISOString(), language);
    const group = groups.get(date) ?? [];
    group.push(conversation);
    groups.set(date, group);
  }

  return <aside className={styles.history} aria-label="Conversation history" data-expanded={expanded} lang="en">
    <div className={styles.historyHeader}>
      <h2>Conversations</h2>
      <button type="button" className={styles.historyToggle} aria-expanded={expanded}
        aria-controls="assistant-history" onClick={() => setExpanded(open => !open)}>
        <PanelLeft size={17} aria-hidden /> History
      </button>
      <button type="button" className={styles.newChat} disabled={disabled}
        onClick={() => { setSearch(''); setExpanded(false); onNew(); }}>
        <Plus size={17} aria-hidden /> New conversation
      </button>
    </div>
    <div className={styles.historyBody} id="assistant-history">
      <label className={styles.search}>
        <Search size={16} aria-hidden />
        <input type="search" aria-label="Search conversations" placeholder="Search conversations" value={search}
          onChange={event => setSearch(event.target.value)} />
      </label>
      {!groups.size && <p className={styles.historyEmpty}>{query ? 'No matching conversations.' : 'Conversations will appear here during this session.'}</p>}
      {[...groups].map(([date, group]) => <section className={styles.historyGroup} key={date}>
        <h3>{date}</h3>
        <ul>{group.map(conversation => <li key={conversation.id}>
          <button type="button" disabled={disabled} aria-current={selected === conversation.id ? 'true' : undefined}
            className={styles.historyItem} onClick={() => { onSelect(conversation.id); setExpanded(false); }}>
            <MessageSquare size={15} aria-hidden />
            <span dir="auto">{conversation.turns[0].question}</span>
          </button>
        </li>)}</ul>
      </section>)}
    </div>
  </aside>;
}

