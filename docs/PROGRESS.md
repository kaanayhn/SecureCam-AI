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

## SC-006.4 fiziksel PIR ve buzzer durumu

SC-006.4-C'de kontrollü hareket komutundan önce GPIO1'de 60 ham kenar görüldü. Sayaç 0'dan 30'a çıktı ve fiziksel hareket doğrulaması durduruldu. Kararsızlığın kaynağı ve PIR modülünün durumu kesinleşmedi. SC-006.4-C-FIX.1'de `INPUT_PULLDOWN` ile PIR tamamen ayrıyken 60.009 ms'de `READY` görüldü. Sonraki 60 saniye dahil 24 seri kaydın tamamı LOW, kenar sayısı ve hareket sayacı sıfırdı. Bu sonuç boş GPIO1 için geçerlidir.

SC-006.4-C-FIX.2, bağlı PIR'ın elektriksel güvenliği doğrulanamadığı için **BLOCKED** kaldı. PIR, buzzer ve elektriksel ölçüm görevleri açık. Teknik mimar fiziksel kamera ve YOLO görüntü doğrulamasına geçilmesini onayladı.

## 12 Aralık 2026 — SC-007.1 gerçek ESP32 kamera ve YOLO doğrulaması

Kullanıcı PIR'ın üç kablosunun ayrıldığını teyit etti ve geri yüklemeyi onayladı. COM6 (`303A:1001`) üzerinden doğrulanmış HTTP kamera yedeği `0x10000` uygulama alanına yazıldı ve yazım hash'i geçti. İlk açılışta erişim noktası `ASSOC_TOOMANY` (5) bildirdi. Kullanıcı istemci kapasitesini düzelttikten sonra planlı RESET ile Wi-Fi ve OV3660 PID `0x3660` doğrulandı. Yerel IPv4 seri kayıttan dinamik alındı. `/health`, `/status` ve `/snapshot` başarılı. Geçersiz `X-Device-Key` 401 döndürdü ve çekim sayacını değiştirmedi. Beş gerçek 640×480 JPEG, CRC32 ve çözümleme kontrolünden geçti, beş tampon iade edildi.

`scripts/check_camera_yolo.py` ayrı bir okumaya yönelik tanılama aracı. Yerel `DEVICE_BASE_URL` ve `DEVICE_API_KEY` ayarlarını kullanıyor, her adımda tek yeni JPEG alıyor ve gecikirse kaçan çekim zamanlarını atlıyor. Doğrulanmış JPEG, mevcut OpenCV, YOLO11n, güvenlik bölgesi ve olay politikasıyla işleniyor. Tanılama %60 güven eşiği, üç ardışık kare ve uygulamanın varsayılan poligonunu kullanıyor. Dashboard ve arşiv akışları kendi cihaz sözleşmesiyle çalışmaya devam ediyor. Bu firmware yalnız kamera tanılama uçlarını sağlıyor, dolayısıyla heartbeat, fiziksel alarm ve cihaz kontrolü bu fiziksel koşuda **BLOCKED**.

İnsansız sahnede 60,145 saniyelik fiziksel koşu 117 geçerli kare, 0 başarısız HTTP isteği, 0 insan ve 0 olay üretti. Gerçek hız 1,94529 FPS. Dört HTTP isteği 500 ms'yi aştı, bunlardan üçü sonraki çekim aralığını kaçırdı. HTTP süresi ortalama 228,072 ms, en fazla 646,897 ms. JPEG doğrulama ve OpenCV çözümleme ortalama 1,413 ms, YOLO çıkarımı 8,709 ms, uçtan uca süre 239,283 ms. YOLO11n `cuda:0` üzerinde NVIDIA GeForce RTX 4060 Laptop GPU kullandı. Süreç CPU kullanımı bir mantıksal çekirdeğin ortalama %2,34'üydü. `nvidia-smi` ile 61 cihaz örneğinde GPU kullanımı ortalama %0,43 ve en fazla %3 ölçüldü. ESP32 boş heap koşu başında ve sonunda 228.816 bayttı. Boş PSRAM 8.310.460 bayttan 8.310.716 bayta çıktı. 117 kamera tamponu alındı ve iade edildi. Uptime artmaya devam etti ve reset nedeni değişmedi.

İnsanlı ilk koşudaki görüntü ters ve alt beden kadraj dışındaydı. %60 eşiğinde bu koşuda insan tespiti oluşmadı. Sonraki koşularda yalnız bilgisayar tarafındaki isteğe bağlı 180° yön düzeltmesi kullanıldı. Çözünürlük ve çıkarım ayarları korundu. Varsayılan bölgede 16 karenin 16'sında insan algılandı (%76,5–93,8) ve bölge olayı oluşmadı. Kişi kutularının alt kenarı görüntüye dayandığı için ayak konumu fiziksel olarak doğrulanamadı.

Kullanıcı merkezde dururken yalnız bu koşu için alt görüntü kenarına uzanan bir merkez poligonu kullanıldı. Uygulamanın kayıtlı bölgesi değiştirilmedi. İlk üç gerçek kare (çekimler 158, 159, 160) bölge içinde sınıflandırıldı. İlk iki karede olay oluşmadı. Üçüncü karede %92,1 güvenle tek yerel ihlal olayı oluştu. 15 geçerli kare alındı, tüm tamponlar iade edildi ve işaretli 640×480 JPEG Git dışında kaydedildi. Bu doğrulama kutunun alt orta noktasına dayanıyor. Varsayılan bölge içinde gerçek ayak konumu **BLOCKED**.

Python regresyonu 257/257, native C++ regresyonu 81/81. `git diff --check` ve yerel yapılandırma değerleriyle sır taraması geçti. Yerel ağ bilgileri, cihaz anahtarları, görüntüler ve geri dönüş imajları Git dışında. 2 FPS hedefi bu koşuda karşılanmadı. Bu aşamadan tam sistem entegrasyonuna geçiş teknik mimar onayını bekliyor.

## 13 Aralık 2026 — SC-007.2 ana firmware üretim adayı

Teknik mimar SC-007.1 gerçek kamera ve YOLO doğrulamasını onayladı. Önceki 1,945 FPS sonucu kabul edildi ve 2 FPS performans hedefi açık kaldı. Varsayılan poligonda gerçek ayak konumu, elektriksel doğrulama, PIR ve buzzer fiziksel testleri **BLOCKED**. HTTP kamera geri dönüş yedeği `firmware/.pio/sc0063f-private/sc0064b-http-ota0.bin` bayt düzeyinde korundu.

