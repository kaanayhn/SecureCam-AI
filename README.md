# SecureCam AI

ESP32-S3 ve yapay zekâ destekli güvenlik kamerası prototipi. Aşama 1, yerel ESP32 simülatörünü ve PC uygulamasının cihaz istemcisini içerir. Simülatör, donanım gerektirmeyen sentetik bir JPEG ve PIR olayları üretir.

- [Teknik geliştirme rehberi](docs/SecureCam_AI_Gelistirme_Plani.md)
- [İlerleme ve test sonuçları](docs/PROGRESS.md)

## Windows kurulumu

VS Code'da proje klasörünü açın ve aşağıdaki komutları kök dizindeki PowerShell terminalinde çalıştırın. Tercih edilen sürüm Python 3.11'dir.

```powershell
py -3.11 -m venv .venv
```

`py` Python 3.11'i bulamazsa, kurulu yorumlayıcıyı tam yoluyla çağırın. Aşağıdaki yol kullanıcıya özel standart Windows kurulumuna aittir.

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
```

Paketleri proje sanal ortamına yükleyin. Aşağıdaki komutlar ortamı etkinleştirmeden çalışır.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

VS Code, yorumlayıcı seçimi istediğinde `.venv\Scripts\python.exe` dosyasını seçin. `.env.example` ortam değişkenleri için referanstır. Bu aşamada süreçler değişkenleri PowerShell ortamından okur.

## PC uygulamasını çalıştırma

PC uygulaması 8000 portunda ayrı çalışır. `GET /api/health` için cihaz anahtarı veya çalışan bir simülatör gerekmez.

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
| `GET /status` | `mode`, `armed`, `alarm_active`, `camera_ok`, `pir_state` ve `uptime_ms`. |
| `GET /snapshot` | 640×480 JPEG, `Content-Type: image/jpeg` ve `Cache-Control: no-store`. Kamera kullanılamıyorsa HTTP 503. |
| `POST /heartbeat` | `{"ok":true}`. Süreyi yeniler ve AI_ACTIVE moduna geçer. |
| `POST /control` | `{"action":"ARM","event_id":null}` biçiminde istek alır ve güncel cihaz durumunu döndürür. |

`DISARM` sistemi pasifleştirir ve alarmı kapatır. `SILENCE` yalnızca alarmı kapatır. `TRIGGER_ALARM` için sistem kurulu ve AI_ACTIVE olmalı, ayrıca kırpılmış 1–128 karakterli bir `event_id` gönderilmelidir. Geçersiz gövde HTTP 422, yeni bir alarm komutu mevcut durumda uygulanamıyorsa HTTP 409 döndürür. Son 1024 kabul edilen olay kimliği bellekte tutulur. Tekrarlar güncel durumu döndürür ve alarm süresini değiştirmez. Mod geçişlerinde armed durumu korunur. PIR, yalnızca STANDALONE modunda yeni bir yükselen kenarla tetiklenir ve ısınma ile cooldown sürelerini uygular.

### Simülatör kontrolleri

- `PATCH /sim/state` ile `pir_state` (`false` veya `true`), `camera_fault` (`normal`, `unavailable` veya `invalid_jpeg`) ve `delay_seconds` (0–30 sn) ayarlanabilir. Alanlar isteğe bağlıdır.
- `POST /sim/reset` gecikmeyi sıfırlar, kamerayı normal moda döndürür ve PIR seviyesini düşürür. Kurulum ve alarm durumu olağan zaman kurallarına göre devam eder.
- Bağlantı kopmasını denemek için simülatörü durdurun. PC sağlık uç noktası ayrı çalışmaya devam eder.

```powershell
$headers = @{ 'X-Device-Key' = $env:DEVICE_API_KEY }
Invoke-RestMethod -Uri http://127.0.0.1:8001/sim/state -Method Patch `
    -Headers $headers -ContentType 'application/json' -Body '{"pir_state":true}'
```

PC tarafında `Esp32Client`, HTTPX üzerinden varsayılan 3 sn bağlantı ve 5 sn okuma zaman aşımı kullanır. Otomatik yeniden deneme yoktur. Bağlantı, zaman aşımı, anahtar reddi, HTTP hatası, geçersiz JPEG ve geçersiz JSON veya yanıt sözleşmesi ayrı hatalar olarak bildirilir. JPEG, Pillow ile açılıp çözümlenir. `FixtureCamera` aynı kamera kaynak arayüzünü fiziksel kamera olmadan sağlar. Webcam donanım entegrasyonu Aşama 2 kapsamındadır.

## Testler

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m pytest -v -s tests/test_live_device.py
```

Tam test çalıştırması 8000 ve 8001 portlarının boş olmasını gerektirir. Canlı test iki Uvicorn sunucusunu kendi başlatıp kapatır, heartbeat düşüşünü gerçek zamanla ölçer ve simülatör durduğunda istemcinin bağlantı hatasını doğrular.
