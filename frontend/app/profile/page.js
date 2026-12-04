'use client';
import { useSession } from '../ui/session';
export default function Profile() {
  const { profile, t } = useSession();
  return <section className="panel"><h1>{t('profile')}</h1><p>{profile.name}</p>
    <dl className="fact-grid" lang="en"><div><dt>Account</dt><dd>{profile.subject}</dd></div>
      <div><dt>Role</dt><dd>{profile.role.replaceAll('_', ' ')}</dd></div>
      {profile.district && <div><dt>District</dt><dd>{profile.district}</dd></div>}
    </dl></section>;
}
