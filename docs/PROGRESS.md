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

## 11 Aralık 2026 — SC-006.2 fiziksel ESP32 kimlik doğrulaması

Başlangıçta `main` çalışma ağacı temizdi. HEAD `309e15e0f97bd515ed0851dc68629ac8c3a3947f` ile eşleşti. Kurulu PlatformIO Core 6.2.0 ve esptool 5.4.0 kullanıldı. Bu aşama ROM üzerinden salt okunur kart tanımlamasıyla sınırlıydı.

| Kontrol | Sonuç |
| --- | --- |
| Windows seri aygıtı | PASS · `platformio device list`, `python -m serial.tools.list_ports -v` ve `pnputil /enum-devices /connected /class Ports /ids` seri aygıtı gösterdi. COM5 `303A:4001` (Espressif USB CDC), manuel BOOT/RESET sonrasındaki COM6 `303A:1001` (USB-Serial/JTAG). Sürücü Microsoft `usbser.inf`. |
| COM5 ROM bağlantısı | FAIL · `esptool --chip esp32s3 --port COM5 --baud 115200 --no-stub --before default-reset --after hard-reset flash-id` çıkış 1. `No serial data received`. |
| COM6 ROM ve işlemci kimliği | PASS · Kullanıcının BOOT/RESET adımlarından sonra `esptool --chip esp32s3 --port COM6 --baud 115200 --no-stub --before no-reset --after hard-reset flash-id` çıkış 0. ESP32-S3 (QFN56), v0.2, Wi-Fi, Bluetooth 5 LE, çift ana çekirdek ve düşük güç çekirdeği, 240 MHz işlemci, 40 MHz kristal, USB-Serial/JTAG. Komut sonunda esptool RTS ile yeniden başlatma bildirdi. |
| SPI Flash | PASS · 16 MB (JEDEC üretici `0x1C`, cihaz `0x7118`). eFuse yapılandırması Quad SPI ve 3,3 V gösterdi. |
| PSRAM çalışma zamanı ölçümü | BLOCKED · esptool eFuse kimliğinde `Embedded PSRAM 8MB (AP_3v3)` okundu. Çalışma zamanında başlatma ve kapasite ölçümü bekleniyor. |
| Harici USB-UART köprüsü ve PCB kimliği | BLOCKED · Bağlantı dahili USB-Serial/JTAG üzerinden doğrulandı. Harici köprü modeli, fiziksel giriş eşlemesi ve PCB sürümü için şema veya aygıt kimliği gerekiyor. |
| Kamera, PIR, buzzer ve canlı ağ | BLOCKED · Kamera GPIO haritası ve fiziksel entegrasyon sonraki teknik mimar onayını bekliyor. |

Windows WMI sorguları `0x80041003` erişim hatası verdi. `pnputil` ve pyserial aygıt bilgisini sağladı. PlatformIO portu listeledi ve çıkışta yerel telemetri önbelleği için izin uyarısı verdi. [Kart ve pin doğrulama kaydı](PINOUT.md)

Sonraki onaylı fiziksel test için kart üreticisi ve PCB sürümü belirlenmeli, girişlerin USB kimlikleri ayrı ayrı doğrulanmalı ve PSRAM çalışma zamanı kapasitesi ölçülmeli. PlatformIO adayı `esp32-s3-devkitc-1` tabanında 16 MB Quad SPI Flash ve Octal SPI PSRAM yapılandırmasıdır. Teknik mimar onayı bekleniyor.

## 11 Aralık 2026 — SC-006.3-A ilk fiziksel firmware ve PSRAM doğrulaması

Teknik mimar SC-006.2 sonuçlarını onayladı. Başlangıç HEAD'i `309e15e0f97bd515ed0851dc68629ac8c3a3947f` idi. Çalışma ağacında önceki aşamanın `PINOUT.md` ve `PROGRESS.md` kayıtları vardı.

