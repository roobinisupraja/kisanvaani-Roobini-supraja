'use client';

import { useEffect, useId, useRef, useState, type FormEvent } from 'react';
import { useSearchParams } from 'next/navigation';
import { ArrowUpRight, AudioLines, FileAudio, ImagePlus, LoaderCircle, Send, Sprout, X } from 'lucide-react';
import { errorMessage } from '../lib/api';
import type { Speech } from '../lib/types';
import { AssistantAnswer } from './assistant-answer';
import { ConversationHistory, type Conversation } from './conversation-history';
import { useSession } from './session';
import { LanguageSelect } from './shell';
import { advisoryText, inputLocale } from '../lib/advisory-locale';
import { Recorder } from './recording';
import styles from './assistant.module.css';

const suggestions = {
  guest: ['What are the latest soybean mandi prices?', 'Is rain expected in Indore tomorrow?', 'What are the drip subsidy eligibility rules?'],
  member: ['What are the latest mandi prices for my crops?', 'Is rain expected in my district tomorrow?', 'Which government schemes can I apply for?'],
};

export function Assistant() {
  const { api, language, answerLanguage, turns, addTurn, t, guest } = useSession();
  const params = useSearchParams();
  const image = params.get('image_id') || '';
  const initialQuestion = (params.get('question') || '').slice(0, 1500);
  return <ConversationWorkspace key={JSON.stringify([image, initialQuestion])} image={image} initialQuestion={initialQuestion}
    session={{ api, language, answerLanguage, turns, addTurn, t, guest }} />;
}

