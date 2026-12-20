'use strict';
// Brücke zwischen der Video-Seite und dem Hauptprozess
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('mp', {
  start: () => ipcRenderer.invoke('mp:start'),
  vollbild: (an) => ipcRenderer.send('mp:vollbild', !!an),
  beiNeu: (fn) => ipcRenderer.on('mp:laden', (_e, r) => fn(r)),
});