`s3_production`, kanıtlanmış OV3660 pin ve görüntü ayarlarını mevcut `CameraSnapshots`, `DeviceIo`, Wi-Fi ve HTTP API'ye bağlar. Eski kareler iade edilir ve tek JPEG lease'i gönderim sonucuna kadar sürer. Üç ardışık kamera isteği başarısız olursa kamera kapatılır, sağlık durumu güncellenir ve ağ ile durum API'si çalışmaya devam eder. PIR ve buzzer devre dışı bağları GPIO'ya erişmez. Telegram kodu korunur ve bu profil gerçek Telegram taşımasını başlatmaz. Fiziksel yükleme ve kart üzerindeki kabul testleri teknik mimar onayını bekliyor. [Test planı](HARDWARE_TEST_PLAN.md)

| Doğrulama | Sonuç |
| --- | --- |
| Üretim adayı ve tanılama derlemeleri | PASS · Yedi ESP32-S3 ortamı başarılı. Aday statik RAM 78.112 / 327.680 bayt (%23,8), uygulama Flash alanı 1.328.000 / 6.553.600 bayt (%20,3). ESP32-S3 imajı 16 MiB Flash bildiriyor ve esptool checksum ile doğrulama hash'ini geçerli buldu. `qio_opi` 8 MiB Octal PSRAM hedefi, dinamik RAM ve PSRAM ölçümü fiziksel testi bekliyor. |
| Native ve Python regresyonu | PASS · 88 native C++ ve 257 Python testi. Sahte SDK ile gerçek adaptörün başlangıcı, yönü, 250 ms eski kare sınırı, kısa yeniden çekim bütçesi, bozuk tamponlar, tampon iadesi ve devre dışı donanım bağları sınandı. |
| API ve durum yönetimi | PASS · C++ API'nin 13 yanıtı Python/Pydantic sözleşmesiyle doğrulandı. Beş HTTP ucu üretim ELF'sinde mevcut. Yazılım testlerinde heartbeat süresi, `STANDALONE`, `AI_ACTIVE`, `ARM`, `DISARM`, `SILENCE` ve eski oturum reddi geçti. |
| Git ve sırlar | PASS · `git diff --check` geçti. Git'in gördüğü 164 dosyada yerel sır veya özel çıktı eşleşmedi. Çalışan HTTP yedeği ve orijinal 16 MiB Flash yedeği SHA-256 kontrolünden geçti. |
| Fiziksel kabul | BLOCKED · Üretim adayı fiziksel karta yüklenmedi. Yeni profilin gerçek FPS, bellek ve backend bağlantısı ölçülmedi. |

## 13 Aralık 2026 — SC-007.3 fiziksel üretim adayı ve devam testi

Teknik mimar, kesinti öncesindeki fiziksel yazımı ve açılışı onayladı. Önceki HTTP imajı ve yazımın kapsadığı uygulama alanının okuma yedeği Git dışında korundu. Üretim adayı COM6 (`303A:1001`) üzerinden yalnız uygulama alanına yüklendi. Açılışta 16 MiB Flash, 8 MiB PSRAM ve OV3660 PID `0x3660` seri kayıtta doğrulandı. PIR, buzzer ve Telegram devre dışı kaldı. Görüntü sensörde 180° çevrildi. FastAPI görüntüyü tekrar çevirmedi. Devam koşusunda kartın DHCP adresi USB cihazının MAC adresiyle eşleştirildi. Kart ve bilgisayar aynı IPv4 alt ağındaydı. Firmware yeniden derlenmedi ve yüklenmedi.

| Fiziksel kontrol | Sonuç |
| --- | --- |
| Beş cihaz ucu ve yetkilendirme | PASS · `/health`, `/status`, `/snapshot`, `/heartbeat`, `/control` doğru anahtarla çalıştı. Yanlış anahtar beş uçta da 401 aldı. Beş 640×480 JPEG çözüldü. ARM tekrarı oturumu korudu. DISARM oturumu temizledi, yeni ARM farklı kimlik üretti. Eski oturum 409 ile reddedildi. SILENCE yanıtı doğrulandı. |
| Heartbeat | PASS · Son onaydan 14,807 sn sonra cihaz hâlâ `AI_ACTIVE`, 15,360 sn sonra `STANDALONE` idi. Tekrar gönderimle `AI_ACTIVE` dönüşü 0,428 sn içinde gözlendi. |
| FastAPI ve panel | PASS · İzole yerel panel gerçek `Esp32Client` kaynağını kullandı. Kimlik doğrulanmış sayfa, durum, gerçek JPEG, ARM/DISARM ve olay arşivi HTTP üzerinden doğrulandı. Panelin durum API'sinde `AI_ACTIVE` → `STANDALONE` → `AI_ACTIVE` görüldü. Mantıksal alarm etiketi kullanıldı. Kullanıcı izole test hesabıyla tarayıcıda paneli açtığını doğruladı. |
| İnsan ve güvenlik bölgesi | PASS · Geçici merkez poligonunda kenar koşusunun 34/34 karesinde insan vardı ve ihlal oluşmadı. Merkez koşusunda ARM sonrasındaki ilk iki uygun kare olay üretmedi, üçüncü kare %72,8 güvenle yerel olay üretti. 1 SQLite kaydı ve 640×480 işaretli fotoğraf doğrulandı. Alarm durumu `APPLIED`, bildirim `SKIPPED`. Geçici poligon izole panelde kullanıldı, sonra varsayılan geri getirildi. Varsayılan poligonda gerçek ayak konumu kadraj nedeniyle BLOCKED. |
| 120 sn performans | 131 başarılı kare, 0 başarısız HTTP isteği, 0 insan veya olay. Gerçek hız **1,092 FPS**. 2 FPS hedefi açık. HTTP snapshot ortalama 596,778 ms, maks. 3.699,142 ms. 44 snapshot 500 ms'yi aştı. `/status` ortalama 243,208 ms. JPEG çözümleme 1,551 ms, YOLO11n `cuda:0` çıkarımı 9,182 ms, uçtan uca 609,402 ms ortalama. |
| 120 sn kararlılık | 21 heartbeat başarılı, 0 başarısız. En uzun onay aralığı 8,582 sn. Boş heap 188.524–195.704 bayt, boş PSRAM 8.301.068–8.310.388 bayt. En çok bir tampon kullanımdaydı. Ardından boş duruma dönen örneklerde alınan ve iade edilen sayaçlar eşleşti. Beklenmeyen reset, brownout veya watchdog görülmedi. |
| Planlı USB kesintisi ve geri dönüş | PASS · USB ayrıyken panel `online=false` bildirdi. Durum ve fotoğraf uçları 504 döndü. Yeniden bağlandıktan sonra gerçek JPEG 200, durum çevrimiçi, AI sağlıklı ve mod `AI_ACTIVE` oldu. Sistem `DISARM` kaldı. Bu planlı açılış 120 saniyelik ölçümden sonra gerçekleşti. |
| Son doğrulama | PASS · 88 native C++ ve 257 Python regresyon testi, 13 API sözleşme kontrolü, `git diff --check` ve sır taraması geçti. Önceki HTTP yedeğinin ve üretim öncesi uygulama alanı okuma yedeğinin SHA-256 özetleri eşleşti. |

