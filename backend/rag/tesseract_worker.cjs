// Run the Tesseract WebAssembly engine when a native CLI is unavailable.
const path = require('node:path');
const { createWorker } = require(path.resolve(process.env.TESSERACT_JS_MODULE));

async function main() {
  const chunks = [];
  for await (const chunk of process.stdin) chunks.push(chunk);
  const worker = await createWorker(process.argv[2], 1, {
    langPath: process.env.TESSERACT_JS_LANG_PATH || undefined,
    cachePath: process.env.TESSERACT_JS_CACHE_PATH || undefined,
    ...(process.env.TESSERACT_JS_LANG_PATH ? { gzip: false } : {}),
  });
  try {
    const { data } = await worker.recognize(Buffer.concat(chunks));
    process.stdout.write(data.text);
  } finally {
    await worker.terminate();
  }
}

main().catch((error) => {
  console.error(error.message);
  process.exitCode = 1;
});
