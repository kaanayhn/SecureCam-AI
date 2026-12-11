# SecureCam AI firmware çekirdeği

SC-005.1 ve SC-005.2, C++17 cihaz mantığını ve entegrasyon sınırlarını Windows masaüstü hedefinde derler ve test eder. `platformio.ini` dosyası yalnız `native` ortamını tanımlar. Kesin ESP32 kart profili ve GPIO kontrolleri [pin ve donanım belgesinde](../docs/PINOUT.md), sonraki fiziksel adımlar [test planında](../docs/HARDWARE_TEST_PLAN.md) yer alır.

```text
firmware/
  platformio.ini
  test-native.ps1
  include/core/              Saat, cihaz durumu, alarm, PIR, olay geçmişi
  include/integration/       Cihaz API'si, kamera lease'i, PIR/buzzer, Wi-Fi retry
  include/secrets.example.h  Boş örnek alanlar
  src/core/                  Cihaz komutları, olay doğrulaması ve FIFO
  src/integration/           API yanıtları, kamera sahipliği ve cihaz giriş/çıkışı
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
