# SecureCam AI — Codex teknik geliştirme rehberi
Sürüm 1.0 | 6 Aralık 2026 | Mikroişlemciler dersi | Durum: planlama, fiziksel test yok

## 1. Proje bağlamı ve kapsam
Amaç düşük maliyetli, internet üzerinden çift yönlü kontrol edilebilen, yapay zekâ destekli bir güvenlik prototipi geliştirmek ve ders şartlarını karşılamaktır. Öncelik çalışan demo; gereksiz kurumsal mimari değil. Bilgisayar açıkken Python/YOLO insan ve seçili hayvan sınıflarını ayırır; kapalıyken ESP32 PIR ile bağımsız çalışır. Canlı video, MJPEG, yüz tanıma, sürekli kayıt, mobil uygulama, çoklu kamera, model eğitimi ve bulut veritabanı kapsam dışıdır.

## 2. Kesinleşen donanım ve satın alma durumu
Komponentci sepeti (kargo hariç, kullanıcı ekranındaki fiyatlar):
- ESP32-S3 N16R8 + OV3660, KSTK-1351 — 1 adet, 929,94 TL.
- Arduino buzzer ses kartı — 1 adet, 28,85 TL.
- HC-SR501 PIR — 1 adet, 54,51 TL.
- MB102 830 pin breadboard — 1 adet, 60,93 TL.
- 40'lı dişi-dişi jumper — 36,10 TL; 40'lı erkek-dişi jumper — 35,91 TL.
- 1000 µF 16 V elektrolitik kondansatör — 1 adet, 4,53 TL (opsiyonel).
- Toplam: 1.150,77 TL kalem toplamı; ekran sepet toplamı 1.150,81 TL (0,04 TL fark, mağaza hesaplaması doğrulanmadı).
- Evde bulunması gerekenler: uygun USB-C veri kablosu ve kararlı 5 V / 2 A USB adaptör; yoksa temin edilir.
Kart bağlantısı: https://www.komponentci.net/esp32-s3-n16r8-esp32-cam-ov3660-24ghz-wi-fi-ble-kamera-gelistirme-karti-pmu62643

Donanım engelleri: paket içeriğinde kameranın kesin varlığı, lehimli header, gerçek kamera pin haritası, iki boş GPIO, USB beslemesinde 5 V çıkışı ve buzzer sürücü/3,3 V lojik uyumu henüz doğrulanmadı. Fotoğrafta header ayrı görünüyor. N16R8 tek başına kart pinout'u değildir. GPIO14/21 dahil hiçbir numara kesin kabul edilmez. Fiziksel kart geldikten sonra üretici şeması, kart etiketi ve örnek kod ile doğrula. PIR 5 V besleme ve standart modülde 3,3 V OUT; gerçek çıkışı kontrol et. Buzzer beslemesi ve tetikleme polaritesi modül belgesine göre seçilir; GPIO'dan yük akımı çekilmez. Ortak GND, GPIO'ya 5 V uygulanmaz. Kondansatörü ilk testte takma; gerekiyorsa doğrulanmış 5 V hattına doğru polariteyle ekle. USB ve dış beslemeyi kontrolsüz birleştirme. Kart breadboard'a sığmazsa jumper kullan.

## 3. Yazılım mimarisi ve kararlar
- Windows 11 + VS Code + Codex + Git; Python 3.11 önerisi, venv; PlatformIO + Arduino-ESP32 C++ firmware. Sürümler kurulum sırasında uyumlu ve sabitlenmiş olarak kaydedilir. GPU varsa CUDA, yoksa CPU; model ilk çalışmada indirilebilir.
- PC: FastAPI, Uvicorn, Ultralytics YOLO11n, PyTorch, OpenCV, HTTPX, SQLAlchemy + SQLite, Jinja2, HTML/CSS/JS, pytest. React, Docker, NestJS ve PostgreSQL yok.
- ESP32: esp32-camera, Wi-Fi, HTTPS Telegram Bot API, yerel HTTP API, GPIO ve durum makinesi. Kamera tek sahipli; eşzamanlı çekimleri mutex/kuyruk ile yönet, framebuffer her durumda iade edilir.
- PC ile ESP32 aynı yerel ağda; cihaz IP'si yapılandırılabilir. Web paneli PC üzerinde çalışır. İnternetten kontrol için Telegram zorunlu; uzaktan web erişimi gerekirse doğrulanmış HTTPS tüneli veya VPN. Port yönlendirme ve anonim kamera yayını yok.
- Telegram komutlarını yalnız ESP32 getUpdates ile alır. PC yalnız sendPhoto/sendMessage ile AI bildirimi gönderir. Bot token, izinli chat/user ID ve cihaz API anahtarı sır olarak saklanır; gerçek değerler Git'e girmez. TLS sertifikası ve cihaz saati doğrulanır; insecure TLS yok.

