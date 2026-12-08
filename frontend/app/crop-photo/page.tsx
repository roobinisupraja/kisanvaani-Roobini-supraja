'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react';
import { AnswerView } from '../../components/evidence';
import { displayDate } from '../../lib/locale';
import { useSession } from '../../components/session';
import { PageHeading, RemoteState } from '../../components/primitives';
import { Camera, History, ImagePlus, ScanLine, Sprout } from 'lucide-react';
import { errorMessage, type Api } from '../../lib/api';
import { useRemote } from '../../lib/use-remote';
import type { Analysis, Answer, FollowUpAnswer } from '../../lib/types';
import { AdvisoryCard } from './advisory-card';
import { advisoryText, answerLocale, inputLocale } from '../../lib/advisory-locale';
import { EmptyState, PanelHeading } from '../../components/workspace-ui';

const loadImages = (api: Api) => api.images(20);
const loadImage = (api: Api, id: string) => api.image(id);
const loadAnalyses = (api: Api, id: string) => api.analyses(id);
const retryableVision = new Set(['temporary', 'rate_limited', 'network', 'timeout', 'invalid_response']);
const visionFailed = (answer?: Answer) => answer?.photo?.status === 'vision_failed' ||
  answer?.safety_decisions?.some(item => item.reason === 'vision_failed');

function photoMessage(answer: Answer) {
  const category = answer.photo?.failure_category;
  if (visionFailed(answer)) {
    if (category === 'request_rejected') return "We couldn't process this photo. Try another JPEG or PNG, or ask for expert support.";
    if (category === 'configuration') return "Photo analysis is unavailable right now. You can still ask for expert support.";
    return "We couldn't analyze this image right now. Your photo is still available. Please try again.";
  }
  if (answer.safety_decisions?.some(item => item.reason === 'photo_retrieval_failed')) {
    return "We reviewed your photo, but couldn't check the guidance right now. You can try again or ask for expert support.";
  }
}

export default function CropPhotoPage() {
  return <Suspense><CropPhoto /></Suspense>;
}

