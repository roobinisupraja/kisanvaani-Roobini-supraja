'use client';
import { useEffect, useRef, useState } from 'react';

import { LoaderCircle, Mic, Pause, Play, Square } from 'lucide-react';
import type { AudioPayload } from '../lib/types';
import { encodeWave } from '../lib/audio';
import styles from './assistant.module.css';

interface Capture {
  chunks: Float32Array[];
  samples: number;
  stream?: MediaStream;
  context?: AudioContext;
  node?: AudioWorkletNode;
  rate: number;
}

function close(current: Capture | null) {
  if (!current) return;
  current.stream?.getTracks().forEach(track => track.stop());
  current.node?.disconnect();
  if (current.context && current.context.state !== 'closed') current.context.close().catch(() => {});
}

export function Recorder({ onReady, disabled }: { onReady: (file: File) => void; disabled: boolean }) {
  const active = useRef<Capture | null>(null);
  const generation = useRef(0);
  const [state, setState] = useState('idle');
  const [error, setError] = useState('');
  useEffect(() => () => {
    generation.current++;
    close(active.current);
    active.current = null;
  }, []);

  function stop() {
    const captured = active.current;
    if (!captured) return;
    generation.current++;
    active.current = null;
    close(captured);
    setState('idle');
    if (captured.samples >= captured.rate / 5) onReady(encodeWave(captured.chunks, captured.rate));
    else setError('Record for a little longer, or upload a WAV file.');
  }

  async function start() {
    setError('');
    const Audio = window.AudioContext || (window as Window & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
    if (!navigator.mediaDevices?.getUserMedia || !Audio || !window.AudioWorkletNode) {
      setError('Microphone recording needs a secure origin and a supported browser. You can upload a WAV file or type.');
      return;
    }
    const attempt = ++generation.current;
    const captured: Capture = { chunks: [], samples: 0, rate: 0 };
    active.current = captured;
    setState('starting');
    try {
      captured.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (attempt !== generation.current) { close(captured); return; }
      captured.context = new Audio();
      captured.rate = captured.context.sampleRate;
      await captured.context.audioWorklet.addModule('/capture-pcm.js');
      await captured.context.resume();
      if (attempt !== generation.current) { close(captured); return; }
      const source = captured.context.createMediaStreamSource(captured.stream);
      captured.node = new AudioWorkletNode(captured.context, 'capture-pcm');
      captured.node.port.onmessage = ({ data }) => {
        if (active.current !== captured) return;
        const remaining = Math.floor(25 * captured.rate) - captured.samples;
        captured.chunks.push(data.subarray(0, remaining));
        captured.samples += Math.min(remaining, data.length);
        if (captured.samples >= 25 * captured.rate) stop();
      };
      source.connect(captured.node);
      captured.node.connect(captured.context.destination);
      setState('recording');
    } catch (exc) {
      close(captured);
      if (attempt !== generation.current) return;
      active.current = null;
      setState('idle');
      setError(exc instanceof Error && exc.name === 'NotAllowedError' ? 'Microphone permission denied. Upload WAV or type your question.'
        : 'Microphone unavailable. Upload WAV or type your question.');
    }
  }

  return <div className={styles.recorder} lang="en">
    <button type="button" className={styles.record} data-recording={state === 'recording'} disabled={disabled || state === 'starting'}
      onClick={state === 'recording' ? stop : start}>
      {state === 'recording' ? <Square size={17} aria-hidden /> : <Mic size={18} aria-hidden />}
      {state === 'recording' ? 'Stop recording' : state === 'starting' ? 'Waiting for microphone…' : 'Record question'}
    </button>
    {state === 'recording' && <p className={styles.recordStatus} role="status">Recording · 25 seconds max</p>}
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