## 4. Modlar ve davranış sözleşmesi
Açılışta STANDALONE: sistem kuruluysa PIR yükselen kenarı fotoğraf + süreli buzzer + Telegram ham fotoğraf tetikler. Sensör ısınma süresi ve yeniden tetikleme engeli uygulanır. İnternet yoksa buzzer yine çalışır; başarısız fotoğraf gönderimi loglanır. Sınırsız kuyruk yok.
AI_ACTIVE: PC kameradan tekil JPEG alır ve analiz eder. PIR AI'yi tetiklemek zorunda değildir; bağımsız mod için hazır kalır. İnsan güvenlik bölgesinde ardışık karelerde doğrulanınca PC olay kaydeder, cihazdan alarm ister ve işaretli fotoğraf gönderir. Hayvan tek başına alarm oluşturmaz. AI sonucu kimlik veya niyet kanıtı değildir.
Heartbeat: PC yalnız son çekim ve inference sağlıklı ve güncelse her 5 s geçerli sinyal gönderir. ESP32 monotonic süreyle 15 s timeout sonrası STANDALONE'a döner. Süreler başlangıç ayarıdır; ağ kopması, PC kapanması, model hatası test edilir. Yeniden geçişte eski tetikler tekrar çalıştırılmaz.
Armed durumu ve alarm durumu ayrı tutulur. DISARM tüm otomatik alarmları kapatır; SİLENCE sadece mevcut alarmı susturur. Buzzer başlangıçta kapalı; süre sonunda otomatik susar (öneri 5 s). Tekrar bildirim aralığı 30 s, aynı olay için benzersiz event_id ile tekrar alarm önlenir. Mod geçişinde armed korunur; reboot sonrası armed varsayılanı yapılandırılır (öneri güvenli demo için pasif). Fiziksel kontrol için cihaz son otoritedir.

