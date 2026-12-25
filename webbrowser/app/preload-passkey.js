'use strict';
// Passkeys (WebAuthn) im Gibeon Browser.
// Electron zeigt für Passkeys kein Auswahlfenster (Handy, Passwortmanager, Sicherheitsschlüssel) –
// fragt eine Seite nach einem Passkey, wartet sie sonst endlos (z. B. die PlayStation-Anmeldung
// von PS5 Remote). Darum:
//  - Die Seite erfährt, dass es keinen eingebauten Passkey gibt (kein „Passkey vom Gerät“, kein
//    Ausfüllen per Passkey) – viele Seiten bieten dann gleich das Passwort an.
//  - Fragt sie trotzdem, entscheidest du: mit Passwort weiter (die Seite bekommt sofort „abgebrochen“
//    und zeigt ihre anderen Anmeldewege) oder einen USB-Sicherheitsschlüssel verwenden.
// Läuft als Sitzungs-Preload in jeder Seite; die Änderung gilt nur für navigator.credentials.
const { contextBridge, ipcRenderer } = require('electron');

if (/^https?:$/.test(location.protocol)) {
  const frage = (art) => ipcRenderer.invoke('passkey-frage', String(art || ''), location.hostname);
  try {
    contextBridge.executeInMainWorld({
      func: (fragen) => {
        const c = navigator.credentials;
        const PKC = window.PublicKeyCredential;
        if (PKC) {
          try {
            PKC.isUserVerifyingPlatformAuthenticatorAvailable = () => Promise.resolve(false);
            PKC.isConditionalMediationAvailable = () => Promise.resolve(false);
            if (PKC.getClientCapabilities) {
              PKC.getClientCapabilities = () => Promise.resolve({ conditionalGet: false, conditionalCreate: false,
                passkeyPlatformAuthenticator: false, userVerifyingPlatformAuthenticator: false, hybridTransport: false });
            }
          } catch (_) { /* nicht änderbar */ }
        }
        if (!c || !c.get) return;
        const abgebrochen = () => new DOMException('Der Passkey wurde abgebrochen.', 'NotAllowedError');
        const huelle = (orig, art) => function (optionen) {
          if (!optionen || !optionen.publicKey) return orig.call(c, optionen);
          // stilles Ausfüllen per Passkey gibt es hier nicht
          if (optionen.mediation === 'conditional') return Promise.reject(abgebrochen());
          return Promise.resolve(fragen(art)).then((wahl) => {
            if (wahl === 'schluessel') return orig.call(c, optionen);
            throw abgebrochen();
          });
        };
        const get = c.get, create = c.create;
        try {
          Object.defineProperty(c, 'get', { value: huelle(get, 'anmelden'), configurable: true, writable: true });
          Object.defineProperty(c, 'create', { value: huelle(create, 'anlegen'), configurable: true, writable: true });
        } catch (_) { /* nicht änderbar */ }
      },
      args: [frage],
    });
  } catch (e) {
    console.error('Browser: Passkey-Hilfe', e && e.message);
  }
}
