import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';

export function PanelHeading({ icon: Icon, title, description, action }: {
  icon: LucideIcon; title: ReactNode; description?: ReactNode; action?: ReactNode;
}) {
  return <header className="panel-heading">
    <span className="tile-icon"><Icon size={19} aria-hidden /></span>
    <div><h2>{title}</h2>{description && <p className="muted">{description}</p>}</div>
    {action && <div className="panel-heading-action">{action}</div>}
  </header>;
}

export function EmptyState({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) {
  return <div className="workspace-empty">
    <span className="tile-icon"><Icon size={21} aria-hidden /></span>
    <strong>{title}</strong>
    {children && <div className="muted">{children}</div>}
  </div>;
}

export function DataTable({ title, columns, children }: { title: string; columns: string[]; children: ReactNode }) {
  return <div className="data-table-wrap" role="region" aria-label={title} tabIndex={0}>
    <table className="data-table" role="table">
      <caption className="visually-hidden">{title}</caption>
      <thead role="rowgroup"><tr role="row">{columns.map(column => <th key={column} scope="col">{column}</th>)}</tr></thead>
      <tbody role="rowgroup">{children}</tbody>
    </table>
  </div>;
}
