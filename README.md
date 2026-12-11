# SecureCam AI

ESP32-S3 ve yapay zekâ destekli güvenlik kamerası prototipi. Yerel kontrol paneli ESP32 cihaz durumunu, tekil fotoğrafları, olay arşivini, polygon bölgesini ve AI ayarlarını yönetir. Simülatör, donanım gerektirmeyen sentetik JPEG ve PIR olayları üretir.

- [Teknik geliştirme rehberi](docs/SecureCam_AI_Gelistirme_Plani.md)
- [İlerleme ve test sonuçları](docs/PROGRESS.md)
- [Firmware ve Windows native testleri](firmware/README.md)
- [Güncel cihaz API sözleşmesi](docs/DEVICE_API.md)
- [Pin ve donanım doğrulama durumu](docs/PINOUT.md)
- [Fiziksel kurulum ve test planı](docs/HARDWARE_TEST_PLAN.md)

## Windows kurulumu

VS Code'da proje klasörünü açın ve aşağıdaki komutları kök dizindeki PowerShell terminalinde çalıştırın. Tercih edilen sürüm Python 3.11'dir.

```powershell
py -3.11 -m venv .venv
```

`py` Python 3.11'i bulamazsa, kurulu yorumlayıcıyı tam yoluyla çağırın. Aşağıdaki yol kullanıcıya özel standart Windows kurulumuna aittir.

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
```

PyTorch ve torchvision'u önce proje ortamına yükleyin. Windows x64 ve Python 3.11 için CUDA 12.8 paketleri aşağıdadır. NVIDIA sürücüsü erişilebilir olmalıdır.

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cu128 torch==2.10.0+cu128 torchvision==0.25.0+cu128
```

Yalnızca CPU kullanılan bir bilgisayarda resmi CPU paketlerini seçin.

```powershell
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.10.0+cpu torchvision==0.25.0+cpu
```

