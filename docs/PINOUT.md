# ESP32-S3 pin ve donanım doğrulaması

Kart etiketi `ESP32-S3-N16R8`. Kartta USB-UART ve USB-OTG etiketli iki Type-C giriş var. SC-006.3-B öncesinde OV3660 takıldı ve iki sıra erkek pin başlığı lehimlendi. PIR modülü HW-416-B (HC-SR501 tipi). Buzzer modülü LOW tetiklemeli ve GND/I/O/VCC uçlu. PIR, buzzer ve kondansatör bağlantıları bekliyor.

| Kontrol | Durum |
| --- | --- |
| Windows seri portu | PASS · SC-006.2'de `COM5` (`303A:4001`, USB CDC) manuel BOOT/RESET sonrasında `COM6` (`303A:1001`, dahili USB-Serial/JTAG) olarak göründü. SC-006.3-A'da yükleme ve 115200 baud tanılama çıktısı COM6 üzerinden doğrulandı. |
| USB girişleri | PASS · SC-006.3-B USB-UART girişini CH343 (`1A86:55D3`, COM7), diğer girişi dahili USB-Serial/JTAG (`303A:1001`, COM6) olarak doğruladı. |
| İşlemci ve revizyon | PASS · ESP32-S3 (QFN56), v0.2. esptool Wi-Fi, Bluetooth 5 LE, çift ana çekirdek ve düşük güç çekirdeği, 240 MHz işlemci ve 40 MHz kristal bildirdi. |
| Flash | PASS · ROM `flash-id` ve çalışma zamanı ölçümü 16 MiB (16.777.216 bayt) gösterdi. JEDEC üretici kimliği `0x1C`, cihaz kimliği `0x7118`. eFuse yapılandırması Quad SPI ve 3,3 V. |
| PSRAM | PASS · Octal SPI PSRAM başlatıldı. Toplam 8.388.608 bayt (8 MiB), test sonrası boş 8.386.096 bayt. PSRAM'den ayrılan 131.072 bayta iki desen yazıldı ve geri okunarak karşılaştırıldı. İki desen de eşleşti, tampon serbest bırakıldı. |
| Kesin kart modeli ve PCB sürümü | BLOCKED · Kart etiketi biliniyor. PCB sürümü ve üretici şeması doğrulanmayı bekliyor. |
| Kamera GPIO haritası | PASS (işlevsel) · Eşleme SC-006.3-F fiziksel HTTP testinde çalıştı. Bağımsız PCB şeması ve FPC hat eşlemesi BLOCKED. |
| OV3660 elektriksel kontrol | BLOCKED · Kamera fiziksel olarak takılı. Elektriksel kısa devre ölçümü bekleniyor. |
| Kullanılabilir boş GPIO pinleri | BLOCKED · GPIO1 ve GPIO14 aday, GPIO21 yedek. Satın alınan kartın hatları doğrulanmadı. |
| PIR bağlantı pini | BLOCKED · GPIO1 giriş adayı. Header, hat paylaşımı ve sensör çıkış ölçümü bekleniyor. |
| Buzzer bağlantı pini | BLOCKED · GPIO14 kontrol çıkışı adayı. Header, sürücü ve açılışta kapalı kalma doğrulaması bekleniyor. |
| Header lehim durumu | PASS · İki sıra erkek pin başlığı lehimlendi ve görsel montaj kontrolü yapıldı. |
| Besleme ve lojik uyumluluğu | BLOCKED · Besleme, PIR çıkış seviyesi ve buzzer sürücüsü doğrulanmadı. |
| Fiziksel kamera başlatma | PASS · SC-006.3-F HTTP profili OV3660 PID `0x3660` ile çalıştı. İlk JPEG, 20 ardışık kare ve 60 saniyelik testte 120 VGA JPEG doğrulandı. |
| Tanılama firmware'i derleme ve yükleme | PASS · `s3_diagnostics` ortamı fiziksel kartta çalıştı. Uygulama firmware'inin fiziksel doğrulaması bekleniyor. |
| SC-006.3-E kurtarma | PASS · Çalışan SC-006.3-A imajı `0x10000` uygulama alanına geri yazıldı. COM6'da 62,2 saniyede 13 tam tanılama kaydı alındı. |

