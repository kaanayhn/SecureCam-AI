# SecureCam AI

SecureCam AI, ESP32-S3 kamera ile bilgisayarda çalışan YOLO11n modelini birleştiren bir akıllı güvenlik kamerası prototipidir. Bir üniversite mikroişlemciler dersi için geliştirilen proje, görüntü almayı ve yerel cihaz kontrolünü ESP32'ye, insan tespiti ve olay arşivini bilgisayara bırakır.

## Projenin amacı

Programlanabilir bir güvenlik bölgesinde insan varlığını tespit etmek, doğrulanmış ihlali fiziksel sesli uyarıya dönüştürmek ve olayın işaretli fotoğrafını web paneli ile Telegram üzerinden kullanıcıya ulaştırmak.

## Temel özellikler

- OV3660 ile Wi-Fi üzerinden 640×480 JPEG görüntüsü.
- YOLO11n ile insan tespiti, düzenlenebilir poligon bölgesi ve ardışık kare doğrulaması.
- FastAPI web panelinde kamera fotoğrafı, cihaz durumu, ARM/DISARM, alarm susturma ve olay geçmişi.
- SQLite olay arşivi ve yerelde saklanan işaretli fotoğraflar.
- Yetkili özel Telegram sohbetinde çift yönlü cihaz kontrolü, ham kamera fotoğrafı ve işaretli AI olay bildirimi.
- ESP32 üzerinde beş saniyelik PWM sesli alarm.

## Sistem mimarisi

```mermaid
flowchart LR
    Camera[OV3660 kamera] --> ESP[ESP32-S3 firmware]
    ESP -->|JPEG ve durum| PC[FastAPI ve YOLO11n]
    PC -->|Heartbeat ve doğrulanmış alarm| ESP
    PC --> Archive[SQLite ve olay fotoğrafları]
    PC <--> Web[Yerel web paneli]
    ESP --> Buzzer[PWM buzzer]
    ESP <-->|Komutlar ve ham fotoğraf| Telegram[Özel Telegram sohbeti]
    PC -->|İşaretli olay fotoğrafı| Telegram
```

ESP32'nin yerel HTTP API'si `X-Device-Key` doğrulaması kullanır. Alarm komutları geçerli ARM oturumuna bağlanır. Web paneli oturum doğrulaması kullanır ve varsayılan olarak yalnızca bilgisayarın loopback adresini dinler. [Cihaz API sözleşmesi](docs/DEVICE_API.md)

| Çalışma modu | Davranış |
| --- | --- |
| **AI_ACTIVE** | Bilgisayardan heartbeat gelir. Sistem kuruluysa güvenlik bölgesindeki insan varsayılan olarak üç ardışık karede doğrulandıktan sonra cihaz alarmı, SQLite kaydı ve yapılandırılmış Telegram bildirimi üretilir. |
| **STANDALONE** | Geçerli heartbeat yaklaşık 15 saniye boyunca gelmezse kart bağımsız moda geçer. Wi-Fi ve internet erişimi varsa Telegram durum, ham fotoğraf ve uzaktan kontrol komutları çalışır. Bu sürümde PIR kapalıdır ve otomatik hareket algılama yoktur. |

## Teknolojiler

| Katman | Teknolojiler |
| --- | --- |
| Firmware | C++17, PlatformIO, Arduino-ESP32, ESP-IDF |
| AI ve görüntü | Python 3.11, Ultralytics YOLO11n, PyTorch CUDA, OpenCV |
| Backend ve web | FastAPI, Uvicorn, SQLite, Jinja2, HTML/CSS ve JavaScript |
| Bildirim ve kontrol | Telegram Bot API, Wi-Fi STA, yerel HTTP cihaz API'si |

## Donanım ve bağlantılar

Test düzeneğinde ESP32-S3 N16R8 (16 MiB Flash, 8 MiB PSRAM), OV3660 kamera, MH-FMD buzzer modülü ve USB güç kaynağı kullanıldı. AI, NVIDIA GeForce RTX 4060 Laptop GPU üzerinde doğrulandı.

| ESP32-S3 bağlantısı | Çevre birimi | İşlev |
| --- | --- | --- |
| Kart üzerindeki kamera FPC soketi | OV3660 | Kamera bağlantısı. Kart üzerindeki GPIO eşlemesi pin belgesinde. |
| 3V3 | Buzzer VCC | Testte kullanılan 3,3 V besleme |
| GND | Buzzer GND | Ortak toprak |
| GPIO14 | Buzzer I/O | Düşük seviyeli tetik, 2 kHz PWM, %50 görev döngüsü. Alarm dışında HIGH. |

