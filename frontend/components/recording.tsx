'use client';
import { useEffect, useRef, useState } from 'react';

import { LoaderCircle, Mic, Pause, Play, Square } from 'lucide-react';
import type { AudioPayload } from '../lib/types';
import { encodeWave } from '../lib/audio';
import styles from './assistant.module.css';

interface Capture {
  chunks: ArrayBuffer[];
  bytes: number;
  stream?: MediaStream;
  context?: AudioContext;
  source?: MediaStreamAudioSourceNode;
  analyser?: AnalyserNode;
  node?: AudioWorkletNode;
  frame?: number;
  flushTimeout?: number;
  stopping?: boolean;
}

function close(current: Capture | null) {
  if (!current) return;
  if (current.frame !== undefined) cancelAnimationFrame(current.frame);
  clearTimeout(current.flushTimeout);
  current.stream?.getTracks().forEach(track => track.stop());
  current.source?.disconnect();
  current.analyser?.disconnect();
  current.node?.disconnect();
  current.node?.port.close();
  if (current.context && current.context.state !== 'closed') current.context.close().catch(() => {});
}

export function Recorder({ onReady, disabled, getLimits }: {
  onReady: (file: File, send: boolean) => void; disabled: boolean;
  getLimits: () => Promise<{ max_upload_bytes: number }>;
}) {
  const active = useRef<Capture | null>(null);
  const generation = useRef(0);
  const [state, setState] = useState('idle');
  const [error, setError] = useState('');
  const wave = useRef<HTMLDivElement>(null);
  const ready = useRef(onReady);
  useEffect(() => { ready.current = onReady; }, [onReady]);
  useEffect(() => () => {
    generation.current++;
    close(active.current);
    active.current = null;
  }, []);

  function release(captured: Capture) {
    if (active.current !== captured) return false;
    generation.current++;
    active.current = null;
    close(captured);
    setState('idle');
    return true;
  }

  function fail(captured: Capture, message: string) {
    if (release(captured)) setError(message);
  }

  function stop() {
    const captured = active.current;
    if (!captured?.node || captured.stopping) return;
    captured.stopping = true;
    if (captured.frame !== undefined) cancelAnimationFrame(captured.frame);
    captured.stream?.getTracks().forEach(track => track.stop());
    setState('finishing');
    captured.node.port.postMessage('finish');
    captured.flushTimeout = window.setTimeout(() => fail(captured, 'The recording could not be prepared. Please record again.'), 1500);
  }

  useEffect(() => {
    const capture = active.current;
    if (state !== 'recording' || !capture?.analyser || !wave.current ||
        window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const analyser = capture.analyser;
    const bars = Array.from(wave.current.children) as HTMLElement[];
    const samples = new Float32Array(analyser.fftSize);
    const levels = bars.map(() => 0.12);
    function animate() {
      if (active.current !== capture || capture!.stopping) return;
      analyser.getFloatTimeDomainData(samples);
      bars.forEach((bar, i) => {
        const from = Math.floor(i * samples.length / bars.length);
        const to = Math.floor((i + 1) * samples.length / bars.length);
        let squares = 0;
        for (let j = from; j < to; j++) squares += samples[j] ** 2;
        const next = Math.min(1, 0.12 + 3.6 * Math.sqrt(squares / (to - from)));
        levels[i] += (next - levels[i]) * 0.24;
        bar.style.transform = 'scaleY(' + levels[i] + ')';
      });
      capture!.frame = requestAnimationFrame(animate);
    }
    capture.frame = requestAnimationFrame(animate);
    return () => { if (capture.frame !== undefined) cancelAnimationFrame(capture.frame); };
  }, [state]);

  async function start() {
    if (active.current || disabled) return;
    setError('');
    const Audio = window.AudioContext || (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!navigator.mediaDevices?.getUserMedia || !Audio || !window.AudioWorkletNode) {
      setError('Microphone recording needs a secure origin and a supported browser. You can upload a WAV file or type.');
      return;
    }
    const attempt = ++generation.current;
    const captured: Capture = { chunks: [], bytes: 0 };
    active.current = captured;
    setState('starting');
    let maxSamples: number;
    try {
      const limits = await getLimits();
      if (attempt !== generation.current) return;
      if (!Number.isSafeInteger(limits?.max_upload_bytes) || limits.max_upload_bytes < 6400 + 44) {
        throw new Error('Recording size unavailable');
      }
      maxSamples = Math.floor((limits.max_upload_bytes - 44) / 2);
    } catch {
      fail(captured, 'Could not load the recording size limit from the server. Try Record question again, upload WAV, or type your question.');
      return;
    }
    try {
      captured.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (attempt !== generation.current) { close(captured); return; }
      captured.context = new Audio();
      await captured.context.audioWorklet.addModule('/capture-pcm.js');
      await captured.context.resume();
      if (attempt !== generation.current) { close(captured); return; }
      captured.source = captured.context.createMediaStreamSource(captured.stream);
      captured.analyser = captured.context.createAnalyser();
      captured.analyser.fftSize = 1024;
      captured.node = new AudioWorkletNode(captured.context, 'capture-pcm', { processorOptions: { maxSamples } });
      captured.node.port.onmessage = ({ data }) => {
        if (active.current !== captured) return;
        if (data.pcm instanceof ArrayBuffer) {
          captured.bytes += data.pcm.byteLength;
          captured.chunks.push(data.pcm);
        }
        if (!data.done || !release(captured)) return;
        if (captured.bytes < 6400) {
          setError('Record for a little longer, or upload a WAV file.');
          return;
        }
        try {
          ready.current(encodeWave(captured.chunks), !data.atCapacity);
          if (data.atCapacity) setError('This recording reached the upload size limit. You can send the saved audio and record the rest separately.');
        } catch { setError('The recording could not be prepared. Please record again.'); }
      };
      captured.node.addEventListener('processorerror', () =>
        fail(captured, 'Recording stopped because audio processing failed. Please record again.'), { once: true });
      captured.stream.getTracks().forEach(track => {
        track.onended = () => {
          if (!captured.stopping) fail(captured, 'The microphone disconnected. Reconnect it and record again.');
        };
      });
      captured.source.connect(captured.analyser);
      captured.analyser.connect(captured.node);
      captured.node.connect(captured.context.destination);
      setState('recording');
    } catch (exc) {
      if (attempt !== generation.current) { close(captured); return; }
      fail(captured, exc instanceof Error && exc.name === 'NotAllowedError' ? 'Microphone permission denied. Upload WAV or type your question.'
        : 'Recording could not start. Check your microphone and connection, or upload WAV.');
    }
  }

  return <div className={styles.recorder} lang="en">
    <button type="button" className={styles.record} data-recording={state === 'recording'}
      disabled={state === 'starting' || state === 'finishing' || (disabled && state !== 'recording')}
      onClick={state === 'recording' ? stop : start}>
      {state === 'recording' ? <Square size={17} aria-hidden /> : <Mic size={18} aria-hidden />}
      {state === 'recording' ? 'Stop recording' : state === 'starting' ? 'Waiting for microphone…' :
        state === 'finishing' ? 'Preparing audio…' : 'Record question'}
    </button>
    {state === 'recording' && <div className={styles.recordStatus} role="status">
      <div className={styles.waveform} ref={wave} aria-hidden="true">
        {Array.from({ length: 11 }, (_, i) => <span key={i} />)}
      </div>
      <span>Listening</span>
    </div>}
    {error && <p className="warning" role="alert">{error}</p>}
  </div>;
}

export function Playback({ audio }: { audio?: AudioPayload | null }) {
  if (!audio) return null;
  return <AudioPlayer audio={audio} />;
}

function formatTime(seconds: number) {
  const rounded = Math.floor(seconds);
  return Math.floor(rounded / 60) + ':' + String(rounded % 60).padStart(2, '0');
}

function AudioPlayer({ audio }: { audio: AudioPayload }) {
  const media = useRef<HTMLAudioElement>(null);
  const [url, setUrl] = useState('');
  const [duration, setDuration] = useState(0);
  const [position, setPosition] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [buffering, setBuffering] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    let objectUrl: string | undefined;
    try {
      if (audio.encoding !== 'base64' || audio.media_type !== 'audio/wav') throw new Error('Unsupported audio type');
      const bytes = Uint8Array.from(atob(audio.data), char => char.charCodeAt(0));
      objectUrl = URL.createObjectURL(new Blob([bytes], { type: audio.media_type }));
      setUrl(objectUrl);
    } catch { setError('The recording could not be loaded.'); }
    return () => { if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [audio]);

  async function toggle() {
    const player = media.current;
    if (!player) return;
    setError('');
    if (!player.paused) {
      player.pause();
      return;
    }
    try { await player.play(); }
    catch { setError('Playback could not start. Try pressing Play again.'); }
  }

  return <div className={styles.player} role="group" aria-label="Spoken answer" lang="en">
    {url && <audio ref={media} hidden src={url} preload="metadata"
      onLoadedMetadata={event => {
        const value = event.currentTarget.duration;
        if (Number.isFinite(value) && value > 0) setDuration(value);
        else setError('The recording could not be loaded.');
      }}
      onTimeUpdate={event => setPosition(event.currentTarget.currentTime)}
      onPlay={() => setPlaying(true)} onPlaying={() => setBuffering(false)}
      onWaiting={() => setBuffering(true)}
      onPause={() => { setPlaying(false); setBuffering(false); }}
      onEnded={() => { setPlaying(false); setBuffering(false); }}
      onError={() => { setBuffering(false); setError('The recording could not be loaded.'); }} />}
    <button type="button" className={styles.play} onClick={toggle} disabled={!duration}
      aria-label={playing ? 'Pause spoken answer' : 'Play spoken answer'}>
      {playing ? <Pause size={17} aria-hidden /> : <Play size={17} aria-hidden />}
    </button>
    <div className={styles.playerTrack}>
      <div className={styles.playerLabel}><strong>Spoken answer</strong>
        <span>{formatTime(position)} / {duration ? formatTime(duration) : '–:––'}</span>
      </div>
      <input type="range" aria-label="Audio progress" aria-valuetext={formatTime(position) + ' of ' + formatTime(duration)}
        min={0} max={duration || 1} step={0.01} value={position} disabled={!duration}
        onChange={event => {
          const value = Number(event.target.value);
          if (media.current && duration) {
            media.current.currentTime = value;
            setPosition(value);
          }
        }} />
      {!error && (!duration || buffering) && <span className={styles.playerStatus} role="status">
        <LoaderCircle size={14} aria-hidden /> {buffering ? 'Buffering audio…' : 'Loading audio…'}
      </span>}
      {error && <span className={styles.playerStatus} role="alert">{error}</span>}
    </div>
  </div>;
}
