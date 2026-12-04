import './globals.css';
import { SessionProvider } from './ui/session';

export const metadata = { title: 'KisanVaani', description: 'Cooperative information and crop support' };

export default function RootLayout({ children }) {
  return <html lang="en" suppressHydrationWarning>
    <body><SessionProvider>{children}</SessionProvider></body>
  </html>;
}
