# SecureCam AI firmware çekirdeği

SC-005.1, C++17 cihaz mantığını Windows masaüstü hedefinde derler ve test eder. `platformio.ini` dosyası yalnız `native` ortamını tanımlar. Kesin ESP32 kart profili, kamera ve GPIO doğrulamaları [pin ve donanım belgesinde](../docs/PINOUT.md) listelenir.

```text
firmware/
  platformio.ini
  test-native.ps1
  include/core/              Saat, cihaz durumu, alarm, PIR, olay geçmişi
  include/secrets.example.h  Boş örnek alanlar
  src/core/                  Cihaz komutları, olay doğrulaması ve FIFO
  test/test_core/            Tek C++ test yürütülebiliri
  test/test_custom_runner.py PlatformIO test adaptörü
  test/compare_simulator.py  C++ ve Python simülatör karşılaştırması
```

## Windows testleri

Proje kökünden, Visual Studio C++ x64 ve Windows SDK kuruluysa PowerShell komutu derler ve testleri çalıştırır. Betik gerekirse mevcut Visual Studio geliştirici ortamını yalnız kendi PowerShell sürecinde yükler. Derleme `/W4 /WX` ile yapılır, çıktılar `firmware/.pio/build/native/` altında kalır.

```powershell
powershell.exe -NoProfile -File .\firmware\test-native.ps1
.\.venv\Scripts\python.exe -m firmware.test.compare_simulator .\firmware\.pio\build\native\program.exe
```

Mevcut VS Code PlatformIO Core ile aynı testleri çalıştırmak için aşağıdaki komutları kullanın. İlk çalıştırma `platformio/native` 1.2.1 paketine erişim gerektirir. Windows test adaptörü mevcut MSVC x64 derleyicisini kullanır. Örnek PowerShell değişkenleri yalnız o terminali etkiler ve PlatformIO paket önbelleğini Git dışında tutar. [PlatformIO Native](https://docs.platformio.org/en/latest/platforms/native.html)

```powershell
$env:PYTHONIOENCODING = 'utf-8'
$env:PLATFORMIO_CORE_DIR = Join-Path (Get-Location) 'firmware\.pio\core'
& "$env:USERPROFILE\.platformio\penv\Scripts\platformio.exe" test -d firmware -e native -v
```

## Donanım adaptörünün sınırları

- `DeviceState` tek bir döngü veya görevden çağrılır. Adaptör açılıştaki `millis()` değerini verir ve aynı sayaçtan düzenli `tick` ve PIR örnekleri iletir. En az bir örnek 32 bit sayacın her turunda alınmalıdır. Pratikte döngü alarm ve heartbeat sonlandırması için düzenli çalışmalıdır. Saat, taşmayı 64 bit `uptime_ms` değerine ekler.
- `AlarmController` alarm çıkışının mantıksal durumunu üretir. `PirController` her örnekte seviyeyi günceller. Adaptör PIR'ı kurma ve mod geçişleri sırasında da örneklemeye devam eder, fiziksel alarm çıkışını duruma göre sürer ve `sample_pir()` yeni bir alarm bildirdiğinde fotoğraf veya bildirim işini ayrı yürütür.
- Başlangıç `STANDALONE`, disarmed, alarm kapalı ve kamera sağlığı `false`. Geçerli heartbeat ile `AI_ACTIVE`, son heartbeat'ten 15.000 ms sonra `STANDALONE`. Alarm 5.000 ms. PIR ısınması 10.000 ms, tetikler arasında 30.000 ms. Yalnız kurulu `STANDALONE` modunda taze PIR yükselen kenarı alarm başlatır.
- UUID üreticisi adaptörden gelir ve yeniden başlatmalar arasında da yeni UUID üretmekle yükümlüdür. Üretim başarısızsa çekirdek kurma işlemini reddeder. Test üreticisi tekrarlanabilir test verisi üretir. Gerçek ESP32 rastgelelik kaynağı donanım entegrasyonunda bağlanacaktır.
- Her olay için en fazla 512 UTF-8 baytı, 16 UUID baytı ve iki baytlık uzunluk tutulur. 32 kayıt ve dört baytlık FIFO durumunun MSVC x64 ölçümü **16.964 bayt**. Aynı düzende 1.024 kayıt **542.724 bayt** tutardı. ESP32 için bunlar bellek tahminidir. Bu nedenle çekirdek tam ID karşılaştırmasını koruyup 32 kayıt kullanır. Geçmiş cihaz ömrü boyunca kalıcı bir arşiv sağlamaz. Donanım adaptörü çekirdeği görev yığını dışında saklamalı ve gerçek kartta RAM bütçesini yeniden ölçmelidir.

HTTP alanları ve hata eşlemeleri [cihaz API sözleşmesinde](../docs/DEVICE_API.md) yer alır. Gelecekteki adaptör için boş alanlar `include/secrets.example.h` dosyasındadır. Gerçek değerler için `include/secrets.h` Git dışında tutulur.
