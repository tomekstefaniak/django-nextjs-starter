import { Header } from "../components/Header";


export default function HomePage() {
  return (
    <>
      <Header />
      <main className="flex flex-col items-center gap-32 bg-linear-to-b from-white via-gray-50 to-white px-6 py-32 text-center">
        <div className="flex min-h-[70vh] flex-col items-center justify-center gap-4">
          <h1 className="text-4xl font-semibold tracking-tight md:text-6xl">App</h1>
          <p className="max-w-md text-lg text-gray-600 md:text-xl">
            Everything you need to get started.
          </p>
        </div>
      </main>
    </>
  );
}
