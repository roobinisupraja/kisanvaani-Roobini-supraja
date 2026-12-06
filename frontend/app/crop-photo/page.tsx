'use client';

import Link from 'next/link';
import { useSearchParams } from 'next/navigation';
import { Suspense, useEffect, useState, type ChangeEvent, type FormEvent } from 'react';
import { AnswerView } from '../../components/evidence';
import { displayDate } from '../../lib/locale';
import { useSession } from '../../components/session';
import { PageHeading, RemoteState } from '../../components/primitives';
import { Camera, ImagePlus, ScanLine } from 'lucide-react';
import { errorMessage, type Api } from '../../lib/api';
import { useRemote } from '../../lib/use-remote';

const loadImages = (api: Api) => api.images(20);
const loadImage = (api: Api, id: string) => api.image(id);
const loadAnalyses = (api: Api, id: string) => api.analyses(id);

export default function CropPhotoPage() {
  return <Suspense><CropPhoto /></Suspense>;
}

function CropPhoto() {
  const { api, language, t, guest } = useSession();
  const params = useSearchParams();
  const [selected, setSelected] = useState(params.get('image_id') || '');
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState('');
  const [crop, setCrop] = useState('');
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState('');
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState('');
  const uploads = useRemote(api, loadImages, 'uploads');
  const receipt = useRemote(api, loadImage, selected);
  const history = useRemote(api, loadAnalyses, selected);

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
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) return;
    setBusy('upload'); setProgress(0); setError('');
    try {
      const result = await api.uploadPhoto(file, setProgress);
      setSelected(result.image_id);
      uploads.refresh();
    } catch (exc) { setError(errorMessage(exc)); }
    finally { setBusy(''); setProgress(null); }
  }

  async function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy('analysis'); setError('');
    try {
      await api.analyze(selected, { language, crop: crop.trim() || undefined, question: question.trim() || undefined });
      history.refresh();
    } catch (exc) { setError(errorMessage(exc)); }
    finally { setBusy(''); }
  }

  return <div className="stack">
    <PageHeading title={t('photo')} description="Check a crop photo for visible symptoms and get guidance on what to do next." />
    {error && <p role="alert" className="warning" lang="en">{error}</p>}
    <div className="photo-layout">
      <div className="stack">
        <form className="panel stack upload-panel" onSubmit={upload}>
          <h2 lang="en">Upload a crop photo</h2>
          {guest && <p className="muted" lang="en">Guest uploads and reports are temporary and available only in this browser.</p>}
          {!preview && <div className="upload-placeholder" lang="en"><ImagePlus size={37} aria-hidden /><strong>Show the affected part of the plant</strong><p>Take a sharp, well-lit photo in JPEG or PNG format.</p></div>}
          {preview && <img className="photo-preview" src={preview} alt="Selected crop photo preview" />}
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
        <section className="panel"><h2>{t('photoRecent')}</h2><RemoteState state={uploads} />
          {uploads.data?.length ? <ul className="plain-list">{uploads.data.map(item => <li key={item.image_id}>
            <button className="subtle ticket-choice" aria-pressed={selected === item.image_id} disabled={!!busy}
              onClick={() => { setSelected(item.image_id); setFile(null); setError(''); }}>
              {displayDate(item.created_at, language)} · {item.quality.width} × {item.quality.height}
            </button>
          </li>)}</ul> : uploads.data && <p>{t('empty')}</p>}
        </section>
      </div>
      <div className="stack">
        <section className="panel">
          <h2 lang="en">Photo review</h2><RemoteState state={receipt} />
          {receipt.data?.quality.status === 'retake' && <div className="warning" role="status">
            <h2 lang="en">Retake the photo</h2><ul>{receipt.data.guidance.map(note => <li key={note}>{note}</li>)}</ul>
          </div>}
          {receipt.data?.quality.status === 'pass' && <form className="stack" onSubmit={analyze}>
            <div className="field"><label lang="en" htmlFor="crop-name">Crop</label>
              <input id="crop-name" maxLength={70} value={crop} onChange={e => setCrop(e.target.value)} /></div>
            <div className="field"><label htmlFor="photo-question">{t('question')}</label>
              <textarea id="photo-question" maxLength={1500} value={question} onChange={e => setQuestion(e.target.value)} /></div>
            <div className="actions"><button disabled={!!busy} lang="en">
              {busy === 'analysis' ? 'Checking…' : 'Analyze photo'}</button>
              <Link className="button subtle" href={'/assistant?image_id=' + encodeURIComponent(selected)}>{t('ask')}</Link>
            </div>
          </form>}
          {!selected && <p lang="en">Upload a photo and check its quality to start an analysis.</p>}
        </section>
        {busy === 'analysis' && <p className="loading muted" role="status" lang="en">Analyzing your photo…</p>}
        <RemoteState state={history} />
        {history.data?.map(row => <article key={row.analysis_id} className="panel">
          <p className="muted">{displayDate(row.created_at, language)}</p><AnswerView answer={row.assistant} showConfidence />
        </article>)}
      </div>
    </div>
  </div>;
}