Çalışan ağ bilgileri, anahtarlar, görüntüler, test SQLite veritabanı ve geri dönüş imajları Git dışında. Fiziksel PIR ve buzzer, sensör arızasının tek başına enjekte edilmesi ve elektriksel doğrulama BLOCKED.

## 13 Aralık 2026 — SC-007.4 performans incelemesi

Teknik mimar SC-007.3'ün işlevsel fiziksel entegrasyonunu onayladı. 2 FPS performans kabulü açık kaldı. Telegram, PIR ve buzzer çalışması performans incelemesinden sonra ele alınacak. Çalışan üretim imajı, tam yazım aralığı yedeği ve önceki HTTP kamera uygulaması SHA-256 ile doğrulandı. Ölçümlerde aynı yüklü firmware, 640×480 JPEG, kalite 12 ve YOLO11n ayarları kullanıldı.

Beş 60 saniyelik koşu aynı yerel bağlantıda, sistem DISARM iken ayrı ayrı yürütüldü. Doğrudan A, B ve C koşuları mevcut Python cihaz istemcisiyle bir seferde tek kare istedi ve 500 ms çevrim hedefini korudu. B ve C'de heartbeat 5 saniyelik aralıkla gönderildi. C'de her çevrim başında durum sorgusu eklendi. D mevcut FastAPI ve YOLO döngüsünü tek başına çalıştırdı. E aynı döngüye, kimliği doğrulanmış panelden üç saniyelik durum yenilemesi ile önceki isteğin tamamlanmasından beş saniye sonra yinelenen fotoğraf çekimlerini ekledi. Panel kendi başına düzenli fotoğraf çekmediği için E'deki fotoğraflar kasıtlı yük oluşturdu.

Tanılama ve üretim sunucuları ESP-IDF `esp_http_server` kullanır ve JPEG'i aynı sunucu görevinde eşzamanlı gönderir. İki sürüm de `CAMERA_GRAB_WHEN_EMPTY` ile tek PSRAM tamponu kullanır. Tanılama doğrudan bir `esp_camera_fb_get` yapar, üretim 250 ms'den eski tamponu iade eder ve ilk bekleme 100 ms'yi aşmadıysa bir kez daha çekebilir. Üretimde tampon lease'i ağ gönderiminin sonuna kadar yaşar. SC-006.3-F tanılama kaydında ortalama tampon alma 0,670 ms ve sunucu gönderimi 101,976 ms idi. Tampon alma ölçümü, sürücü kuyruğunda hazır bulunan karenin yaşı veya sensör pozlama süresiyle aynı değildir.

FastAPI'nin cihaz istemcisi bağlantı havuzunu korur. AI döngüsü her çevrim başında durum alır, sonra snapshot ve çıkarım yapar. Geçerli kareye bağlı heartbeat gerektiğinde aynı çevrimde beklenir. Kurulu oturumda olay tesliminden önce ek durum doğrulamaları uygulanır. Panelin ayrı cihaz istemcisi durum sorgusunu ve kullanıcı istediğinde snapshot'ı doğrudan karta iletir. Kamera çekimleri ardışık ve kuyruksuzdur. Çevrim monotonik süreye göre 500 ms'den kalan kısmı bekler. Süre aşılırsa sonraki çevrim gecikir ve eski çevrimler biriktirilmez. [AI çevrimi](../app/security/runtime.py) · [Panel cihaz API'si](../app/api/device.py)

Kurulu Arduino ESP32-S3 çekirdeğinin kaynak varsayılanı `WIFI_PS_MIN_MODEM`. İncelenen iki firmware de bunu açıkça değiştirmiyor. Fiziksel aygıtın etkin güç tasarrufu modu ve RSSI'si mevcut üretim telemetrisinden okunamadı. Wi-Fi güç tasarrufunun katkısı ve üretim sürücüsündeki ek yakalamanın bağımsız süre maliyeti doğrulanmayı bekliyor. [Espressif Wi-Fi güç tasarrufu](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/wifi-driver/wifi-performance-and-power-save.html)

### Kontrollü koşu sonuçları

Snapshot HTTP süreleri A–C'de doğrudan istemcinin, D ve E'de AI akışının pencerede tamamlanan karelerine ait. E'deki panel fotoğrafları AI karelerine eklenmedi. Her pencere 60,000 saniye. Kaçan başlangıç sayısı, 120 hedef çekim zamanından pencere içinde başlayan ana çekimlerin çıkarılmasıyla hesaplandı. A, C ve D'de birer ana çekim pencere sonrasında tamamlandı. Geç tamamlanan istekler hata olarak sayılmadı.

