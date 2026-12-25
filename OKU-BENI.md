# Mucid · iOS uygulaması

Oyunun web sürümü ([mucid](https://github.com/yaylacieyyup-web/mucid)) Capacitor ile iPhone uygulamasına paketlenir. Mac gerekmez; derlemeyi GitHub Actions'ın macOS makineleri yapar. Yapı 44-ios ile aynıdır.

- `www/` · oyunun kendisi. `mucid` reposundan `python3 scripts/build_www.py` ile üretilir, elle düzenlenmez. Yazı tipleri içine gömülüdür, oyun internetsiz açılır. Bölüm kilidi kapalı değilse derleme durur.
- `src/native.js` · can reklamını AdMob ödüllü reklamına bağlar (önce gizlilik onayı UMP, sonra iOS izleme izni ATT), patent belgesini iPhone'un paylaş menüsüyle paylaştırır, sessiz düğmesi açıkken de ses çalar. Uygulamada giriş ekranı yoktur.
- `ios-config.json` · paket kimliği (`com.yaylacigames.mucid`), sürüm ve AdMob kimlikleri. Şu an Google'ın resmi **test** kimlikleri var (`adTest: true`).
- `scripts/configure.py` · Info.plist, yalnızca iPhone + dikey ekran, ikon ve açılış ekranı.
- `scripts/asc_sign.py` · CI için geçici App Store imzası; paket kimliği yoksa oluşturur.
- `magaza/` · App Store metinleri (`tr.json`), inceleme notları ve 6 ekran görüntüsü (6.9").

## Yapılacaklar (sırayla)
1. **Anahtarlar:** Repo > Settings > Secrets and variables > Actions'a 44-ios'taki dört anahtarı ekle: `APPLE_TEAM_ID`, `ASC_KEY_ID`, `ASC_ISSUER_ID`, `ASC_KEY_P8`.
2. **Actions → Hazırlık → Run workflow:** anahtarları kontrol eder, `com.yaylacigames.mucid` paket kimliğini oluşturur.
3. **App Store Connect:** Uygulamalar → + → Yeni uygulama: ad **Mucid**, dil Türkçe, paket kimliği `com.yaylacigames.mucid`, SKU `mucid`.
4. **AdMob:** Mucid için iOS uygulaması ve bir ödüllü reklam birimi oluştur; `ios-config.json`'a yaz, `adTest`'i `false` yap, `python3 scripts/build_www.py` çalıştır.
5. **Actions → iOS → Run workflow:** imzalı derler ve TestFlight'a yükler.
6. **Actions → App Store sayfası → Run workflow (`yaz`):** metinleri, ekran görüntülerini, kategoriyi (Bulmaca), yaş derecesini ve fiyatı (ücretsiz) yazar.

## Oyunu güncelleme
`mucid` reposunda değişiklik yapınca bu repoda `python3 scripts/build_www.py` çalıştırıp `www/`'yi gönder.