## 5. API sözleşmesi — önerilen, henüz uygulanmadı
Cihaz API, yerel ağ, X-Device-Key başlığı; hatalarda anlamlı HTTP kodları ve JSON error. Timeout 3–5 s başlangıç hedefi, sınırlı yeniden deneme. Anahtar yerel HTTP'de şifrelenmez: yalnız güvenilir ağ, internetten erişim yok; gerekirse VPN/TLS.
- GET /health -> {ok, camera_ok, uptime_ms}
- GET /status -> {mode, armed, alarm_active, camera_ok, pir_state, uptime_ms}
- GET /snapshot -> image/jpeg; hata 503; cache-control no-store.
- POST /heartbeat -> {ok:true}; yalnız sağlıklı PC gönderir.
- POST /control -> {action: ARM|DISARM|SILENCE|TRIGGER_ALARM, event_id?}; cihaz gerçek durumu döndürür. TRIGGER_ALARM yalnız armed ve AI_ACTIVE iken; tekrarlı event_id idempotent.
PC API: GET /api/health; GET /api/device/status; GET /api/device/snapshot; POST /api/device/control; GET /api/events (limit, offset, type, tarih); GET /api/events/{id}/image; GET/PUT /api/settings; GET/PUT /api/zone. Oturum doğrulama, CSRF koruması, güvenli çerezler (HTTPS'te Secure), girdi doğrulaması ve path traversal engeli. Cihaz erişilemezse 503/timeout, panelde offline; sahte başarı yok.
Telegram: /start /yardim /foto /durum /alarm_ac /alarm_kapat /sustur; /panel yalnız yapılandırılmış güvenli bağlantı varsa. Komutlar sadece izinli kullanıcı ve chat'ten. Polling kamera ve PIR döngüsünü bloke etmemeli; ağ işlemleri timeout'lu.

## 6. AI algoritması ve veri saklama
Başlangıç: 640x480 JPEG; 2–3 kare/s hedefi (ölçülmeden garanti değil), conf >= 0,60; person, cat, dog. Normalize 0–1 koordinatlı en az 3 noktalı polygon, geçerli alan kontrolü. İnsan bbox alt-orta noktasını polygon içinde test et (cv2.pointPolygonTest). Ardışık 2–3 karede ihlal ve 30 s cooldown; boş/geçersiz karede sayacı sıfırla. Kareler seri veya tek elemanlı kuyrukla işlenir, backlog oluşmaz. İlk demo için tek bölge. Olay fotoğrafında bbox ve bölge çiz; ham görüntüden ayrı dosya. Test fixture ile deterministik doğrulama, gerçek model ayrı smoke test.
SQLite: events(id UUID, created_at UTC, type, mode, person_count, confidence nullable, image_path nullable, notification_status, alarm_status); settings(key,value); system_logs(id, created_at, level, message). Fotoğraf dosyaları storage/snapshots altında, DB yalnız göreli yol. Limitli olay listesi ve saklama politikası (öneri 7 gün veya 200 olay, kullanıcı ayarı); demo görüntüleri izinli ortamdan. Bağımsız modda Telegram geçmişi temel kayıt; PC kapalıyken web arşivi garanti edilmez. Zamanlar UTC saklanır, panel Europe/Istanbul gösterir.

## 7. Repo iskeleti ve ortam ayarları
```text
SecureCam-AI/
  firmware/                 PlatformIO, include/, src/, test/
  app/                      main.py, config.py
    camera/                 kaynak arayüzü, mock ve ESP HTTP client
    detection/              YOLO adapter, polygon, event policy
    security/               auth, control, mode/health
    telegram/               PC gönderici
    database/               modeller, session, repository
    api/                    route modülleri
  templates/                Jinja2
  static/                   CSS, JS
  simulator/                sahte ESP32 HTTP servisi
  storage/snapshots/        gitignore
  tests/                    unit ve entegrasyon
  docs/                     bu rehber, pinout, progress, test kanıtları
  requirements.txt
  .env.example
  .gitignore
  README.md
```
.env.example önerilen anahtarlar: DEVICE_BASE_URL=http://127.0.0.1:8001, DEVICE_API_KEY=, TELEGRAM_BOT_TOKEN=, TELEGRAM_CHAT_ID=, TELEGRAM_USER_ID=, WEB_USERNAME=, WEB_PASSWORD_HASH=, SESSION_SECRET=, DATABASE_URL=sqlite:///./storage/securecam.db, YOLO_MODEL=yolo11n.pt, DETECTION_CONF=0.60, CAPTURE_FPS=2, HEARTBEAT_INTERVAL=5, HEARTBEAT_TIMEOUT=15, COOLDOWN_SECONDS=30. Gerçek sırlar .env veya firmware/include/secrets.h (gitignore); örnek dosyalar boş değerli. Portlar öneri: panel 8000, simulator 8001, fiziksel ESP HTTP 80. Önce çakışma kontrolü.

## 8. Aşamalı geliştirme ve kabul kriterleri
Aşama 0 — İskelet ve çalışma ortamı (donanım gerekmez)
- Boş repo veya var olan repo durumunu kontrol et; dosya silme veya overwrite yok. Python/PlatformIO varlık kontrolü, .venv, .gitignore, .env.example, README ve docs/PROGRESS.md.
- FastAPI GET /api/health, pytest smoke test; gerçek sır veya model indirme zorunluluğu yok.
- Kabul: servis 200 JSON, pytest geçer, git status temizlenebilir, kurulum komutları README'de. Bu aşama tamamlanmadan sonraki aşamaya geçme.

Aşama 1 — ESP32 simülatörü (donanım gerekmez)
- FastAPI tabanlı simulator ayrı portta cihaz API'sini taklit eder. Test JPEG veya üretilen görsel; armed, alarm, heartbeat timeout; kontrollü offline/invalid JPEG senaryosu.
- PC HTTP client ve mock webcam adapter; timeout, JPEG doğrulaması ve hata mesajı.
- Kabul: snapshot açılır, arm/disarm/silence çalışır, heartbeat kesilince 15 s sonra standalone; testler geçer.

Aşama 2 — AI çekirdeği (donanım gerekmez)
- YOLO adapter, CPU/GPU seçimi, webcam/fixture/simulator kaynakları. Bbox, sınıf, confidence, polygon ve ihlal politikasını ayrı modüller yap.
- Kabul: insan içerde -> olay, dışarda -> yok, kedi/köpek -> alarm yok; ardışık kare ve cooldown unit testleri; gerçek model smoke testi sonucu kaydedilir. Kamera yoksa fixture kullan.

Aşama 3 — Backend ve olay arşivi (donanım gerekmez)
- SQLite tabloları, event servis, işaretli JPEG, alarm API çağrısı, PC Telegram gönderici (token yoksa fake); heartbeat yalnız sağlıklı AI döngüsünde.
- Kabul: simülasyon ihlali DB ve fotoğraf oluşturur; duplicate olay kontrolü, alarm/bildirim başarısızlığında kayıt ve hata; restart sonrası kayıtlar korunur.

Aşama 4 — Basit web paneli (donanım gerekmez)
- Giriş, durum kartları, tek fotoğraf isteme, arm/disarm/silence, olay geçmişi, bölge düzenleme. İstatistik ve ayarlar basit; öncelik demo. Kimlik doğrulama ve CSRF.
- Kabul: simülatör ile uçtan uca kontrol, offline durumu, olay fotoğrafı erişimi; yetkisiz API isteği reddedilir. Canlı video yok.

Aşama 5 — Firmware temel geliştirme (derleme önce, donanım testi sonra)
- PlatformIO hedefini gerçek karttan doğrula; kamera profili seçilmeden pin uydurma. Durum makinesi, alarm süresi, PIR debounce/ısınma, heartbeat mantığı native test edilebilir. Donanım sürücülerini ayrı tut.
- Kabul: bağımsız mantık testleri geçer; gerçek kart profili doğrulanmışsa firmware build geçer. Kamera/pin testi donanım gelene kadar BLOCKED; sahte başarı yazma.

Aşama 6 — Fiziksel kurulum (donanım şart)
- Kutudan çıkan parçaları ve header lehimini incele; kesin pinout dokümante et. Önce sadece USB ile kart ve seri log; ardından kamera JPEG testi ve Wi-Fi; sonra PIR ve buzzer ayrı ayrı bağla. Güç kapalıyken bağlantı değiştir. Sensör besleme/lojik ve buzzer sürücüsünü doğrula.
- Kabul: en az 20 ardışık JPEG çekimi, PIR okuma, buzzer kontrollü çalışması, reset yok; GPIO haritası docs/PINOUT.md. Test ölçümleri kaydedilir; uyumsuzlukta satın alma gereksinimi ayrı bildirilir.

Aşama 7 — Bağımsız Telegram ve gerçek cihaz API (donanım şart)
- ESP32'den TLS ile fotoğraf ve komut polling; allowlist; alarm süresi, ağ kopması, yeniden bağlanma. Cihaz HTTP API simulator sözleşmesine uyar.
- Kabul: PC kapalı, adaptör ve Wi-Fi açıkken hareket -> buzzer + Telegram fotoğraf; mobil internetten /foto, /durum, /sustur, arm/disarm; izinsiz chat reddi. İnternet kesilince yerel alarm, cihaz donmaz.

Aşama 8 — Gerçek entegrasyon ve ders demosu (donanım şart)
- PC kaynağını gerçek ESP IP'sine çevir; 640x480 başlangıç, ölçülen fps; AI ve standalone geçişi. Gerekiyorsa kimlik doğrulamalı VPN/tünel; Telegram zaten internet kontrolünü sağlar.
- Kabul: insan bölgeye girince tek alarm + işaretli fotoğraf + arşiv; hayvan veya dış bölge alarm üretmez (fixture/izinli test); PC kapanınca 15 s civarı fallback, açılınca sağlıklı AI dönüşü; mobil internet Telegram testi; 30 dk kararlılık ve ölçülen fps/latency kaydı. Web uzaktan erişim yapılırsa ayrıca test; yapılmadıysa açıkça belirt.

Aşama 9 — Teslim
- README kurulum ve demo, güncel BOM, gerçek pinout, test matrisi, ekran görüntüleri, mimari ve kısıtlar. Git'te sır taraması. Öğretmen demosu: AI ihlali, Telegram uzaktan kontrol, PC kapatma ve bağımsız PIR.
- Kabul: başka bir kullanıcı README ile kurulumu anlayabiliyor; test sonuçları PASS/FAIL/BLOCKED ayrılmış; başarısız veya test edilmemiş iş tamamlandı sayılmaz.

## 9. Codex çalışma kuralları
Her aşama ayrı görev ve ayrı onay. Önce repo incele ve planı yaz, sonra yalnız o aşamanın dosyalarını değiştir. Var olan kullanıcı değişikliklerini koru; bağımlılıkları gereksiz büyütme. GitHub push, dış servis kurulumu, ücretli hizmet veya sır paylaşımı için açık onay al. Testleri gerçekten çalıştır; komut, çıkış kodu ve özet ver. Donanım testini simülasyonla karıştırma. Aşama sonunda değişen dosyalar, test sonucu, engeller, sonraki adım ve docs/PROGRESS.md güncellemesi; sonraki aşamaya kendiliğinden geçme. Her aşamada en küçük çalışan çözüm tercih edilir.

## 10. Yeni sohbet için ilk mesaj (kopyala)
SecureCam AI mikroişlemciler projemi VS Code Codex ile aşama aşama geliştireceğim. Eklediğim teknik rehberi proje bağlamı olarak kullan. Donanım sepeti hazır ama fiziksel kart ve pinout henüz doğrulanmadı. Önce Aşama 0 ile başlayalım. Mevcut repo durumumu kontrol etmek için gerekli adımları ver ve Codex'e doğrudan gönderebileceğim tek bir görev promptu hazırla. Her aşamanın çıktısını sana geri göndereceğim; testleri değerlendirip onaylamadan sonraki aşamaya geçmeyelim. Gereksiz teknoloji ve kapsam ekleme, gerçek test olmadan tamamlandı deme. Benim Windows/VS Code ortamıma uygun komutlar kullan.