function CropPhoto() {
  const { api, language, answerLanguage, t, guest } = useSession();
  const params = useSearchParams();
  const [selected, setSelected] = useState(params.get('image_id') || '');
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState('');
  const [crop, setCrop] = useState('');
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState('');
  const [submitted, setSubmitted] = useState<Analysis[]>([]);
  const [analysisError, setAnalysisError] = useState(false);
  const analysisPending = useRef(false);
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState('');
  const uploads = useRemote(api, loadImages, 'uploads');
  const receipt = useRemote(api, loadImage, selected);
  const history = useRemote(api, loadAnalyses, selected);
  const localResults = submitted.filter(row => row.image_id === selected);
  const results = [...localResults, ...(history.data ?? []).filter(row =>
    !localResults.some(result => result.analysis_id === row.analysis_id))];
  const latest = results[0]?.assistant;
  const category = latest?.photo?.failure_category;
  const retry = analysisError || (visionFailed(latest) && (!category || retryableVision.has(category))) ||
    latest?.safety_decisions?.some(item => item.reason === 'photo_retrieval_failed');

  useEffect(() => {
    if (!file) { setPreview(''); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const next = event.target.files?.[0];
    event.target.value = '';
    if (!next) return;
    setFile(next);
    setSelected('');
    setError('');
    setAnalysisError(false);
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) return;
    setBusy('upload'); setProgress(0); setError('');
    try {
      const result = await api.uploadPhoto(file, setProgress);
      setSelected(result.image_id);
      uploads.refresh();
    } catch (exc) { setError(advisoryText(answerLanguage ?? language, 'Request failed. Please try again.', errorMessage(exc))); }
    finally { setBusy(''); setProgress(null); }
  }

  async function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await runAnalysis();
  }

  async function runAnalysis(followUp?: { analysis_id: string; answers: FollowUpAnswer[] }) {
    if (!selected || busy || analysisPending.current) return;
    analysisPending.current = true;
    setBusy(followUp ? 'follow-up' : retry ? 'retry' : 'analysis'); setError('');
    try {
      const result = await api.analyze(selected, followUp ? { language: answerLanguage, follow_up: followUp } :
        { language: answerLanguage, crop: crop.trim() || undefined, question: question.trim() || undefined });
      setSubmitted(rows => [result, ...rows.filter(row => row.image_id === selected)].slice(0, 20));
      setAnalysisError(false);
    } catch (exc) {
      const locale = answerLanguage ?? (followUp ? latest?.language : inputLocale(question)) ?? language;
      setError(advisoryText(locale, 'Request failed. Please try again.', errorMessage(exc)));
      if (!followUp) setAnalysisError(true);
    } finally {
      analysisPending.current = false;
      setBusy('');
    }
  }

  return <div className="stack product-page">
    <PageHeading title={t('photo')} description="Check a crop photo for visible symptoms and get guidance on what to do next." />
    {error && <p role="alert" className="warning" lang="en">{error}</p>}
    <div className="photo-layout">
      <div className="stack">
        <form className="panel stack upload-panel" onSubmit={upload}>
          <PanelHeading icon={ImagePlus} title="Upload a crop photo" />
          {guest && <p className="muted" lang="en">Guest uploads and reports are temporary and available only in this browser.</p>}
          {!preview && <div className="upload-placeholder" lang="en"><ImagePlus size={37} aria-hidden /><strong>Show the affected part of the plant</strong><p>Take a sharp, well-lit photo in JPEG or PNG format.</p></div>}
          {preview && <div className="stack"><img className="photo-preview" src={preview} alt="Selected crop photo preview" /><small>{file?.name}</small></div>}
          <div className="actions" lang="en">
            <label className="file-button">Choose JPEG or PNG
              <input type="file" accept="image/jpeg,image/png" onChange={choose} disabled={!!busy} />
            </label>
            <label className="file-button"><Camera size={17} aria-hidden /> Use camera
              <input type="file" accept="image/jpeg,image/png" capture="environment" onChange={choose} disabled={!!busy} />
            </label>
          </div>
          <button disabled={!file || !!busy} lang="en"><ScanLine size={17} aria-hidden /> Check photo quality</button>
          {progress !== null && <div role="status" lang="en"><progress value={progress} max={100} aria-label="Upload progress" />Uploading {progress}%</div>}
        </form>
        <section className="panel"><PanelHeading icon={History} title={t('photoRecent')} /><RemoteState state={uploads} />
          {uploads.data?.length ? <ul className="plain-list">{uploads.data.map(item => <li key={item.image_id}>
            <button className="subtle ticket-choice" aria-pressed={selected === item.image_id} disabled={!!busy}
              onClick={() => { setSelected(item.image_id); setFile(null); setError(''); setAnalysisError(false); }}>
              {displayDate(item.created_at, language)} · {item.quality.width} × {item.quality.height}
            </button>
          </li>)}</ul> : uploads.data && <EmptyState icon={History} title="No photo uploads yet" />}
        </section>
      </div>
      <div className="stack">
        <section className="panel">
          <PanelHeading icon={Sprout} title="Photo review" /><RemoteState state={receipt} />
          {receipt.data?.quality.status === 'retake' && <div className="warning" role="status">
            <h2 lang="en">Retake the photo</h2><ul>{receipt.data.guidance.map(note => <li key={note}>{note}</li>)}</ul>
          </div>}
          {receipt.data?.quality.status === 'pass' && <form className="stack" onSubmit={analyze}>
            <div className="field"><label lang="en" htmlFor="crop-name">Crop</label>
              <input id="crop-name" list="crop-options" maxLength={70} value={crop} onChange={e => setCrop(e.target.value)} />
              <datalist id="crop-options">{['Soybean', 'Cotton', 'Paddy', 'Onion', 'Groundnut', 'Maize'].map(option => <option key={option} value={option} />)}</datalist></div>
            <div className="field"><label htmlFor="photo-question">{t('question')}</label>
              <textarea id="photo-question" maxLength={1500} value={question} onChange={e => setQuestion(e.target.value)} /></div>
            <div className="actions"><button disabled={!!busy} lang="en">
              {busy === 'retry' ? 'Retrying analysis…' : busy === 'analysis' ? 'Checking…' :
                retry ? 'Retry analysis' : 'Analyze photo'}</button>
              <Link className="button subtle" href={'/assistant?image_id=' + encodeURIComponent(selected)}>{t('ask')}</Link>
            </div>
          </form>}
          {!selected && <EmptyState icon={ScanLine} title="No photo selected">Upload a photo and check its quality to start an analysis.</EmptyState>}
        </section>
        {(busy === 'analysis' || busy === 'retry') && <p className="loading muted" role="status" lang="en">
          {busy === 'retry' ? 'Retrying analysis of your uploaded photo…' : 'Analyzing your photo…'}</p>}
        <RemoteState state={history} />
        {results.map((row, index) => {
          const failure = photoMessage(row.assistant);
          const message = failure && advisoryText(row.assistant.language, failure);
          return <article key={row.analysis_id} className="panel">
            <PanelHeading icon={Sprout} title={advisoryText(row.assistant.language, 'Advisory result')}
              description={displayDate(row.created_at, answerLocale(row.assistant.language))} />
            {row.assistant.outcome === 'reject' || (!row.assistant.photo && !message) ?
              <AnswerView answer={row.assistant} /> : <AdvisoryCard answer={row.assistant} message={message}
                disabled={!!busy} submitting={busy === 'follow-up'}
                onFollowUp={index === 0 ? answers => runAnalysis({ analysis_id: row.analysis_id, answers }) : undefined} />}
          </article>;
        })}
      </div>
    </div>
  </div>;
}
