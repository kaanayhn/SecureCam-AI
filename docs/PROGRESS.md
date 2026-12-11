# SecureCam AI — İlerleme kaydı

## 6 Aralık 2026 — Aşama 0

Teknik rehber kök dizindeki özgün konumunda korundu. Başlangıçta yalnızca rehberi içeren dizinde `main` dalıyla yerel Git deposu başlatıldı. Servis ve test iskeleti, PowerShell kurulum komutları, kimlik bilgisi alanları boş bırakılan `.env.example` ve Git dışlama kuralları eklendi.

### Geliştirme ortamı

| Bileşen | Doğrulanan sonuç |
| --- | --- |
| Python | `python` 3.13.0, proje `.venv` ortamı 3.11.9 |
| Python Launcher | 3.13.0. `py -0p` doğrulamasında Python 3.13 ve 3.11 listelendi. |
| pip | PATH üzerinde 24.2, proje `.venv` ortamında 24.0 |
| Git | 2.56.0.windows.1 |
| PlatformIO | Core 6.2.0, VS Code eklentisi 3.3.4. Core kullanıcı dizinindeki PlatformIO ortamında. |
| 8000 ve 8001 | Başlangıçta boştu. HTTP testi bittikten sonra iki port için de yerel TCP veya UDP kaydı görülmedi. |

İlk korumalı oturumda `py` Python kurulumlarını listeleyemedi ve VS Code CLI günlük klasörüne yazarken `EPERM` bildirdi. CLI yine de eklenti sürümünü döndürdü. Python Launcher ve PlatformIO Core, izinli doğrulamada çalıştı.

İlk Git deposunu korumalı Windows hesabı oluşturduğu için Git sahiplik hatası verdi. Boş meta veri geçici dizine taşındı ve depo Windows kullanıcı hesabıyla yeniden başlatıldı. `git status` ve örnek yollarla yapılan `.gitignore` kontrolleri geçti. Proje dosyaları henüz ilk commit için bekliyor. Uzak depo tanımlı değil.

### Test kanıtı

| Kontrol | Sonuç |
| --- | --- |
| `.venv\Scripts\python.exe -m pip install -r requirements.txt` | Çıkış kodu `0`. |
| `.venv\Scripts\python.exe -m pip check` | Çıkış kodu `0`. Bağımlılık çakışması yok. |
| `.venv\Scripts\python.exe -m pytest -q -W error` | Çıkış kodu `0`, 1 test geçti. İlk çalıştırmadaki Starlette `TestClient` uyarısı, testin doğrudan HTTPX `ASGITransport` kullanmasıyla giderildi. |
| Uvicorn ile `GET http://127.0.0.1:8000/api/health` | Çıkış kodu `0`, HTTP `200`, `application/json`, `{"ok":true}`. Test sunucusu kapandı. |

## 6 Aralık 2026 — SC-000-FIX

- `GET /api/health`, HTTP `200` ve `{"status":"ok","service":"securecam-ai"}` döndürüyor. Python 3.11.9 ile başlatılan Uvicorn üzerinden gerçek HTTP isteği doğrulandı ve test sunucusu kapatıldı.
- `.venv\Scripts\python.exe -m pytest -v` komutu çıkış kodu `0` ile tamamlandı. `test_health_status_code`, `test_health_response_body` ve `test_unknown_endpoint` geçti.
- `.venv\Scripts\python.exe -m pip check` komutu çıkış kodu `0` ile tamamlandı. FastAPI, Uvicorn, HTTPX ve pytest sürümlerinin `requirements.txt` içinde sabitlendiği ve kurulumla eşleştiği doğrulandı.
- Portlar test öncesinde boştu. Kapanış sonrasında 8000 için yalnızca geçici TCP `TIME_WAIT` kaydı görüldü. 8000 ve 8001 üzerinde dinleyen servis bulunmadı.
- Teknik rehberin `docs/` altındaki kopyası kökteki özgün dosyayla bayt düzeyinde eşleşiyor. README, yeni sağlık yanıtını ve test komutunu içeriyor.
- İlk commit öncesinde projeye ait 24 dosya sır kalıpları açısından tarandı ve eşleşme bulunmadı. `.env.example` içindeki kimlik bilgisi alanları boş. `git check-ignore`, yerel ortam, firmware sır dosyası, önbellekler, derleme çıktıları, veritabanları, model ağırlıkları, kamera görüntüleri ve günlükler için örnek yolları doğruladı.
- GitHub CLI (`gh`) bulunamadı. Hesap, uzak depo ve push doğrulaması GitHub CLI kurulumu ve `kaanayhn` hesabıyla oturum açılana kadar bekliyor.

Aşama 0, `e9a5c828e09d061f2da0ca666862d9edcca8df32` commit'iyle teknik mimar tarafından onaylandı.

## 6 Aralık 2026 — SC-001 / Aşama 1

- ESP32 simülatörü, PC uygulamasından ayrı olarak `127.0.0.1:8001` üzerinde çalışıyor. Cihaz API'si ve yerel `/sim/` kontrolleri `X-Device-Key` ile korunuyor. İstemci ve simülatör, cihaz API'si için ortak Pydantic modelleri kullanıyor.
- Simülatörün tek olay döngüsünde çalışan durum makinesi, monotonic saat ve lifespan içinde yönetilen zamanlayıcı kullanıyor. Varsayılan heartbeat süresi 15 sn, alarm süresi 5 sn, PIR ısınması 10 sn ve PIR cooldown süresi 30 sn. Son 1024 kabul edilen olay kimliği bellekte tutuluyor.
- PC cihaz istemcisi HTTPX ile sağlık, durum, görüntü, heartbeat ve kontrol işlemlerini yapıyor. Sentetik 640×480 kamera kaynağı, donanımsız test için bellekte JPEG üretiyor. İstemci JPEG'i gerçekten çözümlüyor.
- Python 3.11.9 ortamında FastAPI 0.165.2, Uvicorn 0.55.0, HTTPX 0.29.0 ve pytest 9.2.0 kullanıldı. Pillow 13.0.0 görüntü üretimi ve çözümlemesi için eklendi. Ortak şemalarda doğrudan kullanılan Pydantic, ortamda bulunan 2.14.4 sürümüne sabitlendi.