### PlatformIO tanılama profili

`s3_diagnostics` ortamı `esp32-s3-devkitc-1` tabanında 16 MB Flash, `qio_opi` bellek seçimi, `default_16MB.csv` bölüm tablosu ve dahili USB-Serial/JTAG üzerinde 115200 baud seri çıktı kullanıyor. Arduino SDK'nın bu bellek seçimi Quad SPI Flash ve Octal SPI PSRAM olarak doğrulandı. PlatformIO'nun önyükleme imajı başlığında kullandığı DIO değeri korundu. Kesin PCB kimliği ve kamera pin haritası için üretici şeması bekleniyor. [PlatformIO kart tanımı](https://docs.platformio.org/en/latest/boards/espressif32/esp32-s3-devkitc-1.html) · [Espressif modül varyantları](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf#page=3)

Fiziksel PIR ısınma süresi de kart üzerinde ölçüm bekliyor. Çekirdeğin 10 saniyelik başlangıç değeri simülatör sözleşmesinden geliyor. Native C++ testleri yazılım zamanlamasını doğrular.

## SC-006.3-C OV3660 pin haritası araştırması

Komponentci `KSTK-1351` DVP arayüzlü OV3660 ve ESP32-S3-N16R8 olarak listeleniyor. Satış sayfasında PCB revizyonu, FPC şeması veya GPIO tablosu bulunamadı. GOOUUU belgesindeki CH343 ve dahili USB, Freenove FNK0085 donanım tanımındaki CH343 ve Keyestudio'nun çift USB, OV3660 ve SD düzeni fiziksel tarifle uyumlu. Bu aile özellikleri tek başına üretici ve revizyon kimliğini belirlemeye yetmiyor. [Komponentci KSTK-1351](https://www.komponentci.net/esp32-s3-n16r8-esp32-cam-ov3660-24ghz-wi-fi-ble-kamera-gelistirme-karti-pmu62643) · [Freenove donanım belgesi](https://docs.freenove.com/projects/fnk0085/en/latest/fnk0085/codes/C/Preface.html) · [GOOUUU fiziksel yerleşim](https://github.com/profharris/GOOUUU_ESP32-S3-CAM) · [Keyestudio MB0184](https://docs.keyestudio.com/projects/MB0184/en/latest/)

Tablodaki F, G ve K kaynakları sırasıyla Freenove kamera tanımı, GOOUUU çalışma kaydı ve Keyestudio MB0200 pin tablosudur. Güven sütunu satın alınan karta aktarım güvenini gösterir. D0–D7, 8 bit DVP veri sırasıdır ve bu referanslarda sensörün Y2–Y9 hatlarına karşılık gelir. [Freenove kamera tanımı](https://github.com/Freenove/Freenove_ESP32_S3_WROOM_Board/blob/main/C/Sketches/Sketch_07.3_Camera_SDcard/camera_pins.h) · [GOOUUU pin tablosu](https://github.com/Mi-Bee-Studio/esp32s3-n16r8#readme) · [Keyestudio pin tablosu](https://docs.keyestudio.com/projects/MB0200/en/latest/docs/MB0200%20S3%20CAM.html#pin-out)

| Kamera sinyali | Referans eşlemesi | Kaynak | KSTK-1351 güveni |
| --- | --- | --- | --- |
| XCLK | GPIO15 | F, G, K | Orta |
| PCLK | GPIO13 | F, G, K | Orta |
| VSYNC | GPIO6 | F, G, K | Orta |
| HREF | GPIO7 | F, G, K | Orta |
| SCCB SDA | GPIO4 | F, G, K | Orta |
| SCCB SCL | GPIO5 | F, G, K | Orta |
| D0 / Y2 | GPIO11 | F, G, K | Orta |
| D1 / Y3 | GPIO9 | F, G, K | Orta |
| D2 / Y4 | GPIO8 | F, G, K | Orta |
| D3 / Y5 | GPIO10 | F, G, K | Orta |
| D4 / Y6 | GPIO12 | F, G, K | Orta |
| D5 / Y7 | GPIO18 | F, G, K | Orta |
| D6 / Y8 | GPIO17 | F, G, K | Orta |
| D7 / Y9 | GPIO16 | F, G, K | Orta |
| PWDN | F ve G yazılımında `-1` | F, G | Düşük |
| Sensör RESET | F ve G yazılımında `-1` | F, G | Düşük |

`-1`, ilgili örnekte sürücünün o sinyal için GPIO kullanmamasını ifade eder. Satın alınan PCB'deki FPC uçlarının elektriksel durumu bilinmiyor. GOOUUU ve Arduino kamera örneği 20 MHz XCLK kullanıyor. Bu değer kart ve kamera bağlantısına ait belgeyle doğrulanmayı bekleyen başlangıç adayıdır. [GOOUUU OV3660 kaydı](https://github.com/Mi-Bee-Studio/esp32s3-n16r8/blob/main/cam/docs/hardware.md) · [Arduino kamera örneği](https://github.com/espressif/arduino-esp32/blob/master/libraries/ESP32/examples/Camera/CameraWebServer/CameraWebServer.ino)

### Çakışma kontrolü

| İşlev | Hatlar | Aday kamera eşlemesiyle ilişki |
| --- | --- | --- |
| Quad SPI Flash ve Octal PSRAM | Bellek veri yolu GPIO26–32 ve Octal hatlar GPIO33–37 | Ortak pin yok. Belleğe ayrılmış hatlar serbest GPIO olarak kullanılmamalı. |
| Dahili USB | GPIO19 D−, GPIO20 D+ | Ortak pin yok. JPEG aktarımı dahili USB üzerinden planlandı. |
| CH343 köprüsü | UART0, U0TXD GPIO43 ve U0RXD GPIO44 | Aday kamera hatlarıyla ortak pin yok. |
| microSD | Referans kartlarda CMD GPIO38, CLK GPIO39, DATA0 GPIO40 | Aday eşlemede ortak pin yok. KSTK-1351 üzerindeki SD hatları doğrulanmayı bekliyor. |
| LED ve açılış | LED işaretleri IO2/IO48, açılış konfigürasyonu GPIO0/3/45/46 | Ortak pin yok. Kart LED işlevleri ve kamera RESET hattı ayrı incelenmeli. |

[Espressif ESP32-S3 donanım tasarım kılavuzu](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) · [ESP32-S3-WROOM-1 modül verileri](https://www.espressif.com/sites/default/files/documentation/esp32-s3-wroom-1_wroom-1u_datasheet_en.pdf) · [Keyestudio microSD referansı](https://docs.keyestudio.com/projects/MB0200/en/latest/docs/MB0200%20S3%20CAM.html#sd-card-sample)

### Deneysel profil ve elektriksel risk

| Aday hat | ESP32-S3 yönü | Kalan risk |
| --- | --- | --- |
| XCLK GPIO15 | Kamera saat çıkışı, 20 MHz | Yanlış PCB eşlemesi başka bir çıkışla çakışabilir. FPC yönü ve besleme bağlantıları elektriksel olarak kontrol edilmeli. |
| SCCB SDA GPIO4, SCL GPIO5 | SDA çift yönlü, SCL denetleyicinin saat hattı. Her ikisi de açık drençli çalışır. | Harici pull-up gerilimi ve hat paylaşımı bilinmiyor. Açık drenç kısa devre kontrolünün yerini tutmaz. |
| PCLK GPIO13, VSYNC GPIO6, HREF GPIO7, D0–D7 | Sensörden ESP32-S3'e giriş | Eşleme hatası senkronizasyonu bozabilir veya geçersiz JPEG üretebilir. Lehim köprüsü, besleme kısa devresi ve FPC gerilim uyumsuzluğu ayrıca mümkün. |
| PWDN ve sensör RESET `-1` | Sürücü GPIO atamaz | FPC üzerindeki kontrol hatlarının elektriksel durumu bilinmiyor. |

Adayda çift GPIO ataması yok. Bellek, USB, UART0, referans microSD, LED ve açılış hatlarıyla numara çakışması bulunmadı. Elektriksel kısa devre ölçümü ve kesin PCB eşlemesi **BLOCKED**. Başlatma veya yakalama hatasında firmware kamera işlemlerini durdurur, sürülmüş olabilecek üç aday hattı boşta bırakır ve seri hata raporu verir. Önceki reset brownout, watchdog veya panic ise kamera başlatma çağrısını atlar. Bu yazılım davranışı fiziksel korumanın yerine geçmez. [Espressif DVP hat yönleri](https://docs.espressif.com/projects/esp-techpedia/en/latest/ESP-Techpedia-en-master.pdf#page=213) · [Espressif ESP32-S3 kamera sürücüsü pin yönleri](https://github.com/espressif/esp32-camera/blob/master/target/esp32s3/ll_cam.c)

HTTP tanılama profili aynı deneysel GPIO haritasını ve 20 MHz XCLK adayını kullanıyor. Arduino HWCDC kısa durum satırlarını, HTTP tek kare JPEG'i taşıyor. SC-006.3-F'de bu eşleme takılı OV3660 ile fiziksel olarak çalıştı. Kesin PCB şeması, FPC hatlarının bağımsız ölçümü ve elektriksel kısa devre kontrolü **BLOCKED**.

## SC-006.4 PIR ve buzzer GPIO adayları

GOOUUU referansında üç aday da pin başlığına çıkarılmıştır. KSTK-1351 üzerindeki header etiketinin, hattın sürekliliğinin ve kart üzerindeki diğer bağlantıların doğrulanması bekleniyor. Yonga üzerindeki işlev ve referans header kanıtı, satın alınan karttaki hat için aday belirlemeye yeterli. Fiziksel kullanım **BLOCKED**. [GOOUUU pin başlığı ve genişleme bağlantıları](https://github.com/profharris/GOOUUU_ESP32-S3-CAM/blob/main/README.md) · [Espressif GPIO tablosu](https://docs.espressif.com/projects/esp-idf/en/v5.2.6/esp32s3/api-reference/peripherals/gpio.html)

| İşlev | Aday ve yön | Seçim gerekçesi ve açık kontrol |
| --- | --- | --- |
| PIR | GPIO1, dijital giriş | Ayrılmış pin grupları dışında. GOOUUU referansındaki isteğe bağlı Qwiic SDA paylaşımı nedeniyle bu hatta bağlı başka devre veya pull-up olup olmadığı kontrol edilmeli. |
| Buzzer | GPIO14, dijital kontrol çıkışı | Ayrılmış pin grupları dışında ve referans başlıkta çıkışı var. Kart üzerindeki yükler ve açılış durumu ölçülmeli. LOW tetiklemeli giriş için kapalı durum donanımla güvenceye alınmalı. |
| Yedek | GPIO21, dijital giriş/çıkış | Referans başlıkta mevcut. Genişleme konnektöründe ekran arka ışığı (`BLK`) ile paylaşılabildiğinden ancak hat boşsa değerlendirilebilir. |

| Ayrılan işlev | Pinler ve karar |
| --- | --- |
| OV3660 | GPIO4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18. Fiziksel testte çalışan eşleme korunur. |
| Flash ve Octal PSRAM | GPIO26–32 SPI0/1, GPIO33–37 ek Octal hatlar. Belleğe ayrılı tutulur. |
| USB ve UART0 | GPIO19/20 dahili USB, GPIO43/44 UART0 ve CH343 yolu. Seri tanılama için ayrılır. |
| microSD ve harici JTAG | Referans microSD GPIO38 CMD, GPIO39 CLK, GPIO40 DATA0. Gerçek kartın microSD hatları bekliyor. GPIO39–42 harici JTAG işlevleri nedeniyle de aday listesine alınmadı. |
| LED ve açılış | GPIO2 ve GPIO48 kart işaretleri nedeniyle ayrılır. GPIO0/3/45/46 açılış konfigürasyonuna katıldığı için aday listesine alınmadı. |

[Espressif ESP32-S3 GPIO tablosu](https://docs.espressif.com/projects/esp-idf/en/v5.2.6/esp32s3/api-reference/peripherals/gpio.html) · [Espressif donanım tasarım kılavuzu](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html) · [Keyestudio microSD referansı](https://docs.keyestudio.com/projects/MB0200/en/latest/docs/MB0200%20S3%20CAM.html#sd-card-sample) · [Bağlantı ve test planı](HARDWARE_TEST_PLAN.md)
