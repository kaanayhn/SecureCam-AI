# SecureCam AI firmware çekirdeği

SC-005.1, SC-005.2 ve SC-005.4, C++17 cihaz mantığını, entegrasyon sınırlarını ve Telegram komutlarını Windows masaüstü hedefinde derler ve test eder. `platformio.ini` dosyası yalnız `native` ortamını tanımlar. Kesin ESP32 kart profili ve GPIO kontrolleri [pin ve donanım belgesinde](../docs/PINOUT.md), sonraki fiziksel adımlar [test planında](../docs/HARDWARE_TEST_PLAN.md) yer alır.

```text
firmware/
  platformio.ini
  test-native.ps1
  include/core/              Saat, cihaz durumu, alarm, PIR, olay geçmişi
  include/integration/       Cihaz API'si, kamera, PIR/buzzer, Wi-Fi, Telegram
  include/secrets.example.h  Boş örnek alanlar
  src/core/                  Cihaz komutları, olay doğrulaması ve FIFO
  src/integration/           API, kamera sahipliği, cihaz giriş/çıkışı ve Telegram komutları
  test/test_core/            Çekirdek ve entegrasyon C++ testleri
  test/test_custom_runner.py PlatformIO test adaptörü
  test/compare_simulator.py  C++ ve Python simülatör karşılaştırması
  test/validate_device_contract.py C++ yanıtlarında Pydantic ve JPEG doğrulaması
```

## Windows testleri

Proje kökünden, Visual Studio C++ x64 ve Windows SDK kuruluysa PowerShell komutu derler ve testleri çalıştırır. Betik gerekirse mevcut Visual Studio geliştirici ortamını yalnız kendi PowerShell sürecinde yükler. Derleme `/W4 /WX` ile yapılır, çıktılar `firmware/.pio/build/native/` altında kalır.

```powershell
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

Gelecekteki adaptörler `WIFI_SSID`, `WIFI_PASSWORD` ve `DEVICE_API_KEY` değerlerini Git dışında tutulan `firmware/include/secrets.h` dosyasından alır. Boş örnek alanlar `include/secrets.example.h` dosyasındadır. Gerçek kimlik bilgileri loglara veya kaynak denetimine eklenmez.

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

Gerçek ESP32 adaptörü yalnızca kart doğrulandığında bağlanır. Boş örnek alanları kullanarak `TELEGRAM_CHAT_ID`, `TELEGRAM_USER_ID` ve bot token'ı güvenli yerel firmware yapılandırmasından alınır. Adaptör, Telegram HTTP yanıtındaki başarı durumunu ve `ok` değerini doğrular. `getUpdates` çağrısını `limit=1` ile sınırlar, özgün `message` alanlarını ayrıştırır ve diğer update türlerini yetkisiz/boş model olarak işaretler. Bağlantı ve gönderim sürelerini sınırlandırın. Ağ görevi yeniden denemeleri mevcut Wi-Fi politikasına göre aralıklı yapmalı. HTTPS sertifika doğrulaması ve güvenilir cihaz saati zorunlu. Gerçek polling yalnız ESP32'ye aittir. [Telegram Bot API](https://core.telegram.org/bots/api#making-requests)

Fiziksel kabulde doğru ve yanlış özel kullanıcıyla komutları, grup reddini, saat senkronizasyonu öncesi ve yeniden başlatma sonrası eski komutları, arşivlenmiş cursor ile yeniden bağlantıyı ve arızalı TLS zincirinin reddini doğrulayın. PC açıkken AI bildirimi ile ESP32 ham fotoğrafını, PC kapalıyken PIR bildirimini, internet kesikken yerel buzzer süresini ve fotoğraf gönderimi sırasında kamera tamponunun iadesini ayrı ayrı ölçün. [Fiziksel test planı](../docs/HARDWARE_TEST_PLAN.md)