| Doğrulama | Sonuç | Kanıt |
| --- | --- | --- |
| Otomatik testler | PASS | `.venv\Scripts\python.exe -m pytest -v -rP` çıkış kodu `0`. 56 test, 20,35 sn. Aşama 0'ın üç testi dahil. |
| Bağımlılıklar | PASS | `.venv\Scripts\python.exe -m pip check` çıkış kodu `0`. Altı sabit sürüm kurulu paketlerle eşleşti. |
| Gerçek HTTP cihaz akışı | PASS | Health ve başlangıç durumu, 9989 baytlık 640×480 JPEG, ARM, heartbeat, AI_ACTIVE, alarm, SILENCE ve tekrarlı olay doğrulandı. |
| Heartbeat düşüşü | PASS | Son gerçek HTTP heartbeat isteğinin başlangıcından itibaren **15,016 sn** sonra STANDALONE gözlemlendi. Armed durumu korundu. |
| Alarm ve PIR | PASS | Gerçek HTTP akışında PIR yükselen kenarı alarmı başlattı ve DISARM durdurdu. Kontrollü saatle 5 sn otomatik kapanma, 10 sn ısınma, 30 sn cooldown, AI modunda PIR engeli ve eşzamanlı tekrarlar doğrulandı. |
| Arıza ve kapanış | PASS | HTTP 503, geçersiz JPEG, gecikmeye bağlı timeout, normal moda dönüş ve simülatör kapatıldığında offline hatası doğrulandı. PC sağlık uç noktası çalışmaya devam etti. 8000 ve 8001'de dinleyici kalmadı. |
| Git ve sır denetimi | PASS | `git diff --check` geçti. Kimlik bilgisi alanları boş ve kritik yollar Git dışında. Teknik rehberler onaylı commit ile aynı. |
| Fiziksel ESP32-S3, PIR ve kamera | BLOCKED | Donanım henüz mevcut değil. PIR ve kamera senaryoları simülatörde doğrulandı. |
| GitHub bağlantısı | BLOCKED | Kullanıcı kararıyla ertelendi. |

Teknik mimar Aşama 1'i onayladı. SC-002 başlangıcında Python 3.11.9 ile 56 test yeniden geçti ve `pip check` bağımlılık sorunu bildirmedi. Webcam donanım entegrasyonu Aşama 2 kapsamındadır.

## 6 Aralık 2026 — SC-002 / Aşama 2

Aşama 1, önceki aşamanın 17 doğrulanmış dosyasıyla `73302713dd206f777f629a72cdc793a6faee5083` commit'ine kaydedildi. Mesaj `feat: implement ESP32 device simulator`. Commit sonrasında çalışma ağacı temizdi.

