import './globals.css';
import './workspace.css';
import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { SessionProvider } from '../components/session';

export const metadata: Metadata = { title: 'KisanVaani', description: 'Cooperative information and crop support' };

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en" suppressHydrationWarning>
    <body><SessionProvider>{children}</SessionProvider></body>
  </html>;
}

