# SecureCam AI firmware çekirdeği

Firmware, Windows üzerinde `native` ortamında test edilir. `s3_compile` genel ESP32-S3 için yalnız derleme ortamıdır. Kesin kart profili ve GPIO kontrolleri [pin ve donanım belgesinde](../docs/PINOUT.md), fiziksel adımlar [test planında](../docs/HARDWARE_TEST_PLAN.md) yer alır.

```text
firmware/
  platformio.ini
  test-native.ps1
  include/core/              Saat, cihaz durumu, alarm, PIR, olay geçmişi
  include/integration/       Cihaz API'si, kamera, PIR/buzzer, Wi-Fi, Telegram
  include/esp32/network.h    Fiziksel sürücü sahibinin ağ entegrasyon arayüzü
  include/secrets.example.h  Boş örnek alanlar
  src/core/                  Cihaz komutları, olay doğrulaması ve FIFO
  src/integration/           API, kamera sahipliği, cihaz giriş/çıkışı ve Telegram komutları
  src/esp32/                 Arduino ağ adaptörleri ve yalnız derleme giriş noktası
  test/test_core/            Çekirdek ve entegrasyon C++ testleri
  test/test_custom_runner.py PlatformIO test adaptörü
  test/compare_simulator.py  C++ ve Python simülatör karşılaştırması
  test/validate_device_contract.py C++ yanıtlarında Pydantic ve JPEG doğrulaması
```

## Windows testleri

Proje kökünden, önce sabitlenmiş native JSON bağımlılığını PlatformIO ile kurun. Visual Studio C++ x64 ve Windows SDK kuruluysa PowerShell betiği `/W4 /WX` ile derler. Çıktılar `firmware/.pio/build/native/` altında kalır.

```powershell
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
& $pio pkg install -d firmware -e native
powershell.exe -NoProfile -File .\firmware\test-native.ps1
.\.venv\Scripts\python.exe -m firmware.test.compare_simulator .\firmware\.pio\build\native\program.exe
.\.venv\Scripts\python.exe -m firmware.test.validate_device_contract .\firmware\.pio\build\native\program.exe
```

