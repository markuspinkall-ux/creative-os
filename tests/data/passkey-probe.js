global.location = { protocol: 'https:', hostname: 'my.account.sony.com' };
let echteAufrufe = 0;
Object.defineProperty(globalThis, 'navigator', { value: { credentials: { get: async (o) => { echteAufrufe++; return 'cred'; }, create: async () => 'neu' } }, configurable: true });
global.window = { PublicKeyCredential: { isUserVerifyingPlatformAuthenticatorAvailable: () => Promise.resolve(true), isConditionalMediationAvailable: () => Promise.resolve(true) } };
global.DOMException = class extends Error { constructor(m, n) { super(m); this.name = n; } };
require(process.argv[2]); global.__run();
(async () => {
  const out = {};
  out.plattform = await window.PublicKeyCredential.isUserVerifyingPlatformAuthenticatorAvailable();
  out.conditional = await window.PublicKeyCredential.isConditionalMediationAvailable();
  try { await navigator.credentials.get({ publicKey: {}, mediation: 'conditional' }); out.cond = 'ok'; } catch (e) { out.cond = e.name; }
  global.__antwort = 'passwort';
  try { await navigator.credentials.get({ publicKey: {} }); out.pw = 'ok'; } catch (e) { out.pw = e.name; }
  global.__antwort = 'schluessel';
  out.key = await navigator.credentials.get({ publicKey: {} });
  out.pwd = await navigator.credentials.get({ password: true });
  out.gefragt = global.__gefragt; out.echte = echteAufrufe;
  console.log(JSON.stringify(out));
})();
