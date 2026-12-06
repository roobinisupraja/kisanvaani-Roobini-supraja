'use client';
import { LanguageSelect } from '../../components/shell';
import { PageHeading } from '../../components/primitives';
import { useSession } from '../../components/session';
export default function Profile() {
  const { profile, t } = useSession();
  if (!profile) return null;
  return <div className="stack"><PageHeading title={t('profile')} /><section className="panel profile-panel"><div className="profile-heading"><span className="avatar" aria-hidden>{profile.name.slice(0, 1).toLocaleUpperCase()}</span><h2>{profile.name}</h2></div>
    <dl className="fact-grid" lang="en"><div><dt>Account</dt><dd>{profile.subject}</dd></div>
      <div><dt>Role</dt><dd>{profile.role.replaceAll('_', ' ')}</dd></div>
      {profile.district && <div><dt>District</dt><dd>{profile.district}</dd></div>}
    </dl></section><section className="panel profile-panel"><h2>{t('language')}</h2><LanguageSelect /></section></div>;
}
