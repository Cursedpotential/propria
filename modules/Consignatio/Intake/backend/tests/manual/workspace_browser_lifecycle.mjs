/** Close only a newly returned browser child bound to its exact retained fixture profile.
 * Inputs: ChildProcess, generated profile, bounded grace. Output: closure receipt.
 * Effects: signals that child only; preserves every profile/file. Adapted from parent
 * browser-lifecycle-activity-v3.mjs (a83eb57e43238f9efdfbbe08980df0ff7719ad861bef2edf5ff25a46c2c9bcef).
 */
export const CHROME = '/opt/google/chrome/chrome';
export function ownedArgs(profile) {
  return ['--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
    '--disable-background-networking', '--disable-component-update', '--disable-sync',
    '--remote-debugging-pipe', '--user-data-dir=' + profile, 'about:blank'];
}
export function verifyOwnedBinding(browser, profile) {
  if (!/^\/proof\/journey-(390|1440)-[A-Za-z0-9]{6}\/chrome-[A-Za-z0-9]{6}$/.test(profile)) {
    throw Error('Owned fixture profile binding unavailable');
  }
  const expected = [CHROME, ...ownedArgs(profile)];
  if (browser?.spawnfile !== CHROME || browser.spawnargs.length !== expected.length
      || browser.spawnargs.some((value, index) => value !== expected[index])) {
    throw Error('Owned browser arguments differ');
  }
}
export async function stopOwnedBrowser(browser, profile, graceMs = 3000) {
  verifyOwnedBinding(browser, profile);
  const ended = () => browser.exitCode !== null || browser.signalCode !== null;
  if (!browser.pid) return { spawned: false, closed: true, profileRetained: true };
  const wait = () => new Promise(resolve => {
    let done = false;
    const finish = () => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      browser.removeListener('exit', finish);
      browser.removeListener('close', finish);
      resolve(ended());
    };
    const timer = setTimeout(finish, graceMs);
    browser.once('exit', finish);
    browser.once('close', finish);
    if (ended()) finish();
  });
  if (!ended()) {
    const pending = wait();
    browser.kill('SIGTERM');
    await pending;
  }
  let forced = false;
  if (!ended()) {
    forced = true;
    const pending = wait();
    browser.kill('SIGKILL');
    await pending;
  }
  if (!ended()) throw Error('Owned browser did not close; profile retained');
  return { spawned: true, closed: true, forced, profileRetained: true };
}

/** Run one operation with mandatory browser closure before persisting its cleanup receipt.
 * Inputs: exact owned child/profile, async operation and receipt callback. Output: operation result.
 * Effects: finally closes the child even if setup, assertions or evidence persistence fail.
 */
export async function withOwnedCleanup(browser, profile, operation, saveCleanup) {
  try { return await operation(); }
  finally {
    const result = await stopOwnedBrowser(browser, profile);
    await saveCleanup(result);
  }
}