Seçtiğiniz PyTorch kurulumunun ardından Ultralytics, OpenCV, NumPy ve mevcut proje paketlerini PyPI üzerinden yükleyin. `requirements.txt` CPU ve CUDA tekerleklerinin ortak sürüm numaralarını sabitler.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available())"
```

Kurulum kaynakları [resmi PyTorch paket eşleştirmeleri](https://pytorch.org/get-started/previous-versions/) ve [NVIDIA CUDA 12.8 sürücü gereksinimleridir](https://docs.nvidia.com/cuda/archive/12.8.0/cuda-toolkit-release-notes/index.html).

VS Code, yorumlayıcı seçimi istediğinde `.venv\Scripts\python.exe` dosyasını seçin. `.env.example` ortam değişkenleri için referanstır. Bu aşamada süreçler değişkenleri PowerShell ortamından okur.

## Web panelini açma

Proje kökünde tek yönetici için web kimlik bilgileri oluşturun. Betik parolayı iki kez gizli ister, scrypt hash ve rastgele oturum sırrı üretir. `--write-env` çıktıları Git dışında tutulan kök `.env` dosyasına ekler. Kullanılan diğer değerler korunur. Dolu web kimlik bilgileri varsa betik dosyayı değiştirmeden çıkar. [OWASP parola saklama rehberi](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

```powershell
.\.venv\Scripts\python.exe -m scripts.create_web_credentials --username panel-yoneticisi --write-env
.\scripts\start.ps1 -Demo -OpenBrowser
```

Panel adresi **http://127.0.0.1:8000**. Demo, `127.0.0.1:8001` üzerinde simülatör, deterministik test tespiti ve fake Telegram kullanır. Demo SQLite ve fotoğrafları her çalıştırma için `storage/web-demo/` içinde ayrı bir dizindedir. İlk olay için giriş yapıp **Sistemi kur** düğmesine basın. Simülatörden çalışan AI kareleri geldikçe arşivde bir demo olayı oluşur.

Durdurmak için başlatma terminalinde `Ctrl+C` kullanın veya ikinci PowerShell terminalinde şu komutu çalıştırın.

```powershell
.\scripts\stop.ps1
```

Durdurma isteği yalnızca başlatıcının o çalıştırma için oluşturduğu kimliğe gönderilir. Başlatıcı kendi Uvicorn servislerini kapatır. Port çakışmasında başlatıcı hata verir ve portu kullanan diğer sürece dokunmaz. PowerShell betiği çalıştırma politikanız tarafından engelleniyorsa Python giriş noktaları aynı işlemleri yapar.

```powershell
.\.venv\Scripts\python.exe -m scripts.web_runner --demo --open-browser
.\.venv\Scripts\python.exe -m scripts.web_runner --stop
```

Gerçek cihazla çalışmak için `.env` içinde `DEVICE_BASE_URL` ve `DEVICE_API_KEY` değerlerini ayarlayıp `.\scripts\start.ps1 -OpenBrowser` çalıştırın. `AI_ENABLED=true` ve `CAMERA_SOURCE=esp32` yalnızca gerçek AI döngüsünü çalıştırmak istediğinizde gerekir. Başlatıcı `.env` dosyasını okur ve önceden belirlenmiş işlem ortam değişkenlerine öncelik verir. Bu aşamada gerçek ESP32, buzzer ve Telegram teslimatı fiziksel doğrulama bekliyor.

### Panelde kullanılabilen işlemler

- **Genel bakış** cihazın güncel bağlantı, mod, ARM, alarm, kamera, AI ve Telegram yapılandırma durumunu gösterir. Fotoğraf düğmesi bir JPEG alır. Cihaz çevrimdışı olduğunda eski durumlar temizlenir ve ekranda duran önceki fotoğraf işaretlenir.
- **Cihaz kontrolü** Sistemi kur, Devre dışı bırak ve Alarmı sustur işlemlerini sunar. Panel komut sonucunu cihazdan okur. Zaman aşımında sonuç belirsiz olarak gösterilir ve cihaz durumu yeniden sorgulanır.
- **Olay geçmişi** İstanbul yerel tarih aralığı ve olay türüyle filtrelenir. Fotoğraflar oturum doğrulanan olay uç noktasından açılır.
- **Güvenlik bölgesi** Canvas üzerinde nokta ekleme, sürükleme, kaldırma, temizleme ve varsayılana dönmeyi destekler. Sunucu polygonu doğrular ve SQLite'a kaydeder.
- **Sistem ayarları** güven eşiği, ardışık kare, cooldown, hedef FPS ve saklama sınırlarını SQLite'a yazar. AI değişiklikleri güvenli kare sınırında uygulanır. Önceki kare dizisi ve teslim edilmemiş kararlar geçersiz kılınır. Başlamış cooldown sona erene kadar korunur.

Tarayıcı oturumları sunucu tarafında tutulur ve sekiz saat sonra sona erer. Başarılı giriş oturum kimliğini yeniler. Çıkış eski kimliği geçersiz kılar. Çerezler HttpOnly, SameSite=Lax ve HTTPS isteklerinde Secure kullanır. Giriş, çıkış ve değişiklik API’leri oturuma bağlı CSRF kontrolünden geçer. `/api/health` bağımsız sağlık denetimidir. [OWASP oturum rehberi](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html) · [OWASP CSRF rehberi](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html)

## Laptop kamerasıyla panel demosu

Mevcut web hesabınızla giriş yapın ve yerel `storage/models/yolo11n.pt` dosyasının hazır olduğunu doğrulayın. İlk kez giriş yapacaksanız yukarıdaki web kimlik bilgisi oluşturma komutunu kullanın. Kamera seçimi gerektiğinde aynı PowerShell oturumunda `$env:WEBCAM_INDEX = '1'` gibi bir değer ayarlayabilirsiniz. Varsayılan indeks 0'dır.

```powershell
.\scripts\start.ps1 -Demo -Webcam -OpenBrowser
```

Panel `http://127.0.0.1:8000` adresinde **Webcam Demo — Sanal ESP32** ibaresini gösterir. Tek OpenCV kamera kaynağından alınan kareler YOLO11n ile işlenir. `AI_DEVICE=auto` uygun olduğunda CUDA'yı, aksi durumda CPU'yu seçer. Fotoğraf Çek ve Güvenlik Bölgesi aynı son geçerli kareyi kullanır. Eski veya hatalı kare isteklerine hata döner. Confidence, polygon, ardışık kare ve cooldown kuralları aynıdır. Sanal ESP32 aynı süreçtedir ve 8001 portuna ihtiyaç duymaz. Heartbeat ve alarm bu simülatöre gider. Telegram test göndericisi kullanılır. Her çalışmanın SQLite ve olay fotoğrafları Git dışında `storage/web-demo/<oturum>/` altında saklanır.