Bu tablo fiziksel olarak sınanan kurulumu kaydeder. Buzzer gerilimi, akımı ve PWM dalga şekli ölçülmedi. Kamera eşlemesi işlevsel testte çalıştı, bağımsız PCB şemasıyla doğrulanmadı. [Pin haritası](docs/PINOUT.md) · [Donanım test kaydı](docs/HARDWARE_TEST_PLAN.md#sc-009-final-sistem-doğrulaması)

## Proje klasör yapısı

| Yol | İçerik |
| --- | --- |
| `app/` | FastAPI, kamera istemcisi, tespit, güvenlik politikası ve olay arşivi |
| `firmware/` | ESP32 firmware'i, PlatformIO profilleri ve native C++ testleri |
| `simulator/` | Donanım gerektirmeyen cihaz simülatörü |
| `templates/`, `static/` | Web paneli |
| `scripts/`, `tests/` | Başlatma, kurulum, tanılama ve Python testleri |
| `docs/` | Mimari, API, pin eşlemesi ve doğrulama kayıtları |

## Kurulum ve çalıştırma

### Windows ve CUDA ortamı

Python 3.11 ve uyumlu NVIDIA sürücüsünü hazırlayın. Aşağıdaki komutları proje kökündeki PowerShell terminalinde çalıştırın.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cu128 torch==2.10.0+cu128 torchvision==0.25.0+cu128
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
New-Item -ItemType Directory -Force storage/models | Out-Null
curl.exe --fail --location --output storage/models/yolo11n.pt https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt
```

### ESP32 firmware'i

`firmware/include/secrets.example.h` dosyasını `firmware/include/secrets.h` olarak kopyalayın. Wi-Fi bilgilerini, cihaz anahtarını ve Telegram kullanılacaksa yetkili özel sohbet bilgilerini yerel kopyaya girin. Kart ve profil uyumunu [firmware kılavuzundan](firmware/README.md) doğrulayın. Telegram ve buzzer içeren üretim imajını derlemek için PlatformIO terminalinde çalıştırın:

```powershell
pio run -d firmware -e s3_production_telegram
```

Üretim firmware'i başlatıldığında güncel DHCP adresi USB seri çıktısındaki `SECURECAM station_ipv4=` satırında görünür. Bilgisayar ile kart aynı güvenilir yerel ağda olmalıdır.

### Web paneli

Kök dizindeki `.env.example` dosyasını `.env` olarak kopyalayın. Gerçek cihaz için `DEVICE_BASE_URL` değerini `http://<esp32-ip>` olarak ayarlayın. `DEVICE_API_KEY` firmware ile aynı olmalıdır. `AI_ENABLED=true`, `CAMERA_SOURCE=esp32` ve CUDA için `AI_DEVICE=cuda:0` ayarlayın. Olay fotoğrafı bildirimi için yerel Telegram alanlarını doldurun. Gerçek yapılandırma ve firmware imajları Git dışında kalır.

```powershell
.\.venv\Scripts\python.exe -m scripts.create_web_credentials --username panel-yoneticisi --write-env
.\scripts\start.ps1 -OpenBrowser
```

Web hesabını ilk kurulumda oluşturun. Panel [127.0.0.1:8000](http://127.0.0.1:8000) adresindedir. **Güvenlik Bölgesi** sayfasında poligonu kaydedin, **Sistemi kur** ile sistemi etkinleştirin ve kayıtları **Olay Geçmişi** sayfasından inceleyin. Durdurmak için önce sistemi devre dışı bırakın, ardından `.\scripts\stop.ps1` çalıştırın. Donanımsız deneme için başlatıcıyı `-Demo -OpenBrowser` ile çalıştırabilirsiniz.

## Telegram komutları

Komutları firmware'de tanımlanan yetkili kullanıcı ve özel sohbet üzerinden gönderin.

| Komut | İşlev |
| --- | --- |
| `/start`, `/yardim` | Karşılama ve yardım |
| `/durum` | Cihaz modu ve alarm durumu |
| `/foto` | Kameradan ham fotoğraf |
| `/alarm_ac` | Sistemi kur |
| `/alarm_kapat` | Sistemi devre dışı bırak |
| `/sustur` | Aktif alarmı susturmayı iste |

## Test sonuçları

| Ölçüm | Sonuç |
| --- | --- |
| Python otomatik testleri | 262 başarılı |
| Native C++ otomatik testleri | 91 başarılı |
| **Toplam otomatik test** | **353 başarılı** |
| 120 saniyelik fiziksel ölçüm | 224 işlenen JPEG, **1,867 FPS** |
| HTTP istekleri | **340/340** başarılı |
| Heartbeat | **23/23** başarılı, en uzun aralık 5,67 saniye |
| Kamera çözünürlüğü | **640×480** JPEG |
| Fiziksel sesli alarm | Yaklaşık **5 saniye** ve kendiliğinden durma |

```powershell
.\.venv\Scripts\python.exe -m pytest -q
powershell -NoProfile -ExecutionPolicy Bypass -File firmware/test-native.ps1
```

Native Windows testleri için [derleyici ve PlatformIO ön koşulları](firmware/README.md#windows-testleri) ile ölçümlerin ayrıntıları için [final donanım kaydı](docs/HARDWARE_TEST_PLAN.md#sc-009-final-sistem-doğrulaması) kullanılabilir.

## Bilinen sınırlamalar

- **PIR entegrasyonu kapsam dışı.** Fiziksel pin ve elektriksel uyumluluk doğrulanamadı. STANDALONE modunda otomatik hareket algılama yoktur.
- **2 FPS hedefi karşılanmadı.** Final sonucu 1,867 FPS.
- **Telegram sorgu sürekliliği sınırlı.** Final ölçümünde 26 sorgunun 13'ü hata verdi. Fotoğraf teslimatı ve uzaktan kontrol ayrıca fiziksel olarak doğrulandı.
- Final ölçümündeki heartbeat aralığı 15 saniyenin altında kaldı. Önceki ağ testinde 15 saniye sınırı aşıldı.
- `/alarm_kapat` fiziksel sesi erken kesti. `/sustur` komutunun fiziksel sesi doğal süresinden önce kestiği final denemesinde doğrulanamadı.
- Gerçek ihlal geçici test poligonuyla doğrulandı. Ayaklar kadraja girmediğinden varsayılan bölge için aynı fiziksel doğrulama yapılamadı.

[Fiziksel doğrulama ve proje kapanışı](docs/PROGRESS.md) · [Teknik geliştirme planı](docs/SecureCam_AI_Gelistirme_Plani.md)
