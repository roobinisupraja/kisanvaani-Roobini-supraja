'use client';
import { Globe2, UserRound } from 'lucide-react';
import { LanguageSelect } from '../../components/shell';
import { PageHeading } from '../../components/primitives';
import { useSession } from '../../components/session';
import { PanelHeading } from '../../components/workspace-ui';

export default function Profile() {
  const { profile, t } = useSession();
  if (!profile) return null;
  return <div className="stack product-page">
    <PageHeading title={t('profile')} description="View your cooperative account and update your language preference for this session." />
    <div className="settings-layout">
      <section className="panel stack">
        <PanelHeading icon={UserRound} title="Cooperative account" />
        <div className="profile-heading"><span className="avatar" aria-hidden>{profile.name.slice(0, 1).toLocaleUpperCase()}</span><h2>{profile.name}</h2></div>
        <dl className="profile-fields" lang="en">
          <div><dt>Account ID</dt><dd>{profile.subject}</dd></div>
          <div><dt>Role</dt><dd className="order-status">{profile.role.replaceAll('_', ' ')}</dd></div>
          {profile.district && <div><dt>District</dt><dd>{profile.district}</dd></div>}
        </dl>
      </section>
      <section className="panel stack">
        <PanelHeading icon={Globe2} title={t('language')} description="Applies to navigation and new assistant requests." />
        <div><LanguageSelect accessibleLabel="Preferred language" /></div>
      </section>
    </div>
  </div>;
}