| Koşu | FPS | Tamamlanan ana kare | Başlayan snapshot isteği | HTTP başarı / hata | Kaçan başlangıç | Snapshot HTTP min / ort / p50 / p95 / maks (ms) | Heartbeat başarı / hata, ort (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| A · Doğrudan snapshot | 1,383 | 83 | 84 | 83 / 0 | 36 | 123,1 / 619,5 / 474,9 / 1.357,4 / 3.191,2 | Uygulanmadı |
| B · Snapshot + heartbeat | 1,617 | 97 | 97 | 108 / 0 | 23 | 68,7 / 451,9 / 331,2 / 767,7 / 3.001,7 | 11 / 0, 197,8 |
| C · Snapshot + heartbeat + durum | 1,317 | 79 | 80 | 170 / 0 | 40 | 90,3 / 376,2 / 285,0 / 786,2 / 2.202,4 | 11 / 0, 249,5 |
| D · FastAPI + YOLO | 1,117 | 67 | 68 | 145 / 0 | 52 | 115,1 / 495,3 / 364,1 / 1.318,7 / 3.445,5 | 10 / 0, 331,0 |
| E · FastAPI + YOLO + panel yükü | 1,050 | 63 | 74 | 163 / 0 | 57 | 67,2 / 575,4 / 382,4 / 1.599,7 / 3.198,5 | 10 / 0, 221,8 |

| Koşu | Boş heap min–maks (bayt) | Boş PSRAM min–maks (bayt) | Alınan / iade edilen tampon | Tamamlanan tüm snapshot / ek tampon |
| --- | ---: | ---: | ---: | ---: |
| A | 189.084–195.988 | 8.302.696–8.310.536 | 152 / 152 | 84 / 68 |
| B | 194.024–195.988 | 8.302.696–8.310.728 | 180 / 180 | 97 / 83 |
| C | 190.516–195.988 | 8.302.504–8.310.728 | 150 / 150 | 80 / 70 |
| D | 192.356–195.988 | 8.302.696–8.310.728 | 134 / 134 | 69 / 65 |
| E | 188.544–195.856 | 8.300.672–8.310.204 | 135 / 135 | 76 / 59 |

Tampon tablosu boşta alınan iki seri örnek arasındaki farkı gösterir. Isınma ve pencere sonuna taşan istekler bu hesaba dahil. E'de pencere içinde 10 panel fotoğrafı ve 18 panel durum isteği tamamlandı. Beş koşuda 751 tamponun tamamı iade edildi ve seri örneklerde en fazla bir tampon kullanımdaydı. Her koşu sonunda boş heap 196.120 bayttı. A başlangıcından E sonuna boş PSRAM 8.310.892 bayttan 8.310.888 bayta geldi. En uzun heartbeat başlangıç aralığı 8,0 sn. Reset nedeni ve uptime sürekliliği korundu. Watchdog veya brownout kaydı görülmedi.

### Kanıtlar ve öncelikler

1. **Snapshot HTTP yolu ana darboğaz.** Yalnız snapshot isteyen A koşusunda da hız 1,383 FPS ve 36 snapshot 500 ms'nin üzerindeydi. Bu koşuda yanıt başlığına kadar p95 956,4 ms ve JPEG gövdesi p95 871,5 ms ölçüldü. Başlıktan önceki süre, kart içi çekim ile ağ beklemesini birlikte içerir. Başlıktan sonra gözlenen gövde beklemesi, düşüşün bir bölümünün çekim sonrasına ait olduğunu gösterir. A'da yalnız ilk snapshot yeni TCP bağlantısı açtı. D ve E'de tamamlanan AI snapshot'ları yeni bağlantı açmadı. Bağlantı kurulumunu ilk optimizasyon olarak değiştirmek için kanıt yok.
2. **Ek tampon alımı gerçek ve sık.** Beş koşunun boşta sayaçları, 406 tamamlanmış snapshot için 345 ek tampon alımı gösterdi. Kodda ikinci alımın tek yolu eski kare kontrolüdür. Bu sayımlar ek SDK çağrısının süre maliyetini ölçmez. İlk değişiklik adayı, `firmware/src/esp32/production/ov3660_camera.cpp` ve `firmware/src/esp32/device_http.cpp` üzerinde ilk alım, eski kare nedeniyle tekrar ve soket gönderimi sürelerini ayrı seri telemetriyle ölçmektir. `firmware/src/esp32/network.cpp` üzerinden RSSI ve etkin Wi-Fi güç tasarrufu okunarak sonraki karşılaştırma aynı erişim noktasında yapılabilir. Risk, yoğun seri kayıt yükünün ölçümü değiştirmesidir. Aralıklı özetler bu etkiyi sınırlar.
3. **Çevrim başına durum sorgusu ilave seri bekleme oluşturuyor.** B 1,617 FPS, C 1,317 FPS, D 1,117 FPS verdi. C ve D'de durum sorgusu sırasıyla ortalama 277,6 ve 296,8 ms sürdü. D ve E'de YOLO ortalamaları 12,5 ve 11,7 ms oldu. `app/security/runtime.py` içinde durum yenileme aralığı, özellikle DISARM iken, ölçümlü olarak azaltılabilir. ARM oturumu değişimleri ve olay gönderimi öncesindeki güncel durum doğrulamaları korunmalı. Risk, durum bilgisinin eskimesi ve alarm yetkilendirmesinin gecikmesidir. `tests/test_runtime.py` ve `tests/test_live_device.py` ile doğrulanmalı.
4. **Panel ayrı fotoğraf isteği oluşturuyor.** E'de ek yükle birlikte AI akışı 1,050 FPS ve snapshot p95 1.599,7 ms gördü. D p95 1.318,7 ms idi. Koşular sıra ile birer kez alındığından fark bütünüyle panel yüküne atfedilemez. `app/api/device.py` ve `app/security/runtime.py` üzerinden tek kamera üreticisinin son geçerli JPEG'i paylaşması, panelin karta gönderdiği ikinci fotoğraf talebini kaldırabilir. Mevcut kimlik doğrulaması ve tazelik süresi korunmalı, eski kare uyarısı açık olmalı. `tests/test_web_device.py`, `tests/test_web_integration.py` ve `tests/test_runtime.py` ile sınanmalı.
5. **Zamanlama ve Wi-Fi deneyleri.** Monotonik sabit zaman hedefi ve kaçan aralığı atlama yaklaşımı ölçüm için aday. 500 ms'yi aşan HTTP istekleri devam ederken yalnız zamanlayıcı değişikliği 2 FPS sağlamaz. Modem-sleep karşılaştırması, etkin ayar ve RSSI ölçülüp donanım testine ayrıca onay verildikten sonra yapılmalı. Elektriksel doğrulama BLOCKED.

Üretim veya uygulama optimizasyonu bu aşamada uygulanmadı. 2 FPS kriteri beş koşuda da karşılanmadı. Tarama ve dosya kontrolleri için ham ölçüm betiği, uçucu kimlik bilgileri ve ayrıntılı JSON/seri kayıtları Git dışında saklandı.

### Commit hazırlığı

İşlevsel kabul için çalışma ağacındaki aday kapsam aşağıdadır. PIR tanılama dosyaları üretim dışı hazırlık olarak korunur. `platformio.ini` ve donanım belgeleri birden fazla aşamanın değişikliklerini içerdiği için ayrı commit'lere bölünürse ilgili değişikliklerin ayrı ayrı seçilmesi gerekir.

- Üretim ve tanılama kaynakları — `firmware/platformio.ini`, `firmware/README.md`, `firmware/include/esp32/ov3660_camera.h`, `firmware/include/integration/camera_source.h`, `firmware/include/integration/disabled_peripherals.h`, `firmware/include/secrets.example.h`, `firmware/src/integration/camera_source.cpp`, `firmware/src/esp32/production/main.cpp`, `firmware/src/esp32/production/ov3660_camera.cpp`, `firmware/src/esp32/pir_diagnostics/main.cpp`.
- Kamera testleri ve çalıştırıcıları — `firmware/test-native.ps1`, `firmware/test/test_core/native_tests.h`, `firmware/test/test_core/test_main.cpp`, `firmware/test/test_core/test_ov3660_camera.cpp`, `firmware/test/camera_sdk/driver/gpio.h`, `firmware/test/camera_sdk/esp_camera.h`, `firmware/test/camera_sdk/esp_err.h`, `firmware/test/camera_sdk/esp_memory_utils.h`, `firmware/test/camera_sdk/esp_timer.h`.
- Python, panel ve belgeler — `app/detection/engine.py`, `scripts/check_camera_http.py`, `scripts/check_camera_yolo.py`, `templates/dashboard.html`, `templates/events.html`, `docs/HARDWARE_TEST_PLAN.md`, `docs/PROGRESS.md`.

Yerel kimlik bilgileri, SQLite veritabanları, JPEG'ler, model ağırlıkları, derleme çıktıları, ham ölçüm kayıtları ve Flash yedekleri Git dışında kalır.

## 13 Aralık 2026 — SC-007.4-FIX sınırlı performans optimizasyonu

- OV3660, iki PSRAM tamponu ve `CAMERA_GRAB_LATEST` ile en yeni kareyi hazır tutuyor. HTTP bir seferde tek tampon ödünç alıyor ve soket hatasında da iade ediyor. 250 ms tazelik sınırı, 180° düzeltmenin başlangıç sınırı ve artan sensör zaman damgası korunuyor. Sürücü yalnız hızlı tamamlanan ilk alım eskiyse bir ek alım yapabiliyor. VGA, JPEG kalite 12 ve kamera GPIO haritası aynı. [Espressif esp32-camera](https://github.com/espressif/esp32-camera)
- FastAPI sakin sahnede durum yanıtını en çok 2 saniye kullanıyor. Bağlantı veya kare hatasında ve panel ARM/DISARM komutunda önbellek geçersizleşiyor. Güvenlik bölgesindeki karelerden önce ve olay sayacını ilerletebilen karelerden sonra mevcut ARM oturumu doğrulanıyor. Olay servisi ve cihazın kendi oturum doğrulamaları korunuyor. Heartbeat için 5 saniyelik hedef, 15 saniyelik cihaz zaman aşımı, 0,60 güven eşiği, üç kare koşulu ve monotonik görüntü çevrimi aynı.
- Panel, AI çalışırken 2 saniyeyi aşmayacak son geçerli JPEG'i sunuyor. Güncel kare yoksa açık hata veriyor. Kullanıcı ayrıca kontrollü doğrudan çekim isteyebiliyor. AI karesi tek kayıt olarak tutuluyor ve panel yanıtı kimlik doğrulamasını koruyor.
- Üretim imajı derlendi. Flash kullanımı 1.329.256 / 6.553.600 bayt, statik RAM 78.160 / 327.680 bayt. Sağlama toplamı ve imaj hash'i geçerli. Kullanıcı onayından sonra çalışan uygulamanın 1.347.584 baytlık yazım aralığı okundu ve arşivdeki önceki üretim imajıyla karşılaştırıldı. Yalnız `0x10000` uygulama alanı güncellendi. Yazım özeti doğrulandı. COM6 üzerinden PID `0x3660`, 16 MiB Flash, 8 MiB PSRAM ve 180° yön doğrulandı.

| Tam sistem ve panel | SC-007.4 E | SC-007.4-FIX |
| --- | ---: | ---: |
| Test süresi | 60 sn | 120 sn |
| Geçerli AI kareleri | 63 | 186 |
| Gerçek FPS | 1,050 | 1,550 |
| Snapshot HTTP ortalama / p95 / maks | 575,4 / 1.599,7 / 3.198,5 ms | 385,1 / 901,7 / 6.446,1 ms |
| YOLO ortalama | 11,7 ms | 8,9 ms |
| Uçtan uca ortalama | 591,1 ms | 396,9 ms |
| Başarılı / hatalı heartbeat | 10 / 0 | 21 / 0 |
| AI çevriminin durum sorguları | 62 | 50 |
| Ek tampon alımı | 59, ölçüm sınırındaki ve ısınmadaki isteklerle | 0, 115,1 sn kart telemetrisi |

Chrome panelinin 24 fotoğraf denemesinin 19'u AI karesini kullandı. Beşinde tazelik sınırı nedeniyle güncel kare sunulmadı. Ölçüm içinde panel karta ayrı snapshot göndermedi. En uzun heartbeat başlangıç aralığı 13,17 sn, başarılı yanıtlar arasındaki en uzun süre 13,78 sn idi. Panelin 24 durum örneği `AI_ACTIVE` ve çevrimiçiydi. Uzun HTTP gecikmelerinin 15 sn heartbeat zaman aşımına yaklaşabildiği kaydedildi. Ölçümün ardından panel üzerinden ARM, DISARM, eski ARM oturumuna HTTP 409 ve ayrı bir fiziksel 640×480 snapshot doğrulandı.

Geçici merkez bölgesindeki üç ardışık gerçek kare, %90,9 güvenle bir mantıksal alarm üretti. SQLite kaydı ve arşivdeki 640×480 JPEG doğrulandı. Bildirim durumu `SKIPPED` idi. Test sonunda sistem DISARM'a alındı, test panelinin geçici bölgesi geri alındı ve panel kapatıldı.

Kartın 115,1 saniyelik sayaç aralığında 177 ilk alım ortalama 0,631 ms, 177 JPEG soket gönderimi ortalama 129,627 ms sürdü. Ek alım gerçekleşmediği için ek alım ortalaması yok. 177 tamponun 177'si iade edildi. Boş heap 188.656–195.836 bayt, boş PSRAM 8.240.032–8.248.672 bayt. RSSI −46 ile −26 dBm arasında, etkin mod `WIFI_PS_MIN_MODEM`. Wi-Fi güç tasarrufu ayarı korundu ve güç tüketimi ölçülmedi. Ölçümde HTTP cihaz hatası, beklenmeyen reset, watchdog veya brownout görülmedi. [Espressif Wi-Fi API](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/network/esp_wifi.html)

Testler öncesi ve sonrası boşta heap 196.100 bayt, boşta PSRAM 8.249.368 bayt. Toplam 334 tampon alındı ve 334 tampon iade edildi. 260 Python ve 89 native C++ testi geçti. `git diff --check` ve 164 dosyalık yerel sır taraması temiz. Tam 2 FPS kriteri FAIL. Elektriksel doğrulama ile varsayılan güvenlik bölgesinde gerçek ayak konumu testi BLOCKED. Telegram, PIR ve buzzer devre dışı. Ölçülen FPS iyileştiği ve fiziksel testte kararlılık korunduğu için yüklü SC-007.4-FIX imajının kullanılması önerildi. Önceki uygulamanın doğrulanmış geri dönüş yedeği Git dışında duruyor. Teknik mimar onayı bekleniyor.

## 13 Aralık 2026 — SC-008 Telegram ve uzaktan kontrol

Teknik mimar SC-007.4-FIX işlevsel fiziksel kabulünü ve kararlılığını onayladı. Referans tam sistem hızı 1,550 FPS, ortalama uçtan uca süre 396,9 ms, en uzun HTTP 6.446,1 ms ve başarılı heartbeat yanıt aralığı en çok 13,78 sn. 2 FPS kriteri FAIL ve performans optimizasyonu kapatıldı.

- Python, `AI_ACTIVE` olayında mevcut SQLite arşivi ve oturum doğrulamasından sonra yalnız kayıtlı özel alıcıya işaretli JPEG gönderir. Bir teslimat aynı anda çalışır, daha sonraki kareleri bekletmez. Mevcut 30 sn cooldown ve kalıcı olay makbuzu korunur. Teslimat hatası yerel arşivi silmez.
- ESP32, gelen Telegram komutlarının tek tüketicisidir. HTTPS sertifika paketi ve ana makine adı doğrulaması etkindir. Yalnız doğrulanmış sohbet ve kullanıcı eşleşmesi kabul edilir. Ayrı Telegram görevi Wi-Fi/HTTP ve yerel durum döngülerinden bağımsızdır. `/foto` için en fazla 512 KiB'lık geçici PSRAM kopyasıyla kamera tamponu TLS gönderiminden önce iade edilir. [Telegram Bot API](https://core.telegram.org/bots/api) · [ESP-IDF HTTPS doğrulaması](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/protocols/esp_http_client.html)
- Bot kimliği `getMe` ve `getWebhookInfo` ile doğrulandı. PC tarafından güncelleme çekilmedi. Yerel kimlikler ve ağ bilgileri derleme için Git dışında kullanıldı. `s3_production_telegram_physical` derlemesi statik RAM olarak 78.192 / 327.680 bayt, Flash olarak 1.330.496 / 6.553.600 bayt kullandı. Kullanıcı onayından sonra çalışan imajın üzerine yazılacak uygulama alanı okunup SC-007.4-FIX imajıyla karşılaştırıldı. COM6 `303A:1001` üzerinden yalnız `0x10000` uygulama alanına yazıldı ve yazım özeti doğrulandı. Mevcut 16 MiB Flash, 8 MiB PSRAM, OV3660 `0x3660`, 180° yön, 640×480 JPEG, iki PSRAM tamponu ve 250 ms kare tazeliği korundu.
- Kullanıcı özel sohbette `/start`, `/yardim`, `/durum` ve `/foto` yanıtlarını ve gerçek kamera görüntüsünü gördü. `/alarm_ac` sonrasında kartın `AI_ACTIVE`, kurulu ve geçerli ARM oturumu taşıdığı cihaz HTTP yanıtında doğrulandı. İlk geçici merkez bölgesi koşusunda uygun kareler art arda gelmedi. İkinci koşuda değişmeyen %60 güven eşiğiyle üç uygun kare, %74,4 güvenli tek olay, `APPLIED` alarm durumu ve SQLite arşivinde 640×480 işaretli JPEG doğrulandı. Telegram yüklemesi 821,7 ms, üçüncü kareden Telegram API onayına kadar 1.584,6 ms sürdü. Kullanıcı işaretli fotoğrafı ve `/sustur` yanıtını telefonda gördü. Telefon ekranına ulaşma süresi bağımsız olarak ölçülmedi.
- Kullanıcı AI açıkken `/alarm_kapat` yanıtını gördü. Kart `DISARM`, mantıksal alarm pasif ve ARM oturumu boş olarak doğrulandı. Geçici bölge kaldırılıp FastAPI ve YOLO durduruldu. Son başarılı heartbeat yanıtı ile `STANDALONE` durumunun ilk görülmesi arasında 15,158 sn ölçüldü. Bilgisayar açık ve kart USB'den beslenirken kullanıcı `/durum`, `/foto`, `/alarm_ac` ve `/alarm_kapat` yanıtlarını gördü. Cihaz API'si aynı sırada `DISARM → ARM → DISARM` ve oturumun açılıp kapandığını bağımsız olarak gösterdi. Bilgisayarın fiziksel olarak kapalı olduğu besleme senaryosu sınanmadı.
- Son 120 sn Chrome, FastAPI, YOLO11n CUDA ve gerçek Telegram polling koşusunda 188 başarılı kare, **1,567 FPS**, 295 başarılı cihaz HTTP isteği ve sıfır cihaz HTTP veya kare hatası ölçüldü. Snapshot HTTP ortalama / p95 / en yüksek 307,2 / 832,0 / 3.131,2 ms. YOLO çıkarımı ortalama 11,3 ms, uçtan uca süre 322,5 ms. Heartbeat 22/22, başarılı yanıtlar arasındaki en uzun aralık 10,58 sn. Panel 24 fotoğraf denemesinin 21'inde taze AI karesi gösterdi, üçünde tazelik uyarısı verdi.
- Kart sayaçlarının 115,1 sn aralığında 179/179 tampon iadesi, bir ek alım ve sıfır soket gönderim hatası görüldü. Boş heap 129.696–180.300, boş PSRAM 8.235.060–8.244.848 bayt. RSSI −51 ile −31 dBm. Telegram'ın 27 sorgusundan 20'si başarılı, yedisi başarısız oldu. Sınırlı geri çekilme ile sorgu tekrar çalıştı. Son koşuda yeni alarm üretilmedi. Telegram bildirim süresi önceki gerçek olayla ölçüldü. Beklenmeyen reset, watchdog veya brownout görülmedi.
- 262 Python ve 89 native C++ testi, ESP32-S3 derlemesi, `git diff --check` ve 164 dosyalık yerel sır denetimi başarılı. Yabancı sohbet ve kullanıcı, grup, bot ve geçmiş güncellemelerin reddi yazılımda doğrulandı. Yetkisiz ikinci bir gerçek hesapla fiziksel sınama yapılmadı. Elektriksel ölçüm, varsayılan bölgedeki ayak konumu ve fiziksel PIR/sesli alarm **BLOCKED**. 2 FPS **FAIL** ve bu aşamada tekrar optimizasyon yapılmadı. SC-008 imajı kartta kaldı, SC-007.4-FIX geri dönüş yedeği korunuyor. Teknik mimar onayı bekleniyor.

## 13 Aralık 2026 — SC-008.3 PIR ve buzzer incelemesi

Teknik mimar SC-008'in işlevsel fiziksel entegrasyonunu onayladı ve bu imajı teslim referansı olarak kabul etti. Referans sonuçları 1,567 FPS, 22/22 heartbeat, 20/27 Telegram sorgusu ve beklenmeyen reset, watchdog veya brownout olmaması. 2 FPS kabulü FAIL olarak açık, performans çalışması kapalı.

- Daha önce fiziksel karta yazımı doğrulanan SC-008 uygulama imajının 1.345.008 baytlık kopyası Git dışında korundu. Orijinal ve kopya SHA-256 `F844135302F8A4171B8CC5FCC360204C140D82BE05AAB452572D08EBFB0124EC` ile eşleşti. İmaj checksum ve dahili doğrulama hash'i de geçerli. Önceki geri dönüş imajları korundu.
- GPIO1 ve GPIO14, OV3660'un çalıştığı pin eşlemesinin dışında. GOOUUU referansında GPIO1 isteğe bağlı Qwiic SDA hattıdır ve GPIO14 başlıkta bulunur. KSTK-1351 satış belgesi ilgili PCB hatlarını veya boşta yükleri tanımlamıyor. HW-416-B için örneklerde orta uç sinyaldir. Eldeki kartın VCC/GND yönü, OUT seviyesi ve güç sıralaması doğrulanamadı. Önceki bağlı PIR koşusunda 60 ham kenar ve 30 sayaç artışı, sensörsüz pull-down koşusunda sıfır kenar görüldü. Bu bulgular sensörün arızalı olduğunu kesinleştirmiyor. [KSTK-1351](https://www.komponentci.net/esp32-s3-n16r8-esp32-cam-ov3660-24ghz-wi-fi-ble-kamera-gelistirme-karti-pmu62643) · [GOOUUU kart referansı](https://github.com/profharris/GOOUUU_ESP32-S3-CAM/blob/main/README.md) · [HW-416-B örneği](https://sites.google.com/view/rortic/cyr-pendientes/pend-ud-2-introducci%C3%B3n-a-la-rob%C3%B3tica)
- Buzzer üzerindeki LOW tetikleme ve GND/I/O/VCC bilgisi, modülün besleme aralığını, akımını, I/O üzerindeki pull-up gerilimini veya 3,3 V ile güvenli kapanışını belirlemiyor. ESP32-S3 veri sayfası GPIO14 için açılışta tipik 60 µs LOW darbesi bildiriyor. Kapalı durumun reset süresince güvence altına alınması gerekiyor. Her iki modülün fiziksel testi ve elektriksel doğrulama **BLOCKED**. Üretim imajı iki modülün devre dışı bağlarını kullanıyor. Karta imaj yazılmadı ve periferi bağlantısı yapılmadı. [Espressif açılış geçişleri](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf#page=18) · [ESP32-S3 lojik eşikleri](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf#page=65)
- 89 native C++ ve 262 Python testi yeniden geçti. Yerel çekirdekte 10 sn yazılımsal PIR ısınması, yeni yükselen kenar, `ARM + STANDALONE`, 30 sn cooldown ve aynı HIGH için tek olay doğrulandı. Sahte taşıyıcıyla PIR JPEG işi ve eski oturumda gönderimin engellenmesi, sahte çıkışla 5 sn alarm, başlangıçta kapalı durum, DISARM ve SILENCE doğrulandı. Yazılım testleri sensörün fiziksel sinyal kararlılığına veya buzzer sesine ilişkin kabul sağlamıyor. Anormal ham kenarları bastıran filtre eklenmedi.
- Kullanıcı kartı PIR ve buzzer ayrıkken USB-OTG'ye yeniden taktı. Gerçek OV3660 `0x3660`, yerel 640×480 JPEG, FastAPI ve YOLO11n CUDA doğrulandı. Kullanıcı Telegram `/durum` yanıtını ve `/foto` ile gerçek fotoğrafı telefonda gördü. Üretim imajı veya kamera pin eşlemesi değişmedi.
- 122,943 sn fiziksel regresyonda 52 geçerli JPEG, 2 snapshot zaman aşımı, 16/16 başarılı heartbeat ve 56/56 tampon iadesi kaydedildi. İki snapshot zaman aşımı, başarılı heartbeat yanıtlarının 17,171 sn arayla geldiği pencerede oluştu. Bir önceki heartbeat yanıtıyla sonraki istek başlangıcı arasında 16,993 sn, firmware zaman aşımı ise 15 sn idi. Bu aralıktaki cihaz modu doğrudan örneklenmedi. Son kontrolde cihaz `AI_ACTIVE`, DISARM, mantıksal alarm pasif ve kamera sağlıklıydı. İlk açılış sonrasında yeni reset, watchdog veya brownout görülmedi. Kamera ve Telegram işlevleri doğrulandı, kesintisiz görüntü ve 15 sn altında heartbeat sürekliliği bu koşuda sağlanmadı. İki çevre birimi devre dışı olan SC-008 imajı teslim referansı olarak öneriliyor. Teknik mimar onayı bekleniyor.

### SC-008.3-B bağlı MH-FMD ses sonucu

Fiziksel ses testi **FAIL**. COM6'ya gönderilen tek `TEST` komutunun `DONE` yanıtı 1.000,6 ms sonra geldi. Kullanıcının ayrıntılı teyidine göre modül yalnız anlık bir tık çıkardı ve bir saniye boyunca ötmedi. Pasif varyant olasılığı güçlendi. Eldeki MH-FMD varyantı, 3,3 V besleme ve I/O uyumu doğrulanmayı bekliyor. PWM yalnız teknik olarak değerlendirildi. Firmware değişikliği, yükleme veya ek kart komutu yapılmadı. [Ses sonucu ve PWM koşulları](HARDWARE_TEST_PLAN.md#bağlı-mh-fmd-için-düzeltilen-ses-sonucu)

### SC-008.3-B-PWM sonuç kaydı

**Fiziksel PWM testi PASS.** Aynı buzzer tanılama profilindeki `PWMTEST`, GPIO14 üzerinde 2 kHz, %50 görev döngüsü ve 1.000 ms süreyle yapılandırıldı. İlk imaj PWM'i başlatamadı ve kart `STOPPED` yanıtı verdi. LEDC çağrısı düzeltildikten sonra kullanıcı yeni yüklemeyi onayladı. Düzeltilmiş imajın tek fiziksel denemesinde `PWM_DONE` 1.001,1 ms sonra alındı ve kullanıcı yaklaşık bir saniye kesintisiz ton duydu. Besleme 3,3 V kaldı. Elektriksel uyumluluk **BLOCKED**. Derleme ile altı masaüstü senaryosu geçti. SC-008 geri dönüş imajı Git dışında korundu. [Donanım test kaydı](HARDWARE_TEST_PLAN.md#sc-0083-b-pwm-son-deneme)

### SC-008.4 üretim buzzer entegrasyonu

Teknik mimar GPIO14, 3,3 V, 2 kHz ve %50 görev döngüsündeki fiziksel PWM testini işlevsel olarak onayladı. SC-008 Telegram üretim profili, mevcut tanılama profiliyle paylaşılan LEDC sürücüsüne geçirildi. Buzzer için zamanlayıcı 1 ve kanal 1 kullanılıyor. Kamera yapılandırmasındaki kaynaklar korunuyor. Alarm sayacı 5.000 ms, çıkış alarm dışında HIGH. DISARM ve `/sustur` mevcut alarm yolunu kullanıyor. Elektriksel ölçüm yapılmadı ve üretim imajı karta yazılmadı. GPIO1 ve HW-416-B bağlantısı **BLOCKED**. Mevcut iki PIR tanılama profili korundu. [Donanım test planı](HARDWARE_TEST_PLAN.md#sc-0084-üretim-buzzerı-ve-pir-hazırlığı)

Üretim, mevcut buzzer ve PIR pull-down profilleri derlendi. Telegram etkin üretim imajı 1.337.678 bayt Flash ve 78.332 bayt statik RAM kullanıyor. İmaj sağlama toplamı ve gömülü doğrulama özeti geçerli. 91 native C++ testi, 262 Python testi ve 13 cihaz API sözleşme kontrolü geçti. Yeni native testler gerçek buzzer adaptörünün beş saniyelik durum geçişini, DISARM/SILENCE davranışını ve LEDC hatasında GPIO14'ün HIGH'a alınmasını sahte SDK ile sınadı. SC-008 geri dönüş imajının SHA-256 özeti değişmedi.

### SC-008.5 son PIR değerlendirmesi

**PIR görevi BLOCKED olarak kapatıldı.** SC-008.4 buzzer üretim yazılımı teknik mimar tarafından onaylandı ve korundu. Mevcut `s3_pir_diagnostics` ve `s3_pir_diagnostics_pulldown` kaynakları incelendi. Yeni tanılama yazılımı, fiziksel hareket denemesi veya firmware yüklemesi yapılmadı. PIR'a enerji verilmedi.

- Önceki ham seri kayıtta hareket komutundan önce 11,150 saniyede 30 yükselen ve 30 düşen kenar var. 30 LOW aralığının 29'u ve 29 HIGH aralığının 15'i 10 ms örnekleme sınırında. Sensör ayrıyken pull-down koşusunda sıfır kenar ve sıfır hareket kaydedildi. Bu kayıtlar modül, bağlantı veya besleme kaynaklı nedenleri ayrıştırmaya yetmiyor.
- Joy-IT'in SEN-HC-SR501 PCB kılavuzu `OUT/DATA` ucunu ortada gösteriyor ve kendi varyantı için 5 V besleme, 3 V lojik belirtiyor. ESP32-S3'ün 3,3 V beslemede HIGH giriş eşiği yaklaşık 2,48 V. Bu veriler, eldeki HW-416-B kartında dış uçların VCC/GND yönünü, OUT gerilimini veya güç sıralamasını doğrulamıyor. GPIO1 giriş adayı olarak kalıyor. GOOUUU referansında Qwiic SDA ile paylaşılabildiği için gerçek karttaki hat da doğrulanmayı bekliyor. [Joy-IT PCB kılavuzu](https://joy-it.net/files/files/Produkte/SEN-HC-SR501/SEN-HC-SR501_Manual_2024-04-16.pdf#page=2) · [Besleme ve lojik seviyeleri](https://joy-it.net/en/products/SEN-HC-SR501) · [ESP32-S3 giriş eşikleri](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf#page=65) · [GOOUUU kart referansı](https://github.com/profharris/GOOUUU_ESP32-S3-CAM/blob/main/README.md)

## 13 Aralık 2026 — SC-009 final üretim doğrulaması

- SC-008.4 üretim yazılımı ve SC-008.5 PIR **BLOCKED** kararı teknik mimar tarafından onaylandı. SC-008.4 imajı kullanıcı izniyle COM6 üzerinden yalnızca `0x10000` uygulama alanına yazıldı. Önceki uygulama alanı yedeği, SC-008 geri dönüş imajı ve yeni imajın karttaki özeti doğrulandı. Kamera, Wi-Fi, FastAPI, panel ve YOLO11n CUDA gerçek kartla çalıştı. İlk açılışta DHCP adresi alınamadı. Erişim noktası yeniden başlatılınca bağlantı kuruldu.
- Gerçek görüntüyle üç ardışık ihlal, SQLite olayı, Telegram'da işaretli fotoğraf ve yaklaşık beş saniyelik otomatik buzzer uyarısı doğrulandı. Ayaklar görünmediğinden geçici merkez poligonu kullanıldı. Varsayılan poligon geri yüklendi ve fiziksel testi **BLOCKED** kaldı.
- Kamera ve panel 120 saniyede 224 geçerli kare, 340/340 başarılı HTTP isteği ve 23/23 heartbeat üretti. Yanıtlar arası en uzun boşluk 5,67 sn. Önceki 15 sn aşımı saha kaydında korunuyor. Seri ölçümde 215/215 tampon iadesi ve sıfır beklenmeyen reset, brownout veya watchdog görüldü. 2 FPS hedefi **FAIL** (1,867 FPS). Telegram sorgu sürekliliği **FAIL** (13/26 başarılı). İşlevsel teslimatlar ayrı doğrulandı.
- 262 Python ve 91 native C++ testi geçti. Yeni özellik ve performans değişikliği yapılmadı. Sonuçlar [final donanım kaydında](HARDWARE_TEST_PLAN.md#sc-009-final-sistem-doğrulaması) ve çalıştırma komutları [README'de](../README.md#teslim-yapılandırması-ile-gerçek-cihazı-çalıştırma) yer alıyor. Commit ve push teknik mimar onayı bekliyor.
- `/alarm_kapat` etkin buzzer'ı yaklaşık 2,46 saniyede durdurdu. `/sustur` ile süreden önce fiziksel kapatma **FAIL**, son denemede kart 5,21 saniyelik alarm gözlemi verdi. FastAPI durduktan sonra son heartbeat yanıtını izleyen 15,05 saniyede STANDALONE gözlendi. Durum, fotoğraf ve Telegram ARM/DISARM kullanıcı tarafından doğrulandı.
- Ayrı USB güç kaynağıyla bilgisayardan bağımsız çalışma **PASS**. COM6 kapalıyken kart STANDALONE, DISARM, kimlik doğrulamalı 640×480 kamera ve gerçek Telegram fotoğrafıyla doğrulandı. PIR ve elektriksel ölçüm **BLOCKED** kaldı.

## 14 Aralık 2026 — SC-010 proje kapanışı

- Fiziksel sistem testleri ve üniversite sunumu tamamlandı. Geliştirme, SC-009 final ölçümleri ve bilinen sınırlamalar korunarak kapatıldı.
- README, kurulum ve doğrulama kayıtlarıyla yerel `v1.0.0` sürümü hazırlandı. Gerçek ağ ve Telegram ayarları, yerel panel kimlik bilgileri, çekimler, veri tabanları ve firmware imajları yayımlanacak kapsamın dışında tutuldu. Örnek ayarlar `.env.example` ve `firmware/include/secrets.example.h` dosyalarında yer alıyor.
- GitHub yayını proje sahibi tarafından VS Code üzerinden `kaanayhn/SecureCam-AI` deposuna yapılacak. İlk yayın için private görünürlük öngörülüyor. Public geçiş ayrı onaya bağlı.