1. Windows kamera izinlerini kontrol edin ve kamerayı kullanan diğer uygulamaları kapatın.
2. Giriş yapın. AI sağlıklı ve sanal cihaz `AI_ACTIVE` olduğunda **Fotoğraf Çek** ile laptop görüntüsünü doğrulayın.
3. **Güvenlik Bölgesi** sayfasında fotoğrafı yükleyin ve kişinin algılanan kutusunun alt-orta noktası içine düşecek bir bölge kaydedin.
4. **Sistemi kur** düğmesine basın. Bölge içinde birkaç kare boyunca kalın. Simülatör alarmını ve **Olay Geçmişi** altında işaretli fotoğrafı doğrulayın. **Devre dışı bırak** ile alarmı durdurun.
5. İkinci PowerShell terminalinde `.\scripts\stop.ps1` çalıştırın veya başlatma terminalinde `Ctrl+C` kullanın. Gerekirse Windows Kamera uygulamasını açarak kaynağın serbest kaldığını kontrol edin.

Kamera açılamazsa panelin fotoğraf isteği açıklamalı hata döndürür. Laptop kamerasıyla manuel panel akışı kullanıcı tarafından doğrulandı.

## Telegram bildirimli webcam demosu

Bot token'ını yalnız yerel `.env` dosyasındaki `TELEGRAM_BOT_TOKEN` alanına yazın. İlk kurulumda botla özel sohbet açıp `/start` gönderin. Aşağıdaki komut botu doğrular ve özel sohbet adaylarını listeler. Alıcıyı seçip açıkça onayladığınızda `TELEGRAM_CHAT_ID` ve `TELEGRAM_USER_ID` dosyaya eklenir. Dolu kimlik alanları korunur. Telegram `409` döndürürse mevcut webhook veya polling sürecini kontrol edin. Kurulum aracı webhook'u değiştirmez. [Telegram Bot API](https://core.telegram.org/bots/api#getupdates)

```powershell
.\.venv\Scripts\python.exe -m scripts.configure_telegram configure
```

Kurulum sonrası isteğe bağlı bağlantı testi, doğrulanan özel sohbete bir mesaj ve bir sentetik JPEG gönderir. Sonucu belirsiz istekler otomatik tekrarlanmaz. Telefon teslimatını sohbet ekranından doğrulayın.

```powershell
.\.venv\Scripts\python.exe -m scripts.configure_telegram test
```

Gerçek bildirimli webcam demosunda **işaretli webcam ihlal fotoğrafları Telegram'a aktarılır**. Yalnız bu aktarımı istediğinizde aşağıdaki seçeneği kullanın. Panel **Gerçek Telegram açık** ibaresini gösterir. Bildirim kişi sayısını, güven oranını ve olay zamanını içerir. **Fotoğraf Çek** yerel önizleme sağlar. Normal webcam demosu test göndericisini kullanır.

```powershell
.\scripts\start.ps1 -Demo -Webcam -RealTelegram -OpenBrowser
```

Manuel doğrulamada panelden fotoğraf çekip Telegram mesajı gelmediğini kontrol edin. Sonra sistemi kurun ve güvenlik bölgesinde bir ihlal oluşturun. Arşivdeki işaretli JPEG ile özel Telegram sohbetine gelen fotoğrafı karşılaştırın. `.\scripts\stop.ps1` ile durdurun. Panel kalıcı Telegram polling yapmaz.

ESP32 için Türkçe Telegram komutları, özel sohbet yetkilendirmesi ve STANDALONE PIR bildirimi native C++ testleriyle doğrulandı. Fiziksel kart üzerinde HTTPS, saat senkronizasyonu ve komut alımı donanım entegrasyonu sırasında doğrulanacak. [Firmware komutları ve fiziksel kabul testleri](firmware/README.md#telegram-komutları)

SC-005.5, firmware için Arduino Wi‑Fi, cihaz HTTP API’si, Telegram HTTPS, SNTP, NVS ve ARM UUID adaptörlerini ekler. Ağ görevleri yerel kontrol döngüsünden ayrıdır. `s3_compile` genel bir ESP32-S3 derleme hedefidir. KSTK-1351 kartıyla çalışma ve yükleme adımları fiziksel doğrulama bekliyor. [Firmware derleme ve ağ adaptörleri](firmware/README.md#esp32-s3-derleme-ve-ağ-adaptörleri)

## PC uygulamasını çalıştırma

PC uygulaması 8000 portunda ayrı çalışır. `GET /api/health` için cihaz anahtarı, çalışan bir simülatör veya yüklü bir YOLO modeli gerekmez.

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

İkinci bir PowerShell terminalinden isteği gönderin. Beklenen yanıt HTTP 200 ve `{"status":"ok","service":"securecam-ai"}` gövdesidir. İlk terminalde `Ctrl+C` ile servisi durdurabilirsiniz.

```powershell
Invoke-WebRequest -Uri http://127.0.0.1:8000/api/health -UseBasicParsing |
    Select-Object StatusCode, Content
```

## ESP32 simülatörünü çalıştırma

Ayrı PowerShell terminalinde bir yerel geliştirme anahtarı girin. Anahtar boşluk içermeyen, boş olmayan bir ASCII dizisi olmalıdır. Aynı anahtarı cihaz istemcisini çalıştıran terminalin `DEVICE_API_KEY` ortam değişkenine girin.

```powershell
$secureKey = Read-Host 'Gelistirme cihaz anahtari' -AsSecureString
$env:DEVICE_API_KEY = [System.Net.NetworkCredential]::new('', $secureKey).Password
.\.venv\Scripts\python.exe -m simulator.main
```

Başlatıcı, `127.0.0.1:8001` adresine tek Uvicorn süreciyle bağlanır. Simülatörü `Ctrl+C` ile durdurabilirsiniz.

| Değişken | Kullanım ve varsayılan |
| --- | --- |
| `DEVICE_API_KEY` | Simülatör ve cihaz istemcisi için ortak anahtar. Örnek dosyada boş. |
| `DEVICE_BASE_URL` | Cihaz istemcisi adresi. Varsayılan `http://127.0.0.1:8001`. |
| `HEARTBEAT_TIMEOUT` | Geçerli son heartbeat'ten sonra STANDALONE'a dönüş. Varsayılan 15 sn. |
| `SIM_ALARM_SECONDS` | Alarmın otomatik kapanma süresi. Varsayılan 5 sn. |
| `SIM_PIR_WARMUP_SECONDS` | Simülatör açılışından itibaren PIR ısınması. Varsayılan 10 sn. |
| `COOLDOWN_SECONDS` | İki bağımsız PIR alarmı arasındaki en kısa süre. Varsayılan 30 sn. |

### Cihaz API'si

Tüm cihaz ve simülatör kontrol uç noktaları `X-Device-Key` başlığını ister. Eksik veya yanlış anahtar HTTP 401 döndürür.

| İstek | Başarılı yanıt |
| --- | --- |
| `GET /health` | `ok`, `camera_ok` ve `uptime_ms`. |
| `GET /status` | `mode`, `armed`, `alarm_active`, `camera_ok`, `pir_state`, `uptime_ms` ve `arm_session_id`. |
| `GET /snapshot` | 640×480 JPEG, `Content-Type: image/jpeg` ve `Cache-Control: no-store`. Kamera kullanılamıyorsa HTTP 503. |
| `POST /heartbeat` | `{"ok":true}`. Süreyi yeniler ve AI_ACTIVE moduna geçer. |
| `POST /control` | `{"action":"ARM","event_id":null}` biçiminde istek alır ve güncel cihaz durumunu döndürür. |

`GET /status` ve `POST /control` yanıtlarındaki `arm_session_id`, pasifken `null`, kurulu durumdayken bir UUID'dir. DISARM'dan ARM'a geçiş yeni bir UUID oluşturur. Tekrarlı ARM, SILENCE ve heartbeat kaynaklı mod değişiklikleri mevcut oturumu korur. DISARM alarmı kapatır ve oturumu geçersiz kılar. Simülatör yeniden başladığında ilk ARM yeni bir UUID alır.

Yeni bir `TRIGGER_ALARM` isteği kırpılmış 1–128 karakterli bir `event_id` ve olay karesine ait `arm_session_id` taşır. Cihaz `armed=true`, `AI_ACTIVE` ve oturum eşleşmesini komutu uygularken denetler. Eksik ya da geçersiz kimlik HTTP 422, eski oturum HTTP 409 ve `code: arm_session_mismatch` döndürür. Son 1024 kabul edilen olay kimliği cihaz belleğinde tutulur. Geçerli oturumdaki tekrar güncel durumu döndürür ve alarm süresini uzatmaz. PIR, STANDALONE modunda yeni bir yükselen kenarla tetiklenir ve ısınma ile cooldown sürelerini uygular.

Gerçek ESP32 firmware'i bu oturum alanını durum ve kontrol yanıtlarına eklemeli, UUID'yi her yeni ARM oturumunda üretmeli ve alarm isteğinde oturum eşleşmesini cihaz tarafında denetlemelidir. PC, uyumsuz durum sözleşmesiyle cihazı AI_ACTIVE moduna geçirmek için heartbeat göndermez.

### Simülatör kontrolleri

- `PATCH /sim/state` ile `pir_state` (`false` veya `true`), `camera_fault` (`normal`, `unavailable` veya `invalid_jpeg`) ve `delay_seconds` (0–30 sn) ayarlanabilir. Alanlar isteğe bağlıdır.
- `POST /sim/reset` gecikmeyi sıfırlar, kamerayı normal moda döndürür ve PIR seviyesini düşürür. Kurulum ve alarm durumu olağan zaman kurallarına göre devam eder.
- Bağlantı kopmasını denemek için simülatörü durdurun. PC sağlık uç noktası ayrı çalışmaya devam eder.

```powershell
$headers = @{ 'X-Device-Key' = $env:DEVICE_API_KEY }
Invoke-RestMethod -Uri http://127.0.0.1:8001/sim/state -Method Patch `
    -Headers $headers -ContentType 'application/json' -Body '{"pir_state":true}'
```

PC tarafında `Esp32Client`, HTTPX üzerinden varsayılan 3 sn bağlantı ve 5 sn okuma zaman aşımı kullanır. Otomatik yeniden deneme yoktur. Bağlantı, zaman aşımı, anahtar reddi, HTTP hatası, geçersiz JPEG ve geçersiz JSON veya yanıt sözleşmesi ayrı hatalar olarak bildirilir. JPEG, Pillow ile açılıp çözümlenir. `FixtureCamera` aynı kamera kaynak arayüzünü fiziksel kamera olmadan sağlar.

## Yerel AI demosu

Varsayılan model ağırlığını Git dışında tutulan `storage/models/yolo11n.pt` yoluna indirin. Model yalnızca demo başlarken yüklenir. Dosya eksikse uygulama beklenen yolu bildirir. [Resmi YOLO11 model yayını](https://github.com/ultralytics/assets/releases/tag/v8.3.0)

```powershell
New-Item -ItemType Directory -Path storage/models -Force | Out-Null
curl.exe --fail --location --output storage/models/yolo11n.pt https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt
```

| Değişken | Varsayılan ve davranış |
| --- | --- |
| `YOLO_MODEL` | `yolo11n.pt`. Yalın dosya adları `storage/models/` altında aranır. |
| `AI_DEVICE` | `auto`. CUDA tensor işlemi çalışırsa `cuda:0`, aksi halde gerekçesiyle `cpu`. Açıkça istenen fakat kullanılamayan `cuda:0` hata verir. |
| `DETECTION_CONF` | `0.60`. İzinli sınıflar `person`, `cat` ve `dog`. |
| `CAPTURE_FPS` | `2`. Demo kareleri seri işler. Yavaş kareler kuyruk oluşturmaz. |
| `VIOLATION_REQUIRED_FRAMES` | `3`. Ardışık geçerli karelerde bölgede en az bir insan gerekir. |
| `COOLDOWN_SECONDS` | `30`. Bu süre boyunca kareler birikmez. Süre bitince yeni ardışık doğrulama başlar. |
| `WEBCAM_INDEX` | `0`. Açıkça seçilen `--source webcam` veya panelin `-Demo -Webcam` modu için kullanılır. |

Varsayılan normalize bölge `[[0.20,0.30],[0.80,0.30],[0.90,0.90],[0.10,0.90]]`. İnsan kutusunun alt-orta noktası bölge içinde veya sınırındaysa kare ihlal adayıdır. Kısmi kutu örtüşmesi yeterli değildir. Kedi ve köpek işaretlenebilir. Olay için bölgede insan gerekir. Ardışık kare sayısı kişi kimliği takibi yapmadan hesaplanır. Boş, bozuk veya inference hatası olan kareler sayacı sıfırlar.

```powershell
.\.venv\Scripts\python.exe -m scripts.ai_demo --source fixture --device auto --frames 3
.\.venv\Scripts\python.exe -m scripts.ai_demo --source image --image storage/ai-smoke/input/astronaut.png --device cpu --output storage/astronaut-marked.jpg
.\.venv\Scripts\python.exe -m scripts.ai_demo --source simulator --device auto --frames 3
.\.venv\Scripts\python.exe -m scripts.ai_demo --source webcam --device auto --frames 5
```

`image` kaynağı için test dosyanızı `storage/` altında tutun. `simulator` kaynağı, yukarıdaki simülatörü ve aynı `DEVICE_API_KEY` değerini gerektirir. Fiziksel ESP32 kullanılabildiğinde aynı HTTP istemcisi `DEVICE_BASE_URL` ile cihazı hedefleyebilir. `--output` son işaretli JPEG'i `storage/` altında yeni bir dosyaya yazar. Demo yerel ihlal kararı üretir. Fiziksel ESP32 ve webcam doğrulama durumu ilerleme kaydında yer alır.

## Backend çalışma döngüsü

SQLite için ayrı bir sunucu gerekmez. SQLAlchemy ilk etkin çalıştırmada tabloları `DATABASE_URL` ile belirtilen SQLite dosyasında oluşturur. Varsayılan dosya `storage/securecam.db`, olay fotoğrafları `storage/snapshots/` altındadır. Uygulama yeniden açıldığında mevcut kayıtlar okunur. Olay, fotoğraf ve ayar erişimi dahili servisler üzerinden kullanılır. PC HTTP uygulaması mevcut `GET /api/health` uç noktasını sunar.

AI varsayılan olarak kapalıdır. ESP32 üzerinden aktif çalışma için ayrı PowerShell terminalinden cihaz adresini ve anahtarını ayarlayın. Cihazın üretim kimlik bilgilerini ortam değişkenlerinde tutun.

```powershell
$env:AI_ENABLED = 'true'
$env:CAMERA_SOURCE = 'esp32'
$env:DEVICE_BASE_URL = 'http://127.0.0.1:8001'
$secureKey = Read-Host 'Cihaz anahtari' -AsSecureString
$env:DEVICE_API_KEY = [System.Net.NetworkCredential]::new('', $secureKey).Password
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

| Değişken | Varsayılan ve davranış |
| --- | --- |
| `AI_ENABLED` | `false`. Açıkken servis başına bir AI döngüsü çalışır. Aynı depolama dizini ikinci bir çalışma örneğine kilitlenir. |
| `CAMERA_SOURCE` | `esp32`. Normal runtime'da `fixture` ve `webcam` fiziksel cihaza heartbeat veya güvenlik olayı göndermez. Panel webcam'i için `-Demo -Webcam` özel simülatör oturumu açar. |
| `DATABASE_URL` | `sqlite:///./storage/securecam.db`. Dosya tabanlı SQLite. |
| `HEARTBEAT_INTERVAL` | 5 sn. Kare ve inference başarılı olduğunda ve süre dolduğunda gönderilir. |
| `AI_FRAME_MAX_AGE_SECONDS` | 5 sn. Güncellik, kare alım başlangıcından itibaren ölçülür. |
| `HEARTBEAT_TIMEOUT` | 15 sn. Gerçek geri dönüş zamanlayıcısını cihaz yürütür. PC ayarı heartbeat aralığının bu süreden kısa olduğunu doğrular. |
| `EVENT_RETENTION_DAYS` / `EVENT_MAX_COUNT` | 7 gün / 200 arşiv kaydı. |
| `EVENT_RECEIPT_RETENTION_DAYS` / `EVENT_RECEIPT_MAX_COUNT` | 30 gün / arşiv dışında kalan en yeni 10.000 tamamlanmış tekrar koruma kaydı. |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Her ikisi varsa PC, HTTPS üzerinden bildirim gönderebilir. Eksik yapılandırma `SKIPPED` olarak kaydedilir. |
| `TELEGRAM_USER_ID` | Gelecekteki cihaz komut yetkilendirmesi için ayrılmıştır. PC göndericisi hedef olarak chat ID kullanır. |

SQLite'ta kaydedilmiş AI ayarları ve polygon, sonraki çalıştırmada ortam varsayılanlarının yerine kullanılır.

Heartbeat, aynı HTTP istemcisinin aldığı güncel ve geçerli JPEG başarılı inference ürettiğinde gönderilir. Geçerli boş tespit sağlıklı bir karedir. Kamera veya inference hatasında yeni heartbeat kesilir. Sonraki geçerli kareyle gönderim yeniden başlayabilir. Kamera ve inference seri ilerler. Görüntü çözme, inference ve işaretleme FastAPI olay döngüsü dışında çalışır. Devam eden olay teslimatı ayrı bir görevde yürür. İkinci bir aday bu görevin tamamlanmasını bekler ve gönderimden önce yeniden güncellik ve cihaz durumu kontrolünden geçer.

Olay servisi armed, AI_ACTIVE ve ARM oturumunu doğrular ve SQLite işleminde olay UUID'sini ayırır. Oturum değişince PC önceki kare dizisini sıfırlar. Yeni ihlal üç yeni geçerli kare gerektirir ve başlamış cooldown uygulanmaya devam eder. İşaretli JPEG atomik olarak yazılır. SQLite'a yalnızca göreli yol kaydedilir. Alarm komutu ve Telegram gönderimi öncesinde cihaz durumu ve olayın özgün oturumu tekrar doğrulanır. Cihaz eski oturumu reddederse henüz gönderilmemiş bildirim atlanır. Telegram bildiriminde HTTP durumu ve Bot API `ok` değeri denetlenir. Zaman aşımında sonuç `UNKNOWN` olur. Yeniden başlatmada PENDING sonuçlar `UNKNOWN` olarak kaydedilir. Gönderilmiş veya sonucu belirsiz istekler için geri alma garantisi yoktur. [Telegram Bot API](https://core.telegram.org/bots/api#sendphoto)

Temizleme başlangıçta, olay işlendikten sonra ve dahili servis çağrısıyla yapılabilir. Yedi günden eski tamamlanmış olaylar ve sayı sınırını aşan en eski tamamlanmış olaylar fotoğraflarıyla silinir. Arşivdeki olaylara ve PENDING işlemlere ait receipt kayıtları korunur. Arşiv dışında receipt yaşı olayın UTC zamanından itibaren ölçülür. Yükseltmede eski receipt'ler için mevcut olay tarihi, olay artık yoksa yükseltme zamanı kullanılır. Süresi dolan veya sayı sınırı nedeniyle silinen eski UUID'ler için tekrar koruması sona erer. Tanılama logları ayrı tabloda son 500 kayıtla sınırlıdır.

### Yerel backend demosu

8001 boşken çalıştırın. Demo, kendi loopback simülatörünü ve rastgele geçici cihaz anahtarını oluşturur. SQLite ile HTTP işlemleri gerçek, bildirim fake ve alarm simülatör durumudur. Çıktılar `storage/backend-demo/` altında yeni bir dizine kaydedilir.

```powershell
.\.venv\Scripts\python.exe -m scripts.backend_demo --test-mode --frames 12 --show-fallback
.\.venv\Scripts\python.exe -m scripts.backend_demo --test-mode --frames 10 --image storage/ai-smoke/input/astronaut.png --device auto
```

İkinci komut izinli görüntüyü simülatörün JPEG kaynağı yapar ve gerçek YOLO11n kullanır. Fiziksel ESP32 ve gerçek Telegram teslimatı doğrulama bekliyor.

## Testler

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m pytest -v -s tests/test_live_device.py
.\.venv\Scripts\python.exe -m pytest -v -s tests/test_backend_integration.py
.\.venv\Scripts\python.exe -m pytest -v -s tests/test_web_integration.py
```

Tam test çalıştırması 8000 ve 8001 portlarının boş olmasını gerektirir. Canlı testler Uvicorn'u kendi başlatıp kapatır, heartbeat düşüşünü gerçek zamanla ölçer ve geçici SQLite dosyasını yeniden açarak olay ile fotoğrafın korunduğunu doğrular.

Visual Studio C++ x64 araçları kuruluysa donanımdan bağımsız C++ testlerini ve cihaz davranışı karşılaştırmasını proje kökünden çalıştırın.

```powershell
powershell.exe -NoProfile -File .\firmware\test-native.ps1
.\.venv\Scripts\python.exe -m firmware.test.compare_simulator .\firmware\.pio\build\native\program.exe
.\.venv\Scripts\python.exe -m firmware.test.validate_device_contract .\firmware\.pio\build\native\program.exe
```

SC-005.2 kapsamında C++ cihaz API işleyicileri, kamera tamponu sahipliği, PIR ve buzzer bağlantı noktaları ve süreli Wi-Fi yeniden deneme politikası native ortamda doğrulandı. Gerçek ESP32 profili, HTTP sunucusu ve fiziksel sürücüler kart doğrulamasını bekliyor.
