import { Suspense } from 'react';
import { Assistant } from '../../components/assistant';

export default function AssistantPage() {
  return <Suspense fallback={<p role="status">Loading assistant…</p>}><Assistant /></Suspense>;
}