Mevcut VS Code PlatformIO Core ile aynı testleri çalıştırmak için aşağıdaki komutları kullanın. İlk çalıştırma `platformio/native` 1.2.1 paketine erişim gerektirir. Windows test adaptörü mevcut MSVC x64 derleyicisini kullanır. Örnek PowerShell değişkenleri yalnız o terminali etkiler ve PlatformIO paket önbelleğini Git dışında tutar. [PlatformIO Native](https://docs.platformio.org/en/latest/platforms/native.html)

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$env:PLATFORMIO_CORE_DIR = Join-Path (Get-Location) 'firmware\.pio\core'
& "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe" test -d firmware -e native -v
```

## Donanım adaptörünün sınırları

- `DeviceIo`, `DeviceState` erişimini kısa bir kilitle sıralar ve zamanı kilit içinden, aynı 32 bit sayaçtan okur. Yerel döngü `poll()` ile düzenli çalışır. Saat, taşmayı 64 bit `uptime_ms` değerine ekler. İki saat örneği arasındaki aralık bir sayaç turundan kısa olmalıdır.
- Adaptör `PirInput::high()` ve `BuzzerOutput::set_active()` işlemlerini kısa ve bloklamayan sürücü çağrılarıyla bağlar. `DeviceIo` buzzeri açılışta kapatır ve alarm değiştiğinde çıkışı günceller. `poll()` yeni bir PIR alarmı başladığında `true` döndürür. Kamera, ağ, fotoğraf veya bildirim işi yerel döngünün dışında yürütülür. UUID üreticisi de durum kilidi altında kısa sürede sonuçlanmalıdır.
- Başlangıç `STANDALONE`, disarmed, alarm kapalı ve kamera sağlığı `false`. Geçerli heartbeat ile `AI_ACTIVE`, son heartbeat'ten 15.000 ms sonra `STANDALONE`. Alarm 5.000 ms. PIR ısınması 10.000 ms, tetikler arasında 30.000 ms. Yalnız kurulu `STANDALONE` modunda taze PIR yükselen kenarı alarm başlatır.
- UUID üreticisi adaptörden gelir ve yeniden başlatmalar arasında da yeni UUID üretmekle yükümlüdür. Üretim başarısızsa çekirdek kurma işlemini reddeder. Test üreticisi tekrarlanabilir test verisi üretir. Gerçek ESP32 rastgelelik kaynağı donanım entegrasyonunda bağlanacaktır.
- Her olay için en fazla 512 UTF-8 baytı, 16 UUID baytı ve iki baytlık uzunluk tutulur. 32 kayıt ve dört baytlık FIFO durumunun MSVC x64 ölçümü **16.964 bayt**. Aynı düzende 1.024 kayıt **542.724 bayt** tutardı. ESP32 için bunlar bellek tahminidir. Bu nedenle çekirdek tam ID karşılaştırmasını koruyup 32 kayıt kullanır. Geçmiş cihaz ömrü boyunca kalıcı bir arşiv sağlamaz. Donanım adaptörü çekirdeği görev yığını dışında saklamalı ve gerçek kartta RAM bütçesini yeniden ölçmelidir.

`DeviceApi` mevcut çekirdek kararlarını, `X-Device-Key` kontrolünü, JSON yanıtlarını ve snapshot erişimini birleştirir. HTTP başlıkları, yol ve yöntem seçimi ile gelen JSON'un gerçek sunucuda ayrıştırılması sonraki adaptörün sorumluluğundadır. [Cihaz API sözleşmesi](../docs/DEVICE_API.md)

`CameraSource`, sürücüden ödünç alınan tekil JPEG'i ve tampon iade işlevini sağlar. `CameraSnapshots` aynı anda bir çekime veya elde tutulan tampona izin verir. `JpegLease` başarılı gönderim, hata veya bağlantı kopması sonrasında tampondan vazgeçildiğinde kaynağa iade eder. Kamera sağlığı gerçek sürücü tarafından `DeviceIo::set_camera_ok()` ile bildirilir. Sürücü kapatılmadan önce devam eden çekimler ve bekleyen lease'ler tamamlanır. Bu aşamada kamera arayüzüyle yalnız native fake çalıştırıldı.

`WifiReconnect`, ilk bağlantı denemesini bağlantı yokken hemen ister ve denemeler arasında en az 5.000 ms bırakır. `Connecting` ve `Connected` durumlarında yeni deneme başlatmaz. Wi-Fi adaptörü, süresi dolan girişimi `Disconnected` olarak bildirir ve denemeyi yerel döngüyü bekletmeden yürütür. Ağ durumunun değişmesi cihazın ARM veya buzzer durumunu doğrudan değiştirmez.

Üretim adayı `WIFI_SSID`, `WIFI_PASSWORD` ve `DEVICE_API_KEY` değerlerini Git dışında tutulan `firmware/include/secrets.h` dosyasından alır. Boş örnek alanlar `include/secrets.example.h` dosyasındadır. Gerçek kimlik bilgileri loglara veya kaynak denetimine eklenmez.

## Telegram komutları

| Komut | Davranış |
| --- | --- |
| `/start`, `/yardim` | Türkçe karşılama ve komut listesi. |
| `/durum` | Çekirdekten çalışma modu, kurulum, alarm, kamera ve PIR durumu. `AI_ACTIVE`, cihazın modudur. |
| `/alarm_ac` | ARM. Tekrarlandığında mevcut oturum korunur. Buzzer yalnız geçerli alarm koşuluyla çalışır. |
| `/alarm_kapat` | DISARM. Aktif alarm kapanır ve ARM oturumu geçersiz olur. |
| `/sustur` | SILENCE. Alarm kapanır, ARM oturumu korunur. |
| `/foto` | Kameradan tekil ham JPEG. Kamera meşgulse veya kullanılamıyorsa hata mesajı. |

Komutlar yalnız özgün özel sohbet mesajı, eşleşen `TELEGRAM_CHAT_ID` ve eşleşen `TELEGRAM_USER_ID` ile kabul edilir. Grup, kanal, eksik veya eşleşmeyen kimlik için yanıt ve cihaz işlemi üretilmez. Kimlik alanları işaretli 64 bit tam sayıdır. Bilinmeyen komut yetkili sohbete yardım döndürür. `/start` isteğe bağlı veri alabilir. Diğer komutlar bağımsız, ek argümansız gönderilir. [Telegram sohbet ve kullanıcı şemaları](https://core.telegram.org/bots/api#chat)

### Saat ve update cursor

- Açılışta veya saat güveni kaybolduğunda, ilk güvenilir saniye komut kabul sınırı olarak alınır. O saniye ve öncesi, gelecek tarih ve 60 saniyeden eski komutlar uygulanmaz. Geçerli saat olmadan ağ çağrısı yapılmaz. Ağ isteği sırasında saat yeniden denetlenir.
- `get_updates` tek güncelleme alır. İşlenen geçerli update ID için sonraki offset `update_id + 1` olur. Yetkisiz veya eski kayıt da tüketilir. Yanıt gönderimi hata verse bile aynı update tekrar cihaz işlemi üretmez. Offset'in altında kalan update atlanır. Polling hatasında yeni işlem onaylanmaz.
- `TelegramCheckpoint`, sonraki offset ile son işlenen güncellemenin güvenilir zamanını taşır ve başlangıçta geri yüklenebilir. Altı gün güncelleme alınmadığında cursor sıfırlanır. Böylece uzun duraklama sonrası değişen Telegram ID dizisine uyum sağlanır. ESP32 adaptörü checkpoint'i kartın kalıcı belleğinde botla ilişkilendirerek kaydetmeli, geri yüklemeyi ve güç kesintilerini test etmelidir. Kayıt, cihaz eylemi ve ağ teslimatı ayrı işlemlerdir. [Telegram update ve offset sözleşmesi](https://core.telegram.org/bots/api#getupdates)

### Ağ görevini bağlama

`TelegramCommands::poll_device()` yerel PIR ve buzzer döngüsünde çalışır. `poll_once()`, `send_pending_pir_alert()` ve checkpoint okuma ayrı, tek bir ağ görevinin sorumluluğudur. Kamera ve ağ çağrıları sırasında cihaz durumu ve PIR bildirim kuyruğu kilitleri tutulmaz. Kamera lease'i, tek fotoğraf gönderimi bitene veya başarısız olana kadar yaşar.

Kurulu `STANDALONE` modunda geçerli PIR alarmı tek bekleyen iş yuvasına ham fotoğraf talebi bırakır. `AI_ACTIVE` modundaki PIR örnekleri iş oluşturmaz. Ağ görevi 10 saniyeden eski işleri ve artık aynı ARM oturumunda veya modda bulunmayan işleri düşürür. Kamera veya ağ hatasında iş yeniden denenmez. Yerel alarm kendi zamanlayıcısıyla devam eder. İşleyicinin sonucunu tanılamada kullanın ve yalnız API onayıyla sonuçlanan fotoğrafı gönderilmiş sayın.

Arduino adaptörü fiziksel sürücülerin bağlanmasını bekler. `TELEGRAM_CHAT_ID`, `TELEGRAM_USER_ID` ve bot token'ı güvenli yerel firmware yapılandırmasından alınır. Adaptör HTTP 200 ve Telegram `ok: true` yanıtını doğrular. Gönderimde pozitif mesaj ID'si gerekir. `getUpdates` çağrısı `limit=1` ile sınırlıdır. Özgün `message` alanları ayrıştırılır. Diğer update türleri komut üretmez. [Telegram Bot API](https://core.telegram.org/bots/api#making-requests)

Fiziksel kabulde doğru ve yanlış özel kullanıcıyla komutları, grup reddini, saat senkronizasyonu öncesi ve yeniden başlatma sonrası eski komutları, arşivlenmiş cursor ile yeniden bağlantıyı ve arızalı TLS zincirinin reddini doğrulayın. PC açıkken AI bildirimi ile ESP32 ham fotoğrafını, PC kapalıyken PIR bildirimini, internet kesikken yerel buzzer süresini ve fotoğraf gönderimi sırasında kamera tamponunun iadesini ayrı ayrı ölçün. [Fiziksel test planı](../docs/HARDWARE_TEST_PLAN.md)

## ESP32-S3 derleme ve ağ adaptörleri

```powershell
$pio = "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe"
$env:PLATFORMIO_BUILD_DIR = Join-Path (Get-Location) 'firmware\.pio\build-s3'
& $pio run -d firmware -e s3_compile
Remove-Item Env:\PLATFORMIO_BUILD_DIR
```

`s3_compile`, PlatformIO espressif32 9.0.0 paketindeki `esp32-s3-devkitc-1` hedefini ve Arduino framework'ünü kullanır. Gösterilen boyutlar bu genel kart ve bölüm düzenine aittir. Derleme giriş noktası fiziksel sürücü bağlamaz ve ağ başlatmaz. İndirilen ilk bağımlılık `johboh/nlohmann-json@3.12.0` paketidir. Yerel HTTP ve Telegram yanıtlarının strict JSON ayrıştırmasını aynı kitaplık paylaşır. [nlohmann/json paket bilgisi](https://json.nlohmann.me/integration/package_managers/)

Arduino 4.0.0 ve ESP-IDF 6.1.1 ile doğrulanan genel hedefte PlatformIO 47.984 bayt statik RAM ve 1.197.480 bayt uygulama alanı raporladı. Bu ölçümde çalışma zamanı görev yığınları, dinamik TLS/JSON belleği ve gerçek kamera tamponları bulunmaz.

- **Wi‑Fi ve görevler.** `start_network` gerçek sürücü sahibi tarafından bir kez çağrılır. Boş Wi‑Fi yapılandırması açılışı reddeder. Bir ağ görevi istasyon yeniden bağlantısı, SNTP, Telegram ve NVS işlemlerini yürütür. Yeniden bağlantı denemeleri en az 5 saniye aralıklıdır. HTTP sunucusu kendi SDK görevinde çalışır. Yerel sürücü `poll_local` çağrısını düzenli yapar. PIR, heartbeat ve buzzer süresi monotonic sayaçla ilerler. Ağ ve kamera çağrıları sırasında cihaz durumu kilidi tutulmaz.
- **Cihaz HTTP API’si.** `esp_http_server` istasyon arayüzüne bağlanır. Mevcut beş uç nokta ve anahtar kontrolü kullanılır. Anahtar gövde okunmadan doğrulanır. `POST /control` en fazla 4.096 bayt kabul eder. Boş, bozuk, bilinmeyen alanlı ve yanlış türde JSON `422`, büyük gövde `413` döndürür. Gönderim tamamlanana veya soket hatasına kadar JPEG lease'i tutulur. Snapshot `image/jpeg`, `no-store` ve kamera arızasında `503` eşlemesini korur. Bu API'yi güvenilir yerel ağla sınırlayın. [ESP-IDF HTTP sunucusunda arayüze bağlama](https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-reference/protocols/esp_http_server.html#interface-binding)
- **Telegram HTTPS ve saat.** Transport yalnız `api.telegram.org:443` ile ve SDK'nın X.509 sertifika paketi etkin olduğunda çalışır. Yönlendirme kapalı, bağlantı 3 sn, sonraki I/O 2,5 sn ve işlem denetimi 12 sn. Yanıt 32 KiB ile sınırlıdır. JPEG en fazla 4 MiB olarak parça parça ağ yazımına verilir. HTTP veya API hatası yeniden gönderim başlatmaz. SNTP bildirimi alınana, saat makul ve monotonic süreyle tutarlı olana kadar TLS ve komut işlemleri kapalıdır. Yerel güvenlik döngüsü bu bekleyişten bağımsızdır. [ESP-IDF HTTPS doğrulaması](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/protocols/esp_http_client.html) · [ESP32-S3 sistem saati](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/system_time.html)
- **NVS ve ARM oturumu.** NVS sürümlü tek blob içinde bot kimliği, sonraki offset ve son işlem zamanını tutar. Okuma hatası Telegram işleyicisini açmaz. Değişiklik olduğunda 30 saniyelik yazma aralığı uygulanır. Yazma hatası oluştuğunda yeni offset bellekte kalır ve sonraki uygun aralıkta yeniden kaydedilebilir. Ani kapanışta eski offset geri okunabilir ve onaylanmamış update yeniden teslim edilebilir. İlk güvenilir saniye ve 60 saniye sınırları yeniden uygulanır. UUID üreticisi etkin Wi‑Fi istasyonundan sonra `esp_fill_random` kullanır ve UUID v4 sürüm/varyant bitlerini denetler. Fiziksel entropy ve NVS kalıcılığı kartta doğrulanacak. [ESP32-S3 rastgelelik kaynağı](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/system/random.html)

### SC-007.2 üretim adayı

```powershell
& "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe" run -d firmware -e s3_production
```

`s3_production` ortamı 16 MiB Flash, 8 MiB Octal PSRAM için `qio_opi`, her uygulama bankasına 6,25 MiB ayıran `default_16MB.csv` ve 115200 baud USB-Serial/JTAG kullanır. Aday, geçerli yerel ağ yapılandırması yoksa ağ ve kamera başlatmaz. Wi-Fi STA adresi DHCP ile alınır ve USB seri çıktısında bildirilir.

OV3660 sürücüsü işlevsel olarak doğrulanan kamera pinlerini, 20 MHz XCLK, VGA JPEG, kalite 12 ve tek PSRAM tamponunu kullanır. Varsayılan yön `Native`. Yalnız yönü ters olan montajda, adayın diğer derleme bayraklarına `-DSECURECAM_CAMERA_ROTATE_180=1` eklenerek sensörde yatay ayna ve dikey çevirme birlikte terslenir. Ana Python/YOLO ayarları korunur.

HTTP ve kamera sahipliği mevcut `DeviceApi`, `CameraSnapshots` ve `JpegLease` üzerinden çalışır. 250 ms'den eski kamera tamponu iade edilir. Hızlı dönmüş eski tampon için en fazla bir yeniden çekim yapılır. Kamera sürücüsünün bir çekim beklemesi en fazla 4 saniyedir. Üç ardışık başarısız istekten sonra kamera durur, `camera_ok=false` ve `/snapshot` için 503 döner. Ağ ve durum yönetimi çalışmaya devam eder. PIR ve buzzer için aday bayrakları `0`. `alarm_active` mantıksal durumdur. Telegram taşıyıcısı bu adayda devre dışıdır. [Espressif kamera sürücüsü](https://github.com/espressif/esp32-camera/blob/master/driver/esp_camera.c) · [Fiziksel test planı](../docs/HARDWARE_TEST_PLAN.md)
