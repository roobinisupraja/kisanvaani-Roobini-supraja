import Link from 'next/link';
import { MapPinOff } from 'lucide-react';
import { EmptyState } from '../components/workspace-ui';

export default function NotFound() {
  return <div className="product-page">
    <section className="panel">
      <h1>Page not found</h1>
      <EmptyState icon={MapPinOff} title="This page is unavailable">
        <Link className="button" href="/">Back to farmer dashboard</Link>
      </EmptyState>
    </section>
  </div>;
}
