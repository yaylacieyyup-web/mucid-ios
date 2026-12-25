// Uygulama köprüsü: oyunun can reklamını gerçek AdMob ödüllü reklamına bağlar,
// patent belgesini iPhone'un paylaş menüsüyle paylaştırır.
// Kimlikler derlemede ios-config.json'dan gelir (__REWARD_ID__, __AD_TEST__).
import { Capacitor } from '@capacitor/core';
import { AdMob, RewardAdPluginEvents } from '@capacitor-community/admob';
import { Filesystem, Directory } from '@capacitor/filesystem';
import { Share } from '@capacitor/share';

const REWARD_ID = __REWARD_ID__;
const TEST = __AD_TEST__;
let initP = null, loaded = false, loading = null;

function init() {
  if (initP) return initP;
  initP = (async () => {
    try {
      const ci = await AdMob.requestConsentInfo();
      if (ci.isConsentFormAvailable && ci.status === 'REQUIRED') await AdMob.showConsentForm();
    } catch (e) {}
    try {
      const t = await AdMob.trackingAuthorizationStatus();
      if (t.status === 'notDetermined') await AdMob.requestTrackingAuthorization();
    } catch (e) {}
    await AdMob.initialize({ initializeForTesting: TEST });
  })().catch(() => {}).finally(() => {
    // izin pencereleri ve reklam altyapısı iOS'un ses ayarını değiştirebilir:
    // ses ayarını yeniden iste ve oyunun sesini temiz baştan kur
    audioReset();
    setTimeout(() => window.dispatchEvent(new Event('nativewake')), 800);
  });
  return initP;
}

function load() {
  if (loaded) return Promise.resolve(true);
  if (loading) return loading;
  loading = (async () => {
    await init();
    try { await AdMob.prepareRewardVideoAd({ adId: REWARD_ID, isTesting: TEST }); loaded = true; }
    catch (e) { loaded = false; }
    loading = null;
    return loaded;
  })();
  return loading;
}

const wait = (p, ms) => Promise.race([p, new Promise(r => setTimeout(() => r(false), ms))]);

async function show(kind) {
  const ok = await wait(load(), 9000);
  if (!ok) return true; // reklam yoksa (internet yok, dolum yok) oyuncuyu cezalandırma
  loaded = false;
  let rewarded = false, done, closed = new Promise(r => (done = r));
  const hs = [await AdMob.addListener(RewardAdPluginEvents.Dismissed, () => done())];
  try {
    await AdMob.showRewardVideoAd(); // ödül kazanılınca çözülür (reklam hâlâ açıkken)
    rewarded = true;
    await wait(closed, 120000);
  } catch (e) {
    const code = e && (e.code || e.errorMessage || e.message || '');
    // kapatıldıysa ödül yok; gösterilemediyse oyuncuyu cezalandırma
    rewarded = !/CANCELLED/.test(String(code));
  } finally {
    hs.forEach(h => h && h.remove && h.remove());
    audioReset();
    setTimeout(load, 1500);
  }
  return rewarded;
}

// Patent belgesi: resmi geçici klasöre yaz, iPhone'un paylaş menüsünü aç
async function shareImage(dataUrl, name, text) {
  const data = String(dataUrl).split(',')[1];
  const f = await Filesystem.writeFile({ path: name || 'mucid-patent.png', data, directory: Directory.Cache });
  try {
    await Share.share({ title: 'Mucid patent belgem', text: text || '', files: [f.uri], dialogTitle: 'Patent belgeni paylaş' });
    return 'ok';
  } catch (e) {
    if (/cancel/i.test(String((e && (e.message || e.code)) || ''))) return 'cancel';
    throw e;
  }
}

function audioReset() {
  try { if (navigator.audioSession) navigator.audioSession.type = 'playback'; } catch (e) {}
  setTimeout(() => window.dispatchEvent(new Event('nativeaudioreset')), 250);
}

// iPhone'un sessiz düğmesi açıkken de oyun sesi ve müzik çalsın:
// iOS 17+ için Audio Session API, daha eskiler için ilk dokunuşta sessiz bir <audio> döngüsü
function audioPlayback() {
  try { if (navigator.audioSession) { navigator.audioSession.type = 'playback'; return; } } catch (e) {}
  const a = new Audio('sessiz.mp3');
  a.loop = true; a.setAttribute('playsinline', '');
  const kick = () => { a.play().catch(() => {}); };
  ['touchend', 'pointerup', 'click'].forEach(ev => addEventListener(ev, kick, { once: true, capture: true }));
  document.addEventListener('visibilitychange', () => { if (document.hidden) a.pause(); else kick(); });
}

if (Capacitor.isNativePlatform()) {
  audioPlayback();
  window.MUCID_APP = true;
  window.NativeAd = {
    show,
    shareImage,
    prep: () => { load(); },
    privacy: async () => {
      await init();
      // gizlilik formu yalnızca gereken bölgelerde (AB vb.) vardır; yoksa oyun bilgi gösterir
      try {
        const ci = await AdMob.requestConsentInfo();
        if (ci && ci.privacyOptionsRequirementStatus === 'REQUIRED') { await AdMob.showPrivacyOptionsForm(); audioReset(); return 'form'; }
      } catch (e) {}
      return 'none';
    },
  };
  // izin pencereleri oyuncu menüye geçince (prep) ya da ilk reklamda çıkar
}
