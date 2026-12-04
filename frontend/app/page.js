import Link from 'next/link';

export default function Home() {
  return (
    <main>
      <h1>KisanVaani</h1>
      <p>Multilingual voice assistant for farmers</p>
      <Link href="/crop-photo">Check a crop photo</Link>
    </main>
  );
}