- Kamera kaynakları mevcut JPEG arayüzünü kullanıyor. OpenCV, kareyi BGR olarak çözüyor. Motor YOLO11n çıktısını sınıf ve güven eşiğine göre filtreliyor, polygonun içini ve sınırını test ediyor, 3 ardışık kare ile 30 saniyelik cooldown uyguluyor ve görüntünün ayrı bir kopyasını işaretliyor. Cooldown içindeki kareler sonraki doğrulamaya sayılmıyor.
- Model `storage/models/yolo11n.pt` yolunda. SHA-256 `0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1`. Python 3.11.9, PyTorch `2.10.0+cu128`, torchvision `0.25.0+cu128`, Ultralytics `8.4.220`, OpenCV `4.13.0.92`, NumPy `2.2.6` ve Pillow `13.0.0` doğrulandı. [Resmi YOLO11 ağırlıkları](https://github.com/ultralytics/assets/releases/tag/v8.3.0)
- NVIDIA RTX 4060 Laptop GPU, 8188 MiB, sürücü 621.47. Sürücünün bildirdiği CUDA sürümü 13.5, PyTorch çalışma zamanı 12.8. `torch.cuda.is_available()` sonucu `True`. `cuda:0` üzerindeki küçük tensor işlemi `14` döndürdü. Demo `auto` ile `cuda:0` seçti ve modelin gerçek cihazı `cuda:0` olarak kaydedildi.

### Gerçek model ve performans

Ölçüm 512×512 insan görüntüsünde, giriş görüntüsü bellekte hazırken yapıldı. İlk inference ve bir ek ısınma karesinden sonra cihaz başına 10 kare ölçüldü. Motor kare süresi JPEG çözme, inference, bölge kararı ve işaretli JPEG kodlamasını içerir. Demo bekleme süresi ortalamaya dahil değildir. [NASA insan örneği](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut) · [CC0 kedi örneği](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.cat)

| Gerçek cihaz | Model yükleme | İlk inference / kare | Ek ısınma inference / kare | Ortalama inference / kare | Ölçülen kare süresine göre kapasite |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cpu` | 196,21 ms | 1603,10 / 1609,46 ms | 52,81 / 59,64 ms | 48,46 / 54,34 ms | 18,40 kare/sn |
| `cuda:0` | 51,92 ms | 552,84 / 557,77 ms | 10,45 / 14,32 ms | 16,16 / 21,33 ms | 46,89 kare/sn |

İlk kare her iki cihazda 500 ms'yi aştı. Isınma sonrasında ölçülen ortalamalar 2 FPS için gereken 500 ms kare bütçesinin altında. 640×480 simülatör JPEG'iyle gerçek HTTP üzerinden GPU'da 5 kare ortalaması **33,74 ms** oldu.

- İnsan güveni CPU'da **0,8988**, GPU'da **0,8989**. Varsayılan bölgenin dışında kaldı. Kedi görüntüsünde GPU sonucu **0,8585** ve üç karede olay üretilmedi.
- Gerçek HTTP akışında geçerli JPEG, sıfır tespit ve sıfır olay doğrulandı. Bozuk JPEG `InvalidJPEG`, kamera arızası HTTP 503 kaynaklı `DeviceHTTPError` olarak raporlandı. Sıfırlamadan sonra görüntü alımı geri geldi. Simülatör kapanınca offline hatası doğrulandı. Uvicorn prosesleri kapandı ve iki portta dinleyici kalmadı.
- İşaretli örnekler `storage/ai-smoke/run-20261206-161637/` altında. `person-cpu.jpg`, `person-cuda-0.jpg`, `cat.jpg`, `simulator.jpg` ve normal demo komutundan `demo-auto.jpg` üretildi. Model ve test görüntüleri Git dışında.
- İlk canlı testte Ultralytics'in genel Pillow görüntü açma kancası, bozuk JPEG'i HEIF yükleme yoluna yönlendirdi. JPEG doğrulayıcı doğrudan Pillow JPEG çözücüsüne geçirildi ve otomatik ek paket kurulumu varsayılan olarak kapatıldı. Regresyon testi ve gerçek HTTP testi tekrar geçti.

### Kabul durumu

| Kriter | Sonuç |
| --- | --- |
| Otomatik testler | PASS · `pytest -v` ile 121 test, 19,64 sn, çıkış kodu 0. Aşama 0–1'in 56 testi dahil. |
| Paket ve Git doğrulaması | PASS · `pip check`, sabit sürüm eşleşmeleri, `git diff --check` ve kritik dışlama yolları. |
| Polygon, sınıf filtresi, ardışıklık ve cooldown | PASS · Kontrollü saat ve deterministik tespitler. |
| CPU/GPU gerçek inference, insan ve hayvan | PASS · İnsanda iki cihaz, kedide GPU. Köpek kararı deterministik testte doğrulandı. |
| Gerçek HTTP simülatör ve PC sağlık uç noktası | PASS · AI entegrasyonu gerçek Uvicorn üzerinden doğrulandı. Ayrı sağlık testi Torch, Ultralytics ve OpenCV import edilmeden HTTP 200 aldı. |
| Webcam ve fiziksel ESP32 | BLOCKED · Webcam açma, okuma, hata ve serbest bırakma mock testlerinde geçti. Fiziksel webcam ve ESP32 doğrulaması bekliyor. |
| GitHub ve Aşama 3 | BLOCKED · GitHub kullanıcı kararıyla ertelendi. Olay kaydı, arşiv, alarm, Telegram ve sağlıklı heartbeat entegrasyonu Aşama 3 onayı bekliyor. |

Aşama 2 teknik mimar tarafından onaylandı. SC-003 başlangıcında önceki 121 test yeniden geçti ve `pip check` bağımlılık sorunu bildirmedi.

## 6 Aralık 2026 — SC-003 / Aşama 3

Aşama 2, denetlenen 22 dosyayla `7f1c015537be3480c23478f2e7553b8d2f78d618` commit'ine kaydedildi. Mesaj `feat: implement AI detection engine`. Commit sonrasında çalışma ağacı temizdi.

- SQLAlchemy **2.0.58**, SQLite **3.45.1**. Proje ortamında PyTorch `2.10.0+cu128` ve torchvision `0.25.0+cu128` doğrulandı. SQLAlchemy, olay, ayar, log ve kalıcı UUID kayıtlarını ayrı tablolar halinde yönetiyor.
- Olay servisi cihazın armed ve AI_ACTIVE durumunu doğruluyor, UUID'yi SQLite işleminde ayırıyor ve fotoğrafı UUID'ye bağlı göreli yolla saklıyor. Eşzamanlı ve yeniden açılış sonrası duplicate engeli doğrulandı. PENDING işlemler yeniden açılışta UNKNOWN olarak kurtarılıyor.
- AI döngüsü açıkça etkinleştirildiğinde çalışıyor. Seri görüntü işleme olay döngüsünün dışında. Heartbeat aynı cihazın geçerli ve güncel karesine bağlı. Fixture/webcam ile cihaz sinyali üretilemiyor. Olay teslimatının gecikmesi sağlıklı karelerin heartbeat'ini engellemiyor.
- Varsayılan saklama 7 gün ve 200 arşiv kaydı. Temizleme en yeni ve aktif kayıtları koruyor. Geçersiz yollar ve sembolik bağlantıların hedefleri silinmiyor. Tanılama logları son 500 kayıtla sınırlı.

### Gerçek HTTP ve demo kanıtı

- Deterministik canlı testte üçüncü geçerli kare tamamlanmadan olay oluşmadı. Sonraki sonuçta tek SQLite olayı, tek fotoğraf, APPLIED alarm ve tek fake Telegram bildirimi görüldü. Tekrarlı UUID ikinci işlem başlatmadı. Alarm, aktif görüldükten **4,984 sn** sonra kapandı. Kamera arızasında heartbeat kesildi ve son heartbeat'ten **15,031 sn** sonra STANDALONE gözlemlendi. Temiz ilk koşuda süre 15,016 sn idi. Kamera düzeldiğinde yeni başarılı kareden sonra AI_ACTIVE geri geldi. SQLite tekrar açılınca olay ve 32.415 baytlık JPEG doğrulandı.
- Fake dedektörlü demo `--show-fallback` ile ayrıca **15,000 sn** ölçtü. Kalıcı örnek olay `33032340-939b-4e9d-abe8-115b1a71a255`, fotoğraf **640×480**. Dizin `storage/backend-demo/sc003-fixture/`.
- Ayrı YOLO11n demosu `cuda:0` üzerinde izinli NASA karesinde **0,8989** güvenle bir insanı, demo için ayarlanan polygonun içinde tespit etti. Tek arşiv olayı, APPLIED simülatör alarmı ve bir fake bildirim doğrulandı. Olay `4db1de94-80a5-49af-a6ef-7b263d0dd000`, fotoğraf **512×512**. Dizin `storage/backend-demo/sc003-yolo/`. [NASA test görüntüsü](https://scikit-image.org/docs/stable/api/skimage.data.html#skimage.data.astronaut)

| Kabul kriteri | Durum |
| --- | --- |
| Tüm otomatik testler | PASS · `pytest -v -rP` çıkış 0. 121 önceki test dahil 180 test, 39,10 sn. |
| Bağımlılık, Git ve port denetimi | PASS · `pip check` ve `git diff --check` çıkış 0. 8000 ve 8001'de dinleyen süreç kalmadı. |
| SQLite, UTC, filtreler, pagination ve tekrar açılış | PASS |
| Fotoğraf yazma, duplicate, PENDING kurtarma ve saklama | PASS |
| Armed/AI_ACTIVE doğrulaması, alarm ve heartbeat yarışları | PASS |
| Gerçek HTTP simülatör, fallback ve sağlıklı dönüş | PASS |
| Gerçek YOLO11n pozitif olay | PASS |
| Telegram HTTPX mock, fake gönderici, hata ve sır denetimi | PASS |
| Gerçek Telegram internet teslimatı | BLOCKED · Kullanıcı yapılandırması ve açık test bekliyor. |
| Fiziksel ESP32, buzzer ve kamera | BLOCKED · Donanım henüz mevcut değil. |
| Aşama 4 | BLOCKED · Teknik mimar onayı bekliyor. Panel, oturum doğrulaması, CSRF ve korumalı HTTP uç noktaları bu kapsama ait. |

Cihaz sözleşmesinin ilk sürümü yalnızca güncel armed durumunu taşıyordu. İki sorgu arasında tamamlanan DISARM/ARM geçişi ve süre sınırı olmayan receipt tablosu aşağıdaki düzeltmede ele alındı.

## 6 Aralık 2026 — SC-003-FIX

- Simülatör gerçek ARM geçişinde bir `arm_session_id` UUID'si üretiyor, DISARM'da geçersiz kılıyor. Tekrarlı ARM, SILENCE ve mod geçişleri oturum kimliğini koruyor. İstemci alarm isteğine olayın özgün oturumunu ekliyor. Eski oturum cihazda HTTP 409 ile reddediliyor. Cihazın reddettiği alarm başarılı kaydedilmiyor ve henüz gönderilmemiş bildirim atlanıyor.
- Runtime hem kare öncesinde hem kare sonrasında oturumu doğruluyor. Hızlı DISARM–ARM geçişinde önceki kareler ve bekleyen iş geçersiz sayılıyor. Yeni olay üç yeni kare gerektiriyor. Geçerli olayla başlamış cooldown korunuyor. Firmware uyumluluğu için cihazın aynı sözleşmeyi uygulaması gerekiyor.
- `event_receipts` tablosu UTC kayıt zamanı ve indeks kazandı. Arşiv dışında kalan receipt'lere varsayılan 30 gün ve en yeni 10.000 sınırı uygulanıyor. Aktif/arşivdeki olayların receipt'leri korunuyor. Yükseltme eski kimlikleri koruyor ve mevcut olay tarihi yoksa bir defalık yükseltme zamanı kullanıyor. Temizlenen eski kimlikler yeniden işlenebilir.
- `pytest -v -rP` çıkış kodu `0`. Önceki 180 test dahil **202 test** geçti. Gerçek Uvicorn denetiminde iki PC durum sorgusu arasında DISARM–ARM yapıldı. Yeni kimlik farklıydı. Eski kimlik HTTP 409 aldı ve alarm pasif kaldı. Yeni kimlikle alarm uygulandı. Önceki backend testinde alarm otomatik kapanışı 4,969 sn ve kamera arızası sonrası STANDALONE geçişi 15,031 sn ölçüldü.
- Mevcut YOLO11n ağırlığıyla `cuda:0` üzerinde regresyon geçti. İnsan güveni **0,8989**, olay `15b23666-4fa5-4b3c-ba95-bee77d2b627e`. SQLite yeniden açıldığında APPLIED simülatör alarmı, tek fake bildirim ve 512×512 JPEG doğrulandı. Örnek dizin `storage/backend-demo/sc003-fix-yolo/`.

Gerçek ESP32 firmware uyumu ve gerçek Telegram teslimatı doğrulama bekliyor. GitHub bağlantısı ertelenmeye devam ediyor. Teknik mimar Aşama 3 ve SC-003-FIX'i onayladı. SC-004 başlangıcında 202 test, `pip check` ve `git diff --check` tekrar geçti.

## 6 Aralık 2026 — SC-004 / Aşama 4

Aşama 3 ve SC-003-FIX, denetlenen 33 dosyayla `cd92a7befd510d76ea2bfb82786e393985a06659` commit'ine kaydedildi. Mesaj `feat: implement backend and event storage`. Commit sonrasında çalışma ağacı temizdi.

- FastAPI, Jinja2, CSS ve Vanilla JavaScript ile Türkçe panel eklendi. Cihaz durum sorgusu ve tekil JPEG, cihaz istemcisini kullanıyor. ARM, DISARM ve SILENCE cihazın verdiği sonuçla gösteriliyor. Arşiv UTC kayıtları İstanbul saatinde listeliyor ve fotoğrafı korumalı uç noktadan sunuyor.
- Scrypt parola doğrulaması, sekiz saatlik sunucu tarafı oturum, sınırlı giriş denemesi ve oturuma bağlı CSRF kullanılıyor. Giriş yapınca oturum yenileniyor, çıkışta iptal ediliyor. `/api/health` mevcut sözleşmesini koruyor ve varsayılan durumda AI yüklenmiyor.
- Polygon ve değiştirilir AI/saklama ayarları SQLite'ta kalıcı. Runtime ayarları kareler arasında uyguluyor. Teslim edilmemiş eski kararlar geçersiz kılınıyor. Başlamış cooldown korunuyor.
- Jinja2 3.1.6 ve Windows IANA saat dilimi verisi tzdata 2026.6 açıkça sabitlendi. Python-multipart 0.0.34 ve python-dotenv 1.2.4 eklendi. PyTorch/CUDA kurulumu korundu.
- PowerShell başlatma ve durdurma testinde PC sağlık yanıtı HTTP 200 ve iki betiğin çıkış kodu 0 oldu. Demo, ayrı SQLite ve simülatör kullandı. Durdurma işlemi o çalıştırmaya ait kimlikle iki Uvicorn servisini kapattı.

### Doğrulama

| Kriter | Sonuç |
| --- | --- |
| Otomatik testler | PASS · `pytest -v -rP` çıkış 0, 241 test, 57,35 sn. Son arayüz düzeltmesinden sonra `pytest -q` çıkış 0, 202 önceki test dahil **241 test**, 59,17 sn. |
| Gerçek HTTP panel akışı | PASS · Oturumsuz erişim reddedildi. Giriş, JPEG, ARM, AI_ACTIVE, olay kaydı, olay JPEG'i, polygon, ayar, SILENCE ve DISARM doğrulandı. Simülatör durunca HTTP 503, çıkış sonrası eski oturumla HTTP 401. Yeniden açılışta ayarlar, bölge ve arşiv korundu. |
| Gerçek YOLO11n | PASS · Mevcut ağırlıkla `cuda:0` pozitif olay `cd7c8820-7485-4fef-be38-aed680bb6337`. Simülatör alarmı APPLIED, bir fake Telegram bildirimi ve işaretli JPEG. Arşiv `storage/backend-demo/sc004-yolo/`. |
| Chrome tarayıcı | PASS · Chrome 158.0.8127.108 headless ile giriş, gezinme, fotoğraf, üç cihaz komutu, olay fotoğrafı, Canvas nokta oluşturma ve sürükleme, ayar kalıcılığı, simülatör kapanınca eski fotoğraf uyarısı ve çıkış. JavaScript konsolunda hata görülmedi. |
| Görsel ve mobil | PASS · Masaüstü 1440×900 ve mobil 390×844. Mobil kontrolde yatay taşma görülmedi. `storage/web-smoke/login-1440x900.png`, `storage/web-smoke/dashboard-1440x900.png`, `storage/web-smoke/dashboard-390x844.png`. |
| Paket, Git, sır ve port denetimi | PASS · `pip check` ve `git diff --check` çıkış 0. Sır taraması 100 dosyayı inceledi. Teknik rehberlerin iki kopyası commit ile eşleşti. `.env`, DB, model ve görseller Git dışında. Staging alanı boş. 8000 ve 8001'de dinleyici kalmadı. |
| Fiziksel ESP32-S3 ve gerçek Telegram | BLOCKED · Testler loopback simülatör ve fake Telegram ile yapıldı. |
| Aşama 5 | BLOCKED · Teknik mimar onayı bekleniyor. Firmware, gerçek kamera pin profili ve ARM oturumu cihaz sözleşmesi uygulanacak. |

Computer Use tarayıcı erişim servisi kullanılamadı. Kurulu Chrome headless test modunda kullanıldı. İlk tarayıcı koşusunda polygon düğmeleri veri yüklenmeden etkinleşiyordu. Yükleme sırasında düğmeler kapatıldı ve tarayıcı senaryosu tekrar geçti.

Teknik mimar Aşama 4'ü onayladı. SC-005.1 başlangıcında önceki 241 test 57,43 saniyede tekrar geçti. `pip check` ve `git diff --check` çıkış kodu 0 oldu. GitHub bağlantısı ertelenmeye devam ediyor.

## 6 Aralık 2026 — SC-005.1 / Firmware temel çekirdeği

Aşama 4, denetlenen 40 dosyayla `765d6952010e4c2155a25b4bdfb47d59bf91b5f0` commit'ine kaydedildi. Mesaj `feat: implement web dashboard`. Commit sonrasında çalışma ağacı temizdi.

- C++17 çekirdeği ARM oturumu, heartbeat, alarm, PIR ve olay geçmişini Arduino veya donanım kütüphanesi olmadan yönetiyor. `millis()` girdisi 32 bit, hesaplanan uptime 64 bit. Zamanlama testi 15.000 ms heartbeat, 5.000 ms alarm, 10.000 ms PIR ısınması, 30.000 ms PIR cooldown ve sayaç taşmasını kapsıyor.
- Aynı oturumun tekrar olayı alarmı yeniden başlatmıyor veya uzatmıyor. Eski ARM kimliği ve geçmişte başka oturuma ait olduğu görülen olay reddediliyor. Tam UTF-8 olay kimliğini saklayan 32 kayıtlık FIFO x64'te 16.964 bayt. Simülatördeki 1.024 kayıt aynı düzende yaklaşık 542.724 bayt tutardı. Gerçek ESP32 bellek yerleşimi doğrulanmadı.
- PlatformIO Core 6.2.0 kurulu VS Code ortamından kullanıldı. Mevcut `espressif32` 9.0.0 ve Espressif araç zincirleri envanterde bulundu. PlatformIO Native 1.2.1, `firmware/.pio/core` içinde kuruldu. Windows derleyicisi MSVC 19.44.35229 x64, Visual Studio 2022 17.14.42. Yeni derleyici veya sistem PATH değişikliği gerekmedi.
- [Cihaz API sözleşmesi](DEVICE_API.md) beş uç noktayı, `X-Device-Key` doğrulamasını, `arm_session_id` alanını ve `409 arm_session_mismatch` davranışını kaydediyor. [Donanım doğrulama durumu](PINOUT.md) açık pin ve kart kontrollerini listeliyor.

| Kabul kriteri | Sonuç |
| --- | --- |
| Native C++ | PASS · `test-native.ps1` ve `platformio test -d firmware -e native -v` çıkış kodu 0. Aynı 25 test iki çalıştırmada da geçti. `/W4 /WX` ile derleme uyarısı çıkmadı. |
| Python simülatörü ile karşılaştırma | PASS · `python -m firmware.test.compare_simulator` 44 zaman damgalı adımda mod, ARM oturumu, alarm, PIR ve komut sonucu eşleşmesini doğruladı. Kamera başlangıç değeri ve FIFO kapasitesi belgelenen farklılıklar. |
| Python regresyonu | PASS · Son `pytest -q` çıkış 0, 241 test, 56,98 sn. `pip check` çıkış 0. |
| Git ve sır denetimi | PASS · Staging alanı boş. Gerçek `secrets.h`, `.env`, `.pio`, model, DB ve fotoğraflar Git dışında. İki teknik rehber commit ile aynı. 8000 ve 8001'de dinleyici kalmadı. |
| ESP32 build, flash ve fiziksel sürücüler | BLOCKED · Kart, OV3660, pinler, besleme, PIR ve buzzer doğrulaması bekliyor. |
| Cihaz HTTP, Wi-Fi, Telegram ve ESP32 UUID kaynağı | BLOCKED · Fiziksel entegrasyon bu görevin kapsamı dışında. |

İlk PlatformIO listelemesi Windows kod sayfası hatası verdi. `PYTHONIOENCODING=utf-8` ile listeleme geçti. Native paketinin kısıtlı ağdan ilk indirmesi başarısız oldu. İzinli yeniden deneme paketi Git dışında kurdu ve testleri geçti. Windows PowerShell'de varsayılan derleme dizini betik gövdesinde çözüldü. İlk Python regresyonunda pytest, PlatformIO test adaptörünü uygulama ortamında yüklemeye çalıştı. Adaptörün içe aktarımı PlatformIO'ya sınırlandı ve 241 test yeniden geçti.

Teknik mimar SC-005.1'i onayladı. SC-005.2 başlangıcında 25 C++ testi hem doğrudan MSVC hem PlatformIO Native üzerinden tekrar geçti, simülatör karşılaştırması 44 adımda eşleşti ve 241 Python testi 57,26 saniyede tekrar geçti. `pip check` ve `git diff --check` çıkış kodu 0 oldu.

## 6 Aralık 2026 — SC-005.2 / Firmware API ve donanım entegrasyon hazırlığı

SC-005.1, denetlenen 19 dosyayla `2e4d21fc9f41705eae900e3a7f8dc71337c76a2e` commit'ine kaydedildi. Mesaj `feat: implement hardware-independent firmware core`. Commit sonrasında çalışma ağacı temizdi.

- `DeviceApi`, beş cihaz uç noktası için transporttan bağımsız işleyiciler, `X-Device-Key` kontrolü, JSON yanıtları ve hata eşlemesi sağlar. ARM, DISARM, SILENCE ve TRIGGER_ALARM mevcut çekirdek tarafından karara bağlanır. Geçersiz giriş `422`, eski oturum `409 arm_session_mismatch`, ulaşılamayan veya meşgul kamera `503` alır. Aynı oturumdaki tekrarlı olay, alarmı uzatmadan güncel durumu `200` ile döndürür.
- Kamera arayüzü tek sahipli JPEG tamponu, otomatik iade ve eşzamanlı isteği bekletmeden reddetme sağlar. `DeviceIo` PIR örneklerini çekirdeğe aktarır ve buzzeri açılışta, DISARM/SILENCE sonrasında ve alarm süresi dolduğunda kapatır. Native eşzamanlı testte kamera beklerken buzzer süresi doldu ve ikinci fotoğraf isteği `503` aldı.
- Wi-Fi yeniden deneme politikası ilk kesintide bir deneme ister ve denemeler arasında en az 5.000 ms bırakır. Fiziksel Wi-Fi ve bağlantı girişiminin zaman aşımı sonraki adaptöre aittir. Ağ hatasında yerel PIR alarmı ve zamanında buzzer kapanışı native testte doğrulandı.
- Yeni paket eklenmedi. Mevcut PlatformIO Core 6.2.0, Native 1.2.1 ve MSVC 19.44.35229 x64 kullanıldı. JSON yanıtları mevcut Pydantic modelleriyle doğrulandı. Gelen HTTP gövdesinin ayrıştırılması gerçek sunucu adaptörüne bırakıldı.
- [Cihaz API sözleşmesi](DEVICE_API.md) güncellendi. [Fiziksel test planı](HARDWARE_TEST_PLAN.md) sipariş kontrolünden başlayıp 20 ardışık JPEG, gerçek cihaz API'si, Telegram ve kararlılık testine uzanan 20 adımı kaydediyor. [Pin doğrulama durumu](PINOUT.md) korundu.

| Kabul kriteri | Sonuç |
| --- | --- |
| Native C++ | PASS · `test-native.ps1` ve `platformio test -d firmware -e native -v` çıkış kodu 0. Önceki 25 ve yeni 18 test, toplam 43 test iki koşuda da geçti. `/W4 /WX` ile uyarı çıkmadı. |
| Simülatör ve yanıt sözleşmesi | PASS · `compare_simulator` 44 zaman damgalı girdide eşleşti. `validate_device_contract` 13 yanıtta Pydantic modellerini, JSON hata gövdelerini ve JPEG çözümlemesini doğruladı. İki komutun çıkış kodu 0. |
| Python regresyonu | PASS · `pytest -q` çıkış 0, 241 test, 61,99 sn. `pip check` çıkış 0. |
| Git ve sır denetimi | PASS · `git diff --check` çıkış 0. Staging alanı boş. Derleme çıktıları, kimlik bilgileri, fotoğraflar, SQLite ve model dosyaları Git dışında. İki rehber ve PINOUT commit ile eşleşiyor. |
| Fiziksel kart ve transport | BLOCKED · Kesin PCB/GPIO, ESP32 build/flash, OV3660, PIR, buzzer, gerçek Wi-Fi, HTTP ve gelen JSON ayrıştırması, gerçek UUID kaynağı ve Telegram doğrulama bekliyor. |

İlk MSVC derlemesinde `std::future` içindeki JPEG yanıtının taşınarak atanması derlenmedi. `JpegLease` taşıma ataması, varsa önceki tamponu iade edecek şekilde eklendi. İki ayrı kaynakla tamponların birer kez iade edilmesi ve eşzamanlı çekim test edildi. MSVC ile PlatformIO Native tekrar geçti.

Teknik mimar SC-005.2'yi onayladı. SC-005-WEBCAM başlangıcında 43 native C++ testi, 44 adımlık simülatör karşılaştırması, 13 cihaz API yanıtı, 241 Python testi, bağımlılık ve Git denetimi tekrar geçti.

## 11 Aralık 2026 — SC-005-WEBCAM

SC-005.2, denetlenen 18 dosyayla `c568c1d0b95f3117a63f501368ca466f0045cbc3` commit'ine kaydedildi. Mesaj `feat: implement firmware API and integration interfaces`. Commit sonrasında çalışma ağacı temizdi.

- `start.ps1 -Demo -Webcam -OpenBrowser` seçeneği mevcut OpenCV kamerasını ve yerel YOLO11n modelini `auto` cihaz seçimiyle kullanıyor. Tek kamera sahibi, panelin fotoğraf ve bölge alanına son güncel ham JPEG'i sağlıyor. Kamera hatasında veya kare yaşlandığında fotoğraf isteği `503` alıyor.
- Webcam heartbeat ve alarm komutları yalnız aynı süreçteki ASGI simülatörüne gidiyor. Demo gerçek cihaz adresinden ve Telegram kimlik bilgilerinden bağımsız. Fake Telegram kullanılıyor. Olay veritabanı ve işaretli JPEG her çalışma için ayrı, Git dışında.
- **PASS** · Son `pytest -q` 245 test, 72,58 saniye, çıkış 0. Dört yeni test kaynak seçimi, yerel alarm ve olay, anahtar hedef izolasyonu, kamera açma/okuma hataları, eski kare ve kapanış senaryolarını kapsıyor. PlatformIO Native 43 test, çıkış 0. `pip check`, `git diff --check` ve sır denetimi geçti. 8000 ve 8001'de dinleyici kalmadı.
- **PASS** · Ayrı uçtan uca koşuda OpenCV'nin aygıt girdisine 512×512 test görüntüsü verildi. Gerçek YOLO11n `cuda:0` kullandı. Panel fotoğrafı, işaretli olay JPEG'i, sanal alarm `APPLIED` ve fake bildirim doğrulandı. Bu koşu fiziksel webcam kullanmadı.
- **Kullanıcı doğrulaması bekliyor** · Gerçek laptop kamerası ve tarayıcı akışı. [Başlatma, manuel test ve kapatma adımları](../README.md#laptop-kamerasıyla-panel-demosu)

Kullanıcı fiziksel laptop kamerasıyla manuel panel testini gerçekleştirdi ve sistemin çalıştığını doğruladı. Teknik mimar SC-005.2 ve SC-005-WEBCAM'i onayladı. SC-005.3 başlangıcında 245 Python ve 43 native C++ testi yeniden geçti. Fiziksel ESP32 parçaları teslim alındı. Kart incelemesi ve bağlantı henüz yapılmadı.

## 11 Aralık 2026 — SC-005.3 / Telegram bildirimleri

SC-005-WEBCAM, denetlenen 14 dosyayla `992190c399e5567c352f25414a3b5de7dab39350` commit'ine kaydedildi. Mesaj `feat: integrate webcam demo with web dashboard`. Commit sonrasında çalışma ağacı temizdi.

- **PASS** · Telegram `getMe`, HTTP 200 ve `ok=true` ile SecureCam AI botunu doğruladı. İlk `getUpdates` sonucunda aday yoktu. Kullanıcı yeniden `/start` gönderdikten sonra özel sohbet alıcısını onayladı. Chat ID ve User ID diğer ayarlar korunarak Git dışında tutulan `.env` dosyasına kaydedildi.
- **PASS** · Onaylı özel sohbete bir test mesajı ve bir sentetik JPEG gönderildi. Telegram başarılı HTTP durumu, `ok=true` ve geçerli mesaj kimlikleri döndürdü. Kullanıcı iki içeriğin de telefona ulaştığını doğruladı.
- **PASS** · Varsayılan webcam demosu fake göndericiyi koruyor. `-Demo -Webcam -RealTelegram` açıkça seçildiğinde gerçek bildirim etkinleşiyor ve panel aktarımı gösteriyor. Native kamera yerine kontrollü test girdisiyle yapılan mock testler, Fotoğraf Çek işleminin bildirim üretmediğini ve ihlalde yalnız işaretli JPEG'in gönderildiğini doğruladı. Başarısız gönderim AI'ı ve sanal alarmı durdurmadı. Aynı olay için bir gönderim yapıldı.
- **PASS** · Son `pytest -q` 257 test, 72,45 saniye, çıkış 0. PlatformIO Native 43 test, çıkış 0. `pip check` ve `git diff --check` geçti. Sır denetimi 132 dosyayı kapsadı. Gerçek bot token'ı kaynakta veya staging alanında bulunmadı. `.env` ve derleme çıktıları Git dışında. 8000 ve 8001'de dinleyici kalmadı.
- **PASS · Kullanıcı doğrulaması** · Kullanıcı gerçek webcam ile güvenlik bölgesi ihlali oluşturdu. İşaretli fotoğrafın otomatik olarak telefonuna ulaştığını ekran görüntüsüyle doğruladığını bildirdi. [Manuel doğrulama ve başlatma komutu](../README.md#telegram-bildirimli-webcam-demosu)

İlk Telegram isteği kısıtlı ağ ortamında başarısız oldu. İzinli koşuda bot doğrulama ve kontrollü teslimat geçti. Kalıcı Python polling, webhook değişikliği, firmware Telegram komutu ve fiziksel ESP32 işlemi yapılmadı. Teknik mimar SC-005.3'ü onayladı.

## 11 Aralık 2026 — SC-005.4 / ESP32 Telegram komut işleyicisi

SC-005.3, denetlenen 17 dosyayla `9e58dd7fe0ea9ed79195f42c14bc5c6c157672dc` commit'ine kaydedildi. Mesaj `feat: integrate real Telegram notifications`. Önceki 257 Python ve 43 native C++ testi, paket ve sır denetimi commit öncesinde geçti. Commit sonrasında çalışma ağacı temizdi.

- Türkçe `/start`, `/yardim`, `/durum`, `/alarm_ac`, `/alarm_kapat`, `/sustur` ve `/foto` işleyicileri, mevcut `DeviceIo` ve `CameraSnapshots` arayüzlerini kullanıyor. Yalnız iki 64 bit kimliği eşleşen özel sohbet kabul ediliyor. Grup, kanal ve eşleşmeyen kimliğe durum veya fotoğraf iletilmiyor.
- Update offset'i, işlenen ID'nin bir fazlasına ilerliyor. Saat güveni yokken komut veya ağ çağrısı yapılmıyor. İlk güvenilir saniye ve öncesindeki, gelecekteki veya 60 saniyeden eski update'ler uygulanmıyor. Altı gün kullanılmamış offset sıfırlanıyor. Kartta kalıcı checkpoint saklama, saat senkronizasyonu ve TLS bekliyor.
- Yerel PIR döngüsü yalnızca bir bekleyen ham fotoğraf işi tutuyor. İşin yaşı 10 saniyeyi aşarsa veya özgün ARM oturumu değişirse iş düşüyor. Fake kamera ve ağ hatasında yerel alarm çalıştı. Fake fotoğraf gönderimi beklerken buzzer süresinde kapandı ve kamera tamponu gönderim bitince bir kez iade edildi.
- **PASS** · Doğrudan MSVC ve PlatformIO Native koşularının her birinde 25 yeni, toplam 68 C++ testi geçti. Çıkış kodları 0. Python–C++ karşılaştırmasında 44 adım ve cihaz API sözleşmesinde 13 yanıt doğrulandı. İlk native koşuda untrusted saat testinin bekleyen fake update varsayımı düzeltildi ve iki koşu tekrar geçti.
- **PASS** · Son `pytest -q` çıkış 0, 257 test, 131,98 saniye. `pip check` ve `git diff --check` çıkış 0. Sır denetimi 136 dosyayı kapsadı. `.env`, firmware secrets yolu ve derleme çıktıları Git dışında. Staging alanı boş. Orijinal teknik rehberlerin iki kopyası commit ile eşleşti.
- **BLOCKED** · Gerçek ESP32 HTTPS adaptörü, sertifika doğrulaması, kalıcı offset, NTP ve GPIO/kamera/Wi-Fi/flash doğrulaması fiziksel entegrasyona ait. Bu görevde canlı Telegram polling veya gerçek hesaba gönderim yapılmadı. [Komutlar ve donanım kabul planı](../firmware/README.md#telegram-komutları)

Teknik mimar SC-005.4'ü onayladı. SC-005.5 başında 68 native C++ ve 257 Python testi, 44 adımlık simülatör karşılaştırması, 13 cihaz API yanıtı ve bağımlılık denetimi yeniden geçti.

## 11 Aralık 2026 — SC-005.5 / ESP32 ağ adaptörleri

SC-005.4, denetlenen 12 dosyayla `fd7d3148e443f95ea2d9b91ef2413cdb0ee0b124` commit'ine kaydedildi. Mesaj `feat: implement firmware Telegram command handling`. Commit sonrası çalışma ağacı temizdi.

- Arduino istasyon adaptörü mevcut 5 saniyelik yeniden deneme sınırını kullanıyor. HTTP sunucusu Wi‑Fi istasyon arayüzüne bağlı ve beş mevcut `DeviceApi` uç noktasını kullanıyor. `X-Device-Key` gövde okunmadan doğrulanıyor, `POST /control` 4.096 baytla sınırlı. nlohmann/json 3.12.0 aynı ayrıştırmayı native ve ESP32 hedeflerinde sağlıyor. JPEG lease'i başarılı veya hatalı aktarım tamamlanana kadar tutuluyor.
- ESP32 Telegram adaptörü HTTPS sertifika paketi, güvenilir SNTP saati, bağlantı ve I/O zaman aşımı, boyutu sınırlı yanıt ve API onayı denetimiyle derlendi. JPEG akış halinde yazılıyor. Polling hatalarında bekleme üstel olarak artıyor ve 60 saniyede sınırlanıyor. PC göndericisi korundu.
- NVS offset kaydı bot kimliği, sonraki offset ve son güncelleme zamanını içeriyor. Değişen değerler arasında en az 30 saniye yazma aralığı var. Okuma hatasında Telegram açılmıyor. Güç kesintisi sonrasında ilk güvenilir saniye ve 60 saniye kuralları uygulanıyor. ARM UUID v4 üreticisi etkin istasyonla `esp_fill_random` kullanıyor. HTTP sunucusu ve ağ görevi yerel PIR/buzzer döngüsünden ayrı.

| Kontrol | Sonuç |
| --- | --- |
| Doğrudan MSVC ve PlatformIO Native | PASS · 13 yeni test dahil toplam 81 test. Her ikisi çıkış 0. |
| Python–C++ ve API sözleşmesi | PASS · 44 adım ve JSON köprüsünü kullanan 13 yanıt, çıkış 0. |
| Python ve paket denetimi | PASS · 257 test, 75,72 saniye. `pytest -q` ve `pip check` çıkış 0. |
| ESP32-S3 çapraz derleme | PASS · PlatformIO Core 6.2.0, espressif32 9.0.0, Arduino 4.0.0, ESP-IDF 6.1.1, Xtensa GCC 15.2.0. Genel `esp32-s3-devkitc-1` çıkış 0. Statik RAM 47.984 / 327.680 bayt (%14,6), uygulama Flash alanı 1.197.480 / 3.342.336 bayt (%35,8). ELF, sunucu, Telegram, sertifika paketi, NVS ve UUID adaptörlerini içeriyor. |
| Fiziksel entegrasyon | BLOCKED · GPIO, OV3660, PIR ve buzzer sürücüleri bağlı değil. Gerçek Wi‑Fi, NTP, TLS, NVS kalıcılığı, entropy ve çalışma zamanı kaynakları kart üzerinde doğrulanacak. Canlı Telegram polling ve flash yapılmadı. |
| Git ve sır denetimi | PASS · `git diff --check` çıkış 0. 147 dosya tarandı. `.env`, firmware secrets yolu, bağımlılıklar ve derleme çıktıları Git dışında. Staging alanı boş, PINOUT ve iki orijinal rehber korundu. |

Kısıtlı ağdaki ilk bağımlılık indirmesi izinli koşuda tamamlandı. İlk paralel derlemede Windows ortak dizini kilitledi. Çapraz derleme için ayrı dizin kullanıldı. SDK HTTP makrosuna açık yapılandırma türü verildi ve Arduino/lwIP başlık sırası düzeltildi. İkinci çapraz derleme geçti. [Ağ adaptörleri ve derleme komutları](../firmware/README.md#esp32-s3-derleme-ve-ağ-adaptörleri) · [Fiziksel kabul sırası](HARDWARE_TEST_PLAN.md)

### Güç kesintisi sonrası yeniden doğrulama

- HEAD `fd7d3148e443f95ea2d9b91ef2413cdb0ee0b124` doğrulandı. `git fsck --full --no-reflogs` ve `git diff --check` çıkış 0. Staging alanı boştu. Bekleyen Git işlemi, kilit dosyası veya çatışma bulunmadı. 147 dosya sır denetiminden geçti. `.env`, bağımlılıklar ve derleme çıktıları Git dışında. PINOUT, iki orijinal rehber ve Python Telegram göndericisi commit ile eşleşti.
- Etkin SDK ve JSON paketleri her iki ortamda çözümlendi. İki JSON başlığı aynı hash'e sahip. Eski yarım ESP32 derlemesi ile yaklaşık 1,5 GB tutan yarım paket açma klasörü Git dışı önbellekten kaldırıldı. Yeni doğrulama önceki derleme çıktılarından ayrı dizinlerde yapıldı.
- `test-native.ps1` ve `platformio test -d firmware -e native -v` her koşuda 81 test, çıkış 0. Python–C++ karşılaştırması 44 adım, cihaz API sözleşmesi 13 yanıt, çıkış 0. `pytest -q` 257 test, 71,31 sn, çıkış 0. `pip check` çıkış 0.
- `platformio run -d firmware -e s3_compile -j 5` temiz çıktıyla 59,99 sn, çıkış 0. Statik RAM 47.984 / 327.680 bayt (%14,6), Flash 1.197.480 / 3.342.336 bayt (%35,8). Yeni ELF ağ adaptörleri, NVS, UUID ve sertifika paketi simgelerini içeriyor. `esptool image-info` hem eski hem yeni tamamlanmış imajın checksum ve doğrulama hash'ini geçerli buldu. İki imaj arasındaki fark, derleme saati, gömülü ELF özeti ve imaj doğrulama alanlarıyla sınırlı.
- Kayıtlar `firmware/.pio/power-recheck-1797009037/` altında. Fiziksel kart, gerçek HTTPS/TLS ve NVS kalıcılığı, kamera/PIR/buzzer ve canlı Telegram doğrulaması **BLOCKED**. Flash veya sonraki aşama işlemi yapılmadı.

Teknik mimar SC-005.5'i ve güç kesintisi sonrası yeniden doğrulamayı onayladı. Donanımdan bağımsız geliştirme süreci tamamlandı. Gerçek kart uyumluluğu, fiziksel sürücüler ve canlı ağ testleri **BLOCKED**. Fiziksel entegrasyon için teknik mimarın sonraki görevi bekleniyor.
