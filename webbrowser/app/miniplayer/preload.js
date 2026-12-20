'use strict';
// Brücke zwischen der Player-Seite und dem Hauptprozess (nur diese vier Aufrufe)
const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('mp', {
  start: () => ipcRenderer.invoke('mp:start'),
  pruefen: (text) => ipcRenderer.invoke('mp:pruefen', String(text || '')),
  schliessen: () => ipcRenderer.send('mp:schliessen'),
  vollbild: (an) => ipcRenderer.send('mp:vollbild', !!an),
});
