import { useEffect, useState } from 'react';
import { errorMessage, type Api } from './api';
import type { Remote } from './types';

export function useRemote<T>(api: Api, load: (api: Api, key: string) => Promise<T>, key = ''): Remote<T> {
  const [result, setResult] = useState<{ key: string; api: Api; data: T | null; error: string }>();
  const [version, setVersion] = useState(0);
  useEffect(() => {
    if (!key) return;
    let current = true;
    load(api, key).then(data => {
      if (current) setResult({ key, api, data, error: '' });
    }).catch(error => {
      if (current) setResult({ key, api, data: null, error: errorMessage(error) });
    });
    return () => { current = false; };
  }, [api, key, load, version]);
  const selected = key && result?.key === key && result.api === api ? result : null;
  return {
    data: selected?.data ?? null,
    error: selected?.error ?? '',
    busy: Boolean(key && !selected),
    refresh: () => { setResult(undefined); setVersion(value => value + 1); },
  };
}

