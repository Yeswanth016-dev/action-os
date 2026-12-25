// Start an owned API only when the default local API is unavailable.
export async function ensureApi({probe, start, wait, customTarget = false, attempts = 40}) {
  if (await probe()) return null;
  if (customTarget) throw new Error('The configured ACTION_OS_API_URL is unavailable.');
  const child = start();
  try {
    for (let i = 0; i < attempts; i++) {
      if (child.exitCode !== null || child.startError) {
        throw new Error('The local API could not start. Check the Python environment and API log.');
      }
      if (await probe()) return child;
      await wait();
    }
    throw new Error('The local API did not become ready. Check the API log.');
  } catch (error) {
    child.kill();
    throw error;
  }
}