function ConversationWorkspace({ image, initialQuestion, session }: {
  image: string;
  initialQuestion: string;
  session: Pick<ReturnType<typeof useSession>, 'api' | 'language' | 'answerLanguage' | 'turns' | 'addTurn' | 't' | 'guest'>;
}) {
  const { api, language, answerLanguage, turns, addTurn, t, guest } = session;
  const workspaceId = useId();
  const nextDraft = useRef(0);
  const input = useRef<HTMLTextAreaElement>(null);
  const thread = useRef<HTMLDivElement>(null);
  const pendingAnchor = useRef('');
  const handledAnchor = useRef('');
  const [selected, setSelected] = useState(() =>
    (image || initialQuestion ? undefined : turns.at(-1)?.conversationId) ?? workspaceId);
  const [attachedImage, setAttachedImage] = useState(image);
  const [question, setQuestion] = useState(initialQuestion);
  const [clip, setClip] = useState<File | null>(null);
  const [busy, setBusy] = useState<'text' | 'voice' | null>(null);
  const requestPending = useRef(false);
  const [error, setError] = useState('');
  const [speech, setSpeech] = useState<Speech | null>(null);

  const conversations = new Map<string, Conversation>();
  for (const turn of turns) {
    const group = conversations.get(turn.conversationId) ?? { id: turn.conversationId, turns: [] };
    group.turns.push(turn);
    conversations.set(turn.conversationId, group);
  }
  const history = [...conversations.values()].sort((a, b) => b.turns.at(-1)!.id - a.turns.at(-1)!.id);
  const messages = conversations.get(selected)?.turns ?? [];
  const latest = messages.at(-1);

  useEffect(() => {
    const hash = window.location.hash.slice(1);
    if (!hash || hash === handledAnchor.current) return;
    const linked = turns.find(turn => 'turn-' + turn.id === hash);
    if (linked) {
      handledAnchor.current = hash;
      pendingAnchor.current = hash;
      setSelected(linked.conversationId);
    }
  }, [turns]);

  useEffect(() => {
    const pane = thread.current;
    if (!pane) return;
    const target = pendingAnchor.current && document.getElementById(pendingAnchor.current);
    if (target && pane.contains(target)) {
      target.scrollIntoView({ block: 'nearest' });
      pendingAnchor.current = '';
      return;
    }
    if (!busy && latest) {
      const message = document.getElementById('turn-' + latest.id);
      if (message && pane.contains(message)) pane.scrollTop = message.offsetTop - 12;
    } else {
      pane.scrollTop = pane.scrollHeight;
    }
  }, [selected, latest, busy]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const text = question.trim();
    if (!text || requestPending.current) return;
    requestPending.current = true;
    setBusy('text'); setError(''); setSpeech(null);
    try {
      const answer = await api.ask(text, answerLanguage, attachedImage);
      addTurn({ question: text, answer, conversationId: selected, imageId: attachedImage });
      setQuestion('');
    } catch (error) {
      setError(advisoryText(answerLanguage ?? inputLocale(text) ?? language,
        'Request failed. Please try again.', errorMessage(error)));
    }
    finally { requestPending.current = false; setBusy(null); }
  }

  async function sendAudio(file = clip) {
    if (!file || requestPending.current) return;
    requestPending.current = true;
    setBusy('voice'); setError(''); setSpeech(null);
    try {
      const payload = await api.voice(file, answerLanguage, attachedImage);
      if (payload.assistant) {
        addTurn({ question: payload.speech.transcript, answer: payload.assistant, audio: payload.audio,
          audioStatus: payload.audio_status, conversationId: selected, imageId: attachedImage });
        setClip(null);
      } else {
        setSpeech(payload.speech);
        if (payload.speech.transcript && payload.speech.transcript.length <= 1500) setQuestion(payload.speech.transcript);
        if (payload.speech.status === 'recognized') setClip(null);
      }
    } catch (error) {
      const message = error instanceof Error && error.name === 'TimeoutError' ?
        'Voice processing took too long. Press Send audio to retry, or send the recording in shorter parts.' :
        error instanceof TypeError ? 'The recording could not be sent. Check your connection and press Send audio to retry.' :
          errorMessage(error);
      setError(advisoryText(answerLanguage ?? language, 'Request failed. Please try again.', message));
    } finally { requestPending.current = false; setBusy(null); }
  }

  function edit(text: string) {
    setQuestion(text);
    input.current?.focus();
  }

  function switchConversation(id: string) {
    if (id === selected || busy) return;
    setSelected(id);
    setQuestion('');
    setAttachedImage('');
    setClip(null);
    setSpeech(null);
    setError('');
    if (window.location.hash.startsWith('#turn-')) window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search);
  }

  return <div className={styles.workspace}>
    <header className={styles.heading}>
      <div><h1>{t('assistant')}</h1><p lang="en">Your AI-powered agricultural companion.</p></div>
      <div className={styles.language}><span lang="en">Answer language</span><LanguageSelect accessibleLabel="Assistant answer language" /></div>
    </header>
    <div className={styles.layout}>
      <ConversationHistory conversations={history} selected={selected} language={language} disabled={!!busy}
        onNew={() => { switchConversation(workspaceId + '-' + ++nextDraft.current); input.current?.focus(); }}
        onSelect={switchConversation} />
      <section className={styles.chat} aria-label={t('assistant')}>
        <div className={styles.chatHeader}>
          <span className={styles.chatMark}><Sprout size={18} aria-hidden /></span>
          <strong>KisanVaani</strong>
          {latest && <button type="button" className={styles.edit} lang="en" disabled={!!busy}
            onClick={() => edit(latest.question)}>Edit last question</button>}
        </div>
        <div className={styles.thread} ref={thread} tabIndex={0} role="region" aria-label="Conversation messages">
          {!messages.length && !busy && <div className={styles.welcome} lang="en">
            <span className={styles.welcomeMark}><Sprout size={31} aria-hidden /></span>
            <h2>What would you like to ask?</h2>
            <p>Type a question or record it in your language.</p>
            <div className={styles.suggestions} aria-label="Suggested questions">
              {suggestions[guest ? 'guest' : 'member'].map(text =>
                <button type="button" key={text} onClick={() => edit(text)}>{text}<ArrowUpRight size={16} aria-hidden /></button>)}
            </div>
          </div>}
          <div className={styles.messages} aria-live="polite" aria-relevant="additions text">
            {messages.map(turn => <AssistantAnswer turn={turn} key={turn.id} />)}
            {busy && <p className={styles.processing} role="status" lang="en"><LoaderCircle size={17} aria-hidden />
              {busy === 'voice' ? 'Uploading and processing your recording…' : 'Preparing your answer…'}</p>}
          </div>
        </div>
        <form className={styles.composer} id="voice" onSubmit={submit}>
          {attachedImage && <div className={styles.attachment} lang="en"><ImagePlus size={16} aria-hidden /> <span>Photo attached</span>
            <button type="button" className={styles.iconButton} aria-label="Remove photo" disabled={!!busy}
              onClick={() => setAttachedImage('')}><X size={17} aria-hidden /></button>
          </div>}
          {clip && <div className={styles.attachment} lang="en"><AudioLines size={16} aria-hidden /> <span>{clip.name}</span>
            <button type="button" onClick={() => sendAudio()} disabled={!!busy}>Send audio</button>
            <button type="button" className={styles.iconButton} aria-label="Remove recording" disabled={!!busy}
              onClick={() => setClip(null)}><X size={17} aria-hidden /></button>
          </div>}
          {speech?.message && <p className="warning" role="status" lang={speech.language === 'hi-en' ? 'hi' : speech.language ?? 'en'}>{speech.message}</p>}
          {speech && speech.transcript.length > 1500 && <details className={styles.transcript} open>
            <summary>Recognized transcript</summary>
            <p dir="auto" lang={speech.language === 'hi-en' ? 'hi' : speech.language ?? 'en'}>{speech.transcript}</p>
          </details>}
          {error && <p className="warning" role="alert" lang="en">{error}</p>}
          <div className={styles.inputFrame}>
            <label className={styles.inputLabel} htmlFor="question">{t('question')}</label>
            <textarea ref={input} id="question" rows={2} maxLength={1500} value={question}
              onChange={event => setQuestion(event.target.value)} disabled={!!busy} dir="auto" />
            <div className={styles.composerTools}>
              <div className={styles.voiceTools} key={selected}>
                <Recorder getLimits={api.voiceLimits} onReady={(file, send) => {
                  setClip(file);
                  if (send) void sendAudio(file);
                }} disabled={!!busy} />
                <label className={'file-button ' + styles.wav} lang="en"><FileAudio size={16} aria-hidden /> Upload WAV
                  <input type="file" accept=".wav,audio/wav" aria-label="Upload WAV" disabled={!!busy}
                    onChange={event => {
                      setClip(event.target.files?.[0] ?? null);
                      event.target.value = '';
                    }} />
                </label>
              </div>
              <button className={styles.send} disabled={!!busy || !question.trim()} aria-label={t('send')}>
                <span>{t('send')}</span><Send size={17} aria-hidden />
              </button>
            </div>
          </div>
        </form>
      </section>
    </div>
  </div>;
}