| Kontrol | Sonuç |
| --- | --- |
| Derleme | PASS · `platformio run -d firmware -e s3_diagnostics -j 5` çıkış 0, 195,61 sn. PlatformIO Core 6.2.0, espressif32 9.0.0, Arduino 4.0.0, ESP-IDF 6.1.1. Statik RAM 23.260 bayt, uygulamanın Flash kullanımı 302.161 bayt. `image-info` her iki imajın checksum ve doğrulama hash'ini geçerli buldu. |
| Profil | PASS · `esp32-s3-devkitc-1`, `qio_opi`, 16 MB, `default_16MB.csv`, dahili USB Hardware CDC (`ARDUINO_USB_MODE=1`, `ARDUINO_USB_CDC_ON_BOOT=1`), 115200 baud. Önyükleme imajı başlığı PlatformIO'nun DIO değerini korudu. |
| Flash yedeği | PASS · COM6 üzerinden 16.777.216 bayt okundu. Yedek `firmware/.pio/sc0063-flash-backup-83748215/pre-diagnostics.bin` altında, Git dışında ve Windows erişim izinleri kısıtlı. SHA-256 `D73B6DD5A15E469A30629798664FB6E9E5C0EE30EF2679D75858D97A72B6FB15`. |
| Yükleme | PASS · Kullanıcı onayı ve yedek doğrulamasından sonra esptool 5.4.0, COM6 (`303A:1001`) üzerinden önyükleyici, bölüm tablosu, OTA başlangıç verisi ve tanılama uygulamasını yazdı. Dört alanın yazım hash'i doğrulandı. Yazma için yalnız ilgili sektörler silindi. |
| Seri çıktı | PASS · İlk RTS sıfırlaması sonrasında ROM erişilebilir kaldı ve uygulama çıktısı alınamadı. `esptool --chip esp32s3 --port COM6 --no-stub --before no-reset --after watchdog-reset get-security-info` ardından pyserial 115200 baud ile iki tam çıktı doğruladı. |
| İşlemci, Flash ve heap | PASS · ESP32-S3 v0.2, iki çekirdek, 240 MHz. Flash 16.777.216 bayt, dahili heap toplam 394.880 bayt ve boş 353.148 bayt. |
| PSRAM | PASS · Başlatıldı, toplam 8.388.608 bayt, test sonrası boş 8.386.096 bayt. 131.072 baytlık tampon iki yazma ve geri okuma desenini geçti ve serbest bırakıldı. Ardışık uptime değerleri 10.020 ve 15.020 ms. |
| Regresyon | PASS · `firmware/test-native.ps1` 81 test, `python -m pytest -q` 257 test (71,20 sn). İki komut da çıkış 0. |
| Git ve sır denetimi | PASS · `git diff --check` temiz. Sır desenleri taramasında eşleşme bulunmadı. `.env`, `firmware/include/secrets.h` yolu, Flash yedeği ve derleme çıktıları Git dışında. Staging alanı boş. |
| Fiziksel çevre birimleri | BLOCKED · PCB şeması ve kamera GPIO eşlemesi bekleniyor. Kamera, PIR, buzzer ve canlı ağ testleri sonraki teknik mimar onayını bekliyor. |

İlk derleme denemesi PlatformIO önbellek kilidinin erişim iznine takıldı. İzinli koşuda gereken `framework-arduinoespressif32-esp32s3-libs` 4.0.0 paketi kuruldu ve derleme geçti. Derleme özeti taban kartın 8 MB N8 adını gösterdi. Üretilen imaj başlıkları ve fiziksel seri çıktı 16 MB bildirdi. [Kart ve pin doğrulama kaydı](PINOUT.md)

## 12 Aralık 2026 — SC-006.3-C OV3660 pin haritası ve görüntü aktarımı hazırlığı

SC-006.3-A ve SC-006.3-B teknik mimar tarafından onaylandı. SC-006.3-B'de USB-UART girişinin CH343 (`1A86:55D3`, COM7) olduğu doğrulandı. Dahili USB-Serial/JTAG girişinde (`303A:1001`, COM6) 60,2 saniyede 12 tam tanılama kaydı alındı. Reset ve brownout görülmedi. PSRAM ölçümleri ve 128 KiB testi önceki aşamayla eşleşti.

