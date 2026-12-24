'use strict';
// Links und Kanalnamen erkennen (wie shell/creative_shell/miniplayer.py) und die Adresse des
// offiziellen eingebetteten Players von YouTube bzw. Twitch bauen.

const HERKUNFT = 'https://markuspinkall-ux.github.io/';
const PARENT = new URL(HERKUNFT).hostname;
const YT_ID = /^[A-Za-z0-9_-]{11}$/;
const KANAL = /^[A-Za-z0-9_]{2,25}$/;
const LISTE = /^[A-Za-z0-9_-]{2,64}$/;

function quelle(text) {
  let t = String(text || '').trim();
  if (!t) return null;
  if (YT_ID.test(t) && !/^[A-Za-z]+$/.test(t)) return { art: 'youtube', video: t };
  if (t.toLowerCase().startsWith('twitch:')) {
    const name = t.split(':').slice(1).join(':').trim();
    return KANAL.test(name) ? { art: 'twitch', kanal: name.toLowerCase() } : null;
  }
  if (KANAL.test(t)) return { art: 'twitch', kanal: t.toLowerCase() };
  if (!t.includes('://')) t = 'https://' + t;
  let u;
  try { u = new URL(t); } catch (_) { return null; }
  if (u.protocol !== 'https:' && u.protocol !== 'http:') return null;
  const host = u.hostname.toLowerCase().replace(/^www\./, '').replace(/^m\./, '');
  const teile = u.pathname.split('/').filter(Boolean);
  const q = u.searchParams;
  if (['youtube.com', 'music.youtube.com', 'youtube-nocookie.com'].includes(host)) {
    let video = q.get('v') || '';
    if (!video && teile.length >= 2 && ['live', 'shorts', 'embed', 'v'].includes(teile[0])) video = teile[1];
    const liste = q.get('list') || '';
    const l = LISTE.test(liste) ? { liste } : {};
    if (video && YT_ID.test(video)) return { art: 'youtube', video, ...l };
    if (l.liste) return { art: 'youtube', liste: l.liste };
    return null;
  }
  if (host === 'youtu.be' && teile.length && YT_ID.test(teile[0])) return { art: 'youtube', video: teile[0] };
  if (host === 'twitch.tv' || host === 'player.twitch.tv') {
    if (host === 'player.twitch.tv') {
      const kanal = q.get('channel') || '';
      return KANAL.test(kanal) ? { art: 'twitch', kanal: kanal.toLowerCase() } : null;
    }
    if (teile.length >= 2 && teile[0] === 'videos' && /^\d+$/.test(teile[1])) return { art: 'twitch', vod: teile[1] };
    if (teile.length && KANAL.test(teile[0])) return { art: 'twitch', kanal: teile[0].toLowerCase() };
  }
  return null;
}

function einbettung(q) {
  if (q.art === 'youtube') {
    if (q.video) {
      const extra = q.liste ? `&list=${encodeURIComponent(q.liste)}` : '';
      return `https://www.youtube-nocookie.com/embed/${q.video}?autoplay=1&rel=0&playsinline=1${extra}`;
    }
    return `https://www.youtube-nocookie.com/embed/videoseries?list=${encodeURIComponent(q.liste)}&autoplay=1&rel=0`;
  }
  const base = `https://player.twitch.tv/?parent=${PARENT}&autoplay=true&muted=false`;
  return base + (q.vod ? `&video=v${q.vod}` : `&channel=${q.kanal}`);
}

// Chat zum Stream: Twitch-Pop-out-Chat des Kanals bzw. YouTube-Live-Chat ("" = keiner)
function chatAdresse(q) {
  if (!q) return '';
  if (q.art === 'twitch') return q.kanal ? `https://www.twitch.tv/popout/${q.kanal}/chat?popout=` : '';
  return q.video ? `https://www.youtube.com/live_chat?is_popout=1&v=${q.video}` : '';
}

module.exports = { quelle, einbettung, chatAdresse, HERKUNFT, PARENT };