| Kontrol | Sonuç |
| --- | --- |
| Referans pin araştırması | PASS · Freenove, GOOUUU ve Keyestudio ortak DVP/SCCB eşlemesi bulundu. GPIO ve kaynak tablosu [PINOUT.md](PINOUT.md#sc-0063-c-ov3660-pin-haritası-araştırması) dosyasında. |
| Satın alınan PCB ve kamera hatları | BLOCKED · Komponentci KSTK-1351 ürün sayfası OV3660/DVP'yi belirtiyor. PCB revizyonu ve bu revizyona ait şema doğrulanmayı bekliyor. PWDN ve sensör RESET belirsiz. |
| Arduino kamera SDK uyumluluğu | PASS · PlatformIO 6.2.0, espressif32 9.0.0, Arduino 4.0.0 ve ESP-IDF 6.1.1. Kurulu `esp32-camera` arşivi ve `CONFIG_OV3660_SUPPORT` ile GPIO tanımı içermeyen geçici bir API bağlama örneği derlendi. `esp_camera_init`, `esp_camera_sensor_get`, `esp_camera_fb_get`, `esp_camera_fb_return` ve `esp_camera_deinit` bağlandı. Çıkış 0, 29,40 sn. |
| Kameralı tanılama profili | BLOCKED · Kart GPIO haritası bekleniyor. `s3_camera_diagnostics` oluşturulmadı. Gelecek profil `esp32-s3-devkitc-1`, `qio_opi`, 16 MB, `default_16MB.csv` ve donanımsal USB CDC tabanını kullanabilir. Hedef OV3660 PID `0x3660`, VGA JPEG, kalite 12, tek PSRAM tamponu ve doğrulanmış XCLK. |
| Bilgisayar tarafı JPEG alıcısı | PASS · Sentetik akıştan 20 ardışık VGA JPEG kaydedildi. Sekiz hata kontrolü geçti. CRC, çözünürlük, JPEG işaretçileri ve decode, çerçeve sırası, boyut sınırı, tampon iadesi ve uptime sürekliliği sınandı. |
| Fiziksel kamera ve 20 kare | BLOCKED · PCB eşlemesi, enerjisiz kısa devre kontrolü ve teknik mimar ile kullanıcı yükleme onayı bekleniyor. Mevcut tanılama imajı kartta duruyor. |

İlk SDK derlemesi PlatformIO önbellek kilidine erişemedi. İzinli koşuda kurulu SDK ile tamamlandı. Prob projesi Git dışında `firmware/.pio/sc0063c-driver-probe/` altında.

### Seri JPEG protokolü

115200 baud'da dahili USB-Serial/JTAG üzerinden kamera firmware'i bekleme sırasında `SCAM1 READY OV3660 3660` satırını periyodik olarak yayımlar. Alıcı bu satırı aldıktan sonra her kareyi ayrı bir `SCAM1 CAPTURE <sıra>` komutuyla ister. Cihaz `SCAM1 JPEG <sıra> <bayt> <CRC32>` satırını, tam JPEG baytlarını ve bir satır sonunu gönderir. CRC32, sekiz onaltılık hanedir. Arduino konsolundaki düz metin tanılama satırları JPEG baytlarının arasına girmez.

Tampon döndürüldükten sonra `SCAM1 END <sıra> <çekim_us> <boş_heap> <boş_psram> <başarısız_çekim> <uptime_ms> <döndürülen_tampon>` satırı gelir. Başlatma veya yakalama hatası `SCAM1 ERROR <neden>` ile bildirilir. Alıcı en çok 512 KiB alır, CRC32'yi, JPEG işaretçilerini ve Pillow ile tam VGA decode işlemini doğrular. Yalnız geçerli kareleri yeni bir klasöre yazar. Uptime ve tampon dönüş sayacı kesintilerini hata olarak bildirir. Çıktıdaki heap ve PSRAM ölçümleri fiziksel testte sızıntı incelemesi için kullanılır.

Onaylı kamera firmware'i çalıştığında alıcı proje Python ortamındaki Pillow ve kurulu PlatformIO ortamındaki pyserial ile çalıştırılır. Örnekteki COM değeri Windows'taki güncel `303A:1001` portuyla eşleşmeli.

```powershell
$scPreviousPythonPath = $env:PYTHONPATH
try {
    $env:PYTHONPATH = Join-Path $env:USERPROFILE '.platformio\penv\Lib\site-packages'
    & .\.venv\Scripts\python.exe scripts/receive_camera_diagnostics.py --port COM6 --count 20 --output firmware/.pio/sc0063c-captures
} finally {
    $env:PYTHONPATH = $scPreviousPythonPath
}
```

### SC-006.3-C deneysel kamera hazırlığı

Teknik mimar ortak Freenove, GOOUUU ve Keyestudio eşlemesini deneysel aday olarak kabul etti. Satıcı şeması ve multimetre sağlanamadığından kesin PCB eşlemesi ve kısa devre kontrolü **BLOCKED**. [Aday GPIO yönleri ve elektriksel riskler](PINOUT.md#deneysel-profil-ve-elektriksel-risk)

| Kontrol | Sonuç |
| --- | --- |
| Kamera tanılama derlemesi | PASS · `s3_camera_diagnostics` 35.024 / 327.680 bayt statik RAM (%10,7), 383.625 / 6.553.600 bayt uygulama Flash alanı (%5,9). `s3_compile` ve `s3_diagnostics` da yeniden derlendi. Son üç ortamlı `platformio run` çıkış 0. |
| Yapılandırma | `esp32-s3-devkitc-1`, `qio_opi`, 16 MiB Flash ve `default_16MB.csv`. 20 MHz aday XCLK, OV3660 PID `0x3660`, VGA JPEG kalite 12 ve tek PSRAM tamponu. USB-Serial/JTAG 115200 baud. |
| Firmware ve alıcı protokolü | PASS · Gerçek tanılama C++ kaynağı masaüstünde sahte SDK ile çalıştırıldı. Python alıcısı firmware çıkışından 20 sentetik VGA JPEG'i, CRC32'yi, uptime ve tampon dönüş sayacını doğruladı. Yedi hata durumu sınandı. Geçici test `firmware/.pio/sc0063c-protocol-qa/` altında. |
| Regresyon | PASS · 81 native C++ testi ve 257 Python testi (67,33 sn), çıkış 0. |
| Fiziksel test ve yükleme | BLOCKED · Kartta SC-006.3-A imajı duruyor. PCB ve elektriksel ölçüm bekleniyor. Uygulama ve tanılama kaynakları ayrı derleme filtreleriyle korunuyor. |

Tanılama firmware'i açılışta 8 MiB PSRAM'i doğrular. Brownout, watchdog veya panic sonrası kamera başlatmayı atlar. Normal açılışta tek başlatma çağrısı yapar. Hata olursa sayısal ve sembolik hata kodunu seri porta yazar, kamera işlemlerini durdurur ve aynı hatayı periyodik olarak bildirir. `SCAM1 INFO` satırı reset nedenini ve görülen sensör PID'sini içerir. Başarılı yakalamada `SCAM1 END` satırı tampon iade edildikten sonra gönderilir. Dinamik heap ve PSRAM değerleri fiziksel testte ölçülecek.

Fiziksel test, kısa devre kontrolü ve teknik mimar ile kullanıcı onayını bekliyor. Onaylı koşuda FPC yönü ve besleme kontrolünden sonra mevcut tanılama imajına dönüş hazır tutulur. İlk açılışta 115200 baud üzerinden reset nedeni ve OV3660 PID doğrulanır. Bir geçerli VGA JPEG alındıktan sonra 20 ardışık karede CRC32, çözünürlük, çekim süresi, tampon iadesi, boş heap, boş PSRAM ve uptime kaydedilir. Başlatma hatası, brownout, beklenmeyen reset veya anormal ısınmada test durur. Ölçüm tamamlanana kadar kamera GPIO eşlemesi deneysel statüde kalır.

### SC-006.3-D ve SC-006.3-D-FIX USB aktarım doğrulaması

SC-006.3-D'de COM6 üzerindeki `SCAM1 READY OV3660 3660` ve `sensor_pid=0x3660` satırları donanımdan alındı. İlk yakalamadan sonra `USB_TRANSFER code=0x107 ESP_ERR_TIMEOUT failed=1 returned=1` döndü. JPEG başlığı bile alınmadı ve 12 saniyelik yazım sınırı dolmadan işlem sonlandı.

Kurulu Arduino 4.0.0 `HWCDC.cpp` dosyasında `operator bool`, USB IN/SOF durumuna dayalı `isCDC_Connected()` kestirimine bağlı. Eski gönderim döngüsü bu değer yanlış olduğunda tek bayt yazmadan çıkabiliyordu. Durum satırları aynı kapıdan geçmediği için ikisinin birlikte görülmesi mümkün. Bu en güçlü açıklama. Eski fiziksel kayıt bağlantı kestiriminin değerini içermediğinden kesin neden doğrulanamadı. HWCDC varsayılan TX tamponu 256 bayt. `availableForWrite()` boş ring alanını, `write()` kabul edilen bayt sayısını verir. Bağlantı kestirimi kapalıyken HWCDC konsol önbelleği eski veriyi atabilir. `setTxTimeoutMs()` milisaniye, ESP-IDF ham sürücü zaman aşımları FreeRTOS tick birimindedir. Windows alıcısı seri portu 115200 baud, 0,2 sn okuma ve 2 sn yazma zaman aşımı ile açar. [Espressif USB-Serial/JTAG konsolu](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/usb-serial-jtag-console.html) · [Arduino HWCDC kaynak kodu](https://github.com/espressif/arduino-esp32/blob/master/cores/esp32/HWCDC.cpp)

İlk düzeltme ESP-IDF 6.1.1 USB-Serial/JTAG sürücüsünü tek başına kullandı. Kurulu SDK'da ikincil USB konsolu etkin. ELF'de Arduino HWCDC başlatma ve yazma sembolleri bulunmadı. Eski hatanın iki sürücünün birlikte kurulduğundan kaynaklandığına dair kanıt yok. İlk düzeltme 34.092 bayt statik RAM ve 354.457 bayt uygulama Flash alanı ile derlendi. Kullanıcı onayıyla yalnızca COM6 üzerindeki uygulama bölümü `0x10000` yazıldı ve esptool yazım hash'ini doğruladı. Kart `READY` vermeden `Guru Meditation Error: Core 1 panic'ed (Interrupt wdt timeout ...)` çıktı. Fiziksel test durdu. Kısmi kayıttan watchdog'un tetiklendiği kod yolu belirlenemedi. Bu koşuda OV3660 yeniden doğrulanmadı ve 0 gerçek JPEG kaydedildi.

Yeni yerel aday, SC-006.3-D'de kamerayı başlatan Arduino HWCDC yolunu tek sürücü olarak kullanır. 4096 bayt TX, 512 bayt RX, en çok 256 baytlık yazma ve TX çağrısı başına 1 ms ayarı kullanılır. Kısmi yazmada yalnızca bildirilen bayt sayısı kadar ilerlenir. 12 saniyelik çerçeve sınırı, en yüksek 512 KiB yük için yaklaşık 43 KiB/s alt sınırına karşılık gelir. Tampon gönderimden sonra tek kez iade edilir. Aktarım ortasında hata olursa aynı oturuma metin eklenmez. Kart ancak yeni `HELLO` komutuna durma nedenini bildirir. Bu aday kart üzerine yazılmadı.

Güncel SCAM1 protokolünde alıcı `READY` sonrasında `HELLO` yollar ve `HOST_READY` bekler. Her `CAPTURE <sıra>` için bir JPEG döner. `END` satırında sıra, çekim süresi, USB kuyruğuna yazma süresi, boş heap, boş PSRAM, hata sayısı, uptime ve tampon iadesi sayacı bulunur. Alıcı JPEG'i tam çözüp 640×480 ve CRC32'yi doğruladıktan sonra `ACK <sıra> <CRC32>` yollar. `ACKED <sıra>` gelince dosyayı kaydeder. `NACK` veya 5 saniye içinde geçerli ACK gelmemesi kamera işlemini durdurur. Python ayrıca JPEG baytlarını bilgisayarda alma süresini ölçer. `--count 21` aynı oturumda ilk kare ve sonraki 20 kareyi alır.

Son HWCDC adayı 35.056 bayt statik RAM ve 385.253 bayt uygulama Flash alanıyla derlendi. Testte kamera tanılama kaynağı, bağlantı kestirimi her zaman kapalı dönen sahte bir HWCDC ile çalıştırıldı. Python alıcısı kısmi yazma dahil 21 sentetik JPEG'i doğruladı. `HELLO` öncesi çekimin engellenmesi, aktarım zaman aşımı, bağlantı kopması, hatalı ACK ve bozuk CRC/NACK de sınandı. Tampon iade sayısı çekim sayısıyla eşleşti.

Kesin PCB eşlemesi ve kısa devre ölçümü **BLOCKED**. Kartta ilk düzeltmenin watchdog veren imajı var. Önceki kamera uygulamasının geri dönüş kopyası `firmware/.pio/sc0063d-fix-8a7c8d11/prior-camera-ota0.bin` altında. Watchdog sonrasında kartta ikinci yükleme yapılmadı.

## 12 Aralık 2026 — SC-006.3-E donanım kurtarma ve HTTP kamera hazırlığı

SC-006.3-D-FIX fiziksel olarak onaylanmadı. Yeni çalışma HTTP ile tek JPEG yakalamaya odaklanıyor. Watchdog imajı ve ELF'si, mevcut seri kayıt ve yüklenmeyen HWCDC imajı ile ELF'si `firmware/.pio/sc0063d-fix-8a7c8d11/` altında korundu. `addr2line`, önceki kısmi kayıttaki A8 değeri Xtensa kod bölgesine eşlendiğinde `idle_hook_cb` sembolünü gösterdi. Bu tek değer kesme watchdog'unu tetikleyen kod yolunu belirlemiyor. Watchdog ayarları değiştirilmedi.

| Kontrol | Sonuç |
| --- | --- |
| Geri dönüş ve orijinal yedek | PASS · `mounted-diagnostics-ota0.bin` 393.216 bayt. SHA-256 ve ESP32-S3 imaj doğrulama hash'i SC-006.3-A kaydıyla eşleşti. Orijinal 16 MiB Flash yedeğinin SHA-256 özeti de doğrulandı. |
| Kullanıcı onaylı kurtarma | PASS · COM6, `303A:1001`. İlk otomatik ROM geçişi ve bir bağlantı denemesi başarısız oldu. Manuel BOOT/RESET sonrasında esptool yalnızca `0x10000–0x6ffff` aralığını yazdı ve hash'i doğruladı. RTS sonrasında kart ROM modunda kalınca bir defalık ROM watchdog sıfırlamasıyla uygulama açıldı. |
| Kurtarma sonrası seri izleme | PASS · 62,2 sn, 13 tam kayıt, uptime 20.020–80.021 ms. ESP32-S3 v0.2, 2 çekirdek, 240 MHz, 16.777.216 bayt Flash. PSRAM 8.388.608 bayt toplam, 8.386.096 bayt boş, 131.072 bayt test PASS. Dahili heap 394.880 bayt toplam, 353.148 bayt boş. İzlemede reset, brownout veya watchdog belirtisi yok. |
| HTTP kamera derlemesi | PASS · `s3_camera_http_diagnostics`, Arduino 4.0.0 ve ESP-IDF 6.1.1. 58.816 / 327.680 bayt statik RAM (%17,9), 1.047.628 / 6.553.600 bayt uygulama Flash alanı (%16,0). |
| HTTP istemcisi | PASS · Yalnız loopback test sunucusuyla 20 sentetik 640×480 JPEG. Yanlış anahtar için HTTP 401, CRC hatası, yanlış çözünürlük ve tampon iade sayacı uyuşmazlığı yakalandı. İlk hızlı loopback koşusunda Windows monoton saatinin 15,6 ms çözünürlüğü yetersiz kaldı. Ölçümler yüksek çözünürlüklü `perf_counter_ns()` ile yeniden doğrulandı. |
| Regresyon ve Git | PASS · 81 native C++ testi, 257 Python testi ve `git diff --check` geçti. İlk Python koşusunda Windows geçici dizininde `os.replace` izin hatası verdi. Çalışma alanındaki yeni `--basetemp` diziniyle tam koşu 62,94 sn ve çıkış 0. Sır desenleri taramasında eşleşme yok. |
| Fiziksel HTTP ve elektriksel kontrol | BLOCKED · Kartta SC-006.3-A çalışıyor. HTTP imajı yükleme onayını bekliyor. Kesin PCB eşlemesi ve kısa devre ölçümü bekliyor. |

HTTP profili deneysel OV3660 pinlerini, VGA JPEG kalite 12, 20 MHz aday XCLK ve tek PSRAM tamponunu kullanıyor. Arduino HWCDC kısa metin durum satırlarını gönderiyor. JPEG, Espressif'in eşzamanlı HTTP gönderim yaklaşımıyla `/snapshot` isteği geldiğinde hazırlanıyor. HTTP işleyicileri tek sunucu görevinde çalışıyor. Her alınan tampon gönderim başarılı olsa da bağlantı hatası olsa da iade ediliyor. [Espressif JPEG HTTP Capture örneği](https://github.com/espressif/esp32-camera#jpeg-http-capture)

`/health`, `/status` ve `/snapshot` uçları mevcut `X-Device-Key` başlığını ve birikimli bayt karşılaştırmasını kullanıyor. Wi-Fi yalnız STA modunda, 15 saniyelik bağlantı sınırıyla başlatılıyor. Sunucu istasyon arayüzüne bağlı ve yalnız aynı alt ağdaki özel IPv4 istemcilerini kabul ediyor. Port yönlendirmesi veya erişim noktası yapılandırması yok. `secrets.h` Git dışında kalıyor. Boş örnek yapılandırmayla Wi-Fi ve kamera başlatılmıyor. HTTP anahtarı düz metin taşıdığı için yetkili fiziksel test güvenilen yerel ağda yapılmalı. [ESP-IDF HTTP sunucusu](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/protocols/esp_http_server.html)

Teknik mimar ve yükleme onayından sonra `scripts/check_camera_http.py --host <özel-IPv4> --count 20` proje Python ortamında çalıştırılır. Araç anahtarı `DEVICE_API_KEY` ortam değişkeninden veya gizli komut satırı isteminden alır. İsteğe bağlı `--output` yeni bir Git dışı klasör alır. Her kare için CRC32, gerçek çözünürlük, bayt sayısı, kamera bekleme süresi, sunucu gönderim ve istemci gövde süreleri, heap/PSRAM ve tampon sayaçları kaydedilir. 2 FPS değerlendirmesi, yalnız snapshot sürelerinden ve tüm doğrulama döngüsünün gerçek süresinden ayrı ayrı hesaplanır. Fiziksel 2 FPS sonucu bekliyor.

## 12 Aralık 2026 — SC-006.3-F fiziksel Wi-Fi ve HTTP kamera doğrulaması

Başlangıçta COM6 (`303A:1001`) üzerinde SC-006.3-A, 16 MiB Flash, 8 MiB PSRAM ve 128 KiB bellek testi doğrulandı. Orijinal tam Flash yedeği ve önceki tanılama imajlarının özetleri eşleşti. Güncellemenin kapsadığı 1.060.864 baytlık uygulama alanı `firmware/.pio/sc0063f-private/` klasörüne yedeklendi. Kullanıcı iki HTTP imajının yazılmasını ayrı ayrı onayladı. Her iki yazım `0x10000` uygulama başlangıcından yapıldı ve esptool hash doğrulaması geçti. Ağ bilgileri erişim izinleri kısıtlanmış yerel ikili yapılandırmaya girildi ve fiziksel imaj aynı Git dışı klasörde tutuldu.

İlk koşu `wifi_or_private_ipv4` ile durdu. Ayrıntılı günlük eklenen ikinci imaj `wifi_timeout status=6 associated=1 disconnect_reason=5` bildirdi. ESP32 kısa süre ilişkilendi ve erişim noktası `ASSOC_TOOMANY` koduyla istemciyi ayırdı. Kullanıcı erişim noktasında iki istemciye yer açtı. Aynı ikinci imaj normal USB sıfırlamasıyla tekrar başlatıldı. Kamera GPIO haritası, VGA çözünürlük ve watchdog ayarları değişmedi. [Espressif Wi-Fi bağlantı kesilme kodları](https://docs.espressif.com/projects/esp-idf/en/v5.5.4/esp32/api-guides/wifi.html)

| Kontrol | Fiziksel sonuç |
| --- | --- |
| Wi-Fi ve başlatma | PASS · Yerel IPv4 alındı, kanal 1, bağlanırken −21 dBm, test sonunda −30 dBm. `/status` reset nedeni `11` (`ESP_RST_USB`). Kamera PID `0x3660`. |
| HTTP ve cihaz anahtarı | PASS · `/health`, `/status` ve geçerli `/snapshot` 200. Geçersiz anahtarla `/snapshot` 401 ve çekim sayaçları aynı kaldı. |
| İlk JPEG | PASS · 640×480, 13.287 bayt. CRC32 ve tam JPEG çözümleme geçti. Kamera çağrısı 0,569 ms, sunucu gönderimi 23,186 ms, istemcinin gövdeyi alması 49,753 ms ve toplam istek 60,860 ms. Dosya `firmware/.pio/sc0063f-private/first.jpg`. |
| 20 ardışık kare | PASS · 20 başarı, 0 hata, 20 tampon iadesi. 7,097 sn. JPEG 11.739–12.034 bayt. Kamera çağrısı min/ort/maks 0,631/0,683/0,726 ms. Sunucu gönderimi 16,478/90,592/333,379 ms. İstemci gövde alımı 21,065/95,985/297,822 ms. Toplam istek 37,579/127,372/343,416 ms. |
| 60 saniye 2 FPS | PASS · 60,005 sn, 120 başarılı kare, 0 hata, 0 kaçırılan aralık, 120 tampon iadesi. 1,99982 FPS, hedef sapması −0,00018 FPS. JPEG 11.712–12.109 bayt. Kamera çağrısı 0,613/0,670/0,742 ms. Sunucu gönderimi 15,894/101,976/430,941 ms. İstemci gövde alımı 14,450/110,315/428,812 ms. Toplam istek 29,913/202,030/612,340 ms. |
| Bellek ve kararlılık | PASS · İlk JPEG sonrası ve iki serinin sonunda boş heap 229.132, boş PSRAM 8.310.416 bayt. Performans testinde boş heap en az 228.924 bayt, boş PSRAM sabit. Toplam 141 çekim, 141 tampon iadesi, 0 hata. İzleme sırasında beklenmeyen reset, watchdog veya brownout belirtisi görülmedi. |
| Elektriksel kısa devre ve kesin PCB şeması | BLOCKED · Takılı OV3660 ve deneysel eşleme fiziksel testte çalıştı. Elektriksel ölçüm ve bağımsız PCB eşlemesi bekleniyor. |

Fiziksel ölçümlerin tam kaydı ve seri çıktı Git dışındaki `firmware/.pio/sc0063f-private/physical-results.json` ve `physical-console.log` dosyalarında. 2 FPS sonucu test süresinin ortalamasıdır. En uzun HTTP isteği 500 ms kare aralığını aştı. Teknik mimar fiziksel kamera ve Wi-Fi doğrulamasını SC-006.4 başlangıcında onayladı.

## 12 Aralık 2026 — SC-006.4 PIR ve buzzer entegrasyon hazırlığı

Teknik mimarın onayladığı SC-006.3-F başlangıç ölçümü ESP32-S3 N16R8, 16 MiB Flash, 8 MiB PSRAM ve OV3660 PID `0x3660` ile alındı. Gerçek 640×480 JPEG çekiminde 141 başarılı kareye karşılık 141 tampon iade edildi. 60 saniyede 120 kare, ortalama 1,99982 FPS, ortalama HTTP isteği 202,030 ms ve en uzun istek 612,340 ms. Test sonu boş heap 229.132, boş PSRAM 8.310.416 bayt. Beklenmeyen reset, brownout veya watchdog görülmedi. Elektriksel kısa devre ölçümü ve bağımsız PCB eşlemesi **BLOCKED**.

| Kontrol | SC-006.4 sonucu |
| --- | --- |
| Regresyon ve ana ESP32-S3 derlemesi | PASS · 81 native C++ ve 257 Python testi geçti. `s3_compile` derlendi. Statik RAM 47.984 bayt (%14,6), Flash 1.197.480 bayt (%35,8). |
| Deneysel USB aktarımının ayrımı | PASS · `s3_compile` üç tanılama dizinini kaynak filtresinden çıkarıyor. Genel ELF içinde SCAM1, HTTP kamera ve temel donanım tanılama imzaları bulunmadı. Deneysel SCAM1 kodu yalnız kendi profilinde korunuyor. |
| Sır ve çıktı denetimi | PASS · Git'in gördüğü dosyalarda yerel parola ve anahtar değerleri eşleşmedi. `.env`, `secrets.h`, özel ağ yapılandırması, JPEG, PlatformIO çıktıları ve Flash yedekleri Git dışında. |
| PIR ve buzzer fiziksel doğrulaması | BLOCKED · GPIO1 PIR giriş adayı, GPIO14 buzzer kontrol çıkışı adayı. GPIO21 koşullu yedek. Pin başlığı eşlemesi, giriş ve çıkış seviyeleri, besleme bütçesi ve açılışta buzzer'ın kapalı kalması ölçülmeyi bekliyor. |

Adaylar ve ayrılan kart hatları [PINOUT.md](PINOUT.md) dosyasına, koşullu bağlantı tabloları ve dört ayrı fiziksel test [HARDWARE_TEST_PLAN.md](HARDWARE_TEST_PLAN.md) dosyasına eklendi. Bu aşamada fiziksel iş yapılmadı. Fiziksel çalışma teknik mimar onayını bekliyor.
