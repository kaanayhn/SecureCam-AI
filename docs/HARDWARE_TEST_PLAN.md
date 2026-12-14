# SecureCam AI fiziksel donanım test planı

**Durum.** Kart, OV3660 ve yerel Wi-Fi üzerinden HTTP çekimi SC-006.3-F kapsamında onaylandı. PIR ve buzzer bağlantıları, bağımsız PCB doğrulaması ve elektriksel kısa devre ölçümü **BLOCKED**.

## Sipariş edilen parçalar

| Parça | Ürün kodu |
| --- | --- |
| ESP32-S3 N16R8 + OV3660 | KSTK-1351 |
| Arduino buzzer ses kartı | KSTK-6185 |
| HC-SR501 PIR | KSTK-10007 |
| MB102 830 pin breadboard | |
| Dişi-dişi jumper | |
| Erkek-dişi jumper | |
| 1000 µF 16 V elektrolitik kondansatör | |

## İlk güç verme ve bağlantı kuralları

- İlk güç vermede kartı tek USB veri kablosuyla ve ek sensör, buzzer veya kondansatör bağlamadan deneyin. USB ile harici beslemeyi kontrolsüz biçimde birleştirmeyin.
- Bağlantıları güç kapalıyken değiştirin. GPIO pinine 5 V uygulamayın. PIR çıkış seviyesini ve buzzer kartının giriş seviyesini ESP32'ye bağlamadan önce üretici belgesi ve ölçümle doğrulayın. Buzzer yükünün akımını GPIO üzerinden sürmeyin. [Espressif ESP32-S3 donanım tasarım rehberi](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32s3/schematic-checklist.html)
- PIR ve buzzer için aday GPIO'lar [pin doğrulama kaydında](PINOUT.md) yer alır. Fiziksel bağlantı öncesinde başlık etiketi, hat eşlemesi ve bağlı devreler karta ait belge ve elektriksel kontrollerle doğrulanır.
- 1000 µF kondansatör ilk güç verme testinde gerekli değildir. Gerekirse yalnız doğrulanan besleme hattında, modül gereksinimine ve doğru polariteye göre değerlendirin.

## Uygulama sırası

| Adım | Kontrol | Kabul kanıtı |
| --- | --- | --- |
| 1 | Paket içeriğini ve fiziksel kartı inceleyin. | Kart, kamera, modüller ve gelen aksesuarların ürün kodları kaydedildi. Konnektör hasarı olmadığı görüldü. |
| 2 | Kart etiketini ve PCB sürümünü belirleyin. | Etiket ve PCB baskısı fotoğraflandı. Eşleşen üretici şeması kaydedildi. |
| 3 | Header lehim durumunu kontrol edin. | Header'ın ayrı veya lehimli olduğu, lehim ve kısa devre kontrolü kaydedildi. |
| 4 | Kartı USB veri kablosuyla bilgisayara bağlayın. | Yalnız USB bağlıyken Windows yeni aygıtı tanıdı. |
| 5 | Seri portu ve ESP32-S3 kimliğini doğrulayın. | COM portu ve ESP32-S3 yonga kimliği seri araçla okundu. Bu adımda flash yazılmadı. [Espressif esptool komutları](https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/basic-commands.html) |
| 6 | Flash ve PSRAM kapasitesini kontrol edin. | Flash kimliği ve boyutu okundu. PSRAM kapasitesi modül etiketi ve uygun tanılama ile doğrulandı. |
| 7 | Kesin PlatformIO kart profilini belirleyin. | Kart tanımı, flash/PSRAM yapılandırması ve USB özellikleri ölçüm ve şemayla eşleşti. |
| 8 | Kamera pin haritasını doğrulayın. | Aynı PCB sürümü için sensör, kamera bağlantı şeması ve PlatformIO tanımı karşılaştırıldı. |
| 9 | Yalnız kamera içeren ilk firmware'i derleyip test edin. | Doğrulanmış profille derleme ve yetkili flash kaydı ile sensör başlatma sonucu kaydedildi. |
| 10 | En az 20 ardışık JPEG çekin. | 20 çekimin tamamı açılıyor. Boyutlar kaydedildi, reset görülmedi ve tüm framebuffer'lar iade edildi. |
| 11 | Wi-Fi bağlantısını doğrulayın. | Güvenilir yerel ağda bağlantı kuruldu. Kesinti ve yeniden bağlanma süreleri ölçüldü, yerel döngü çalışmaya devam etti. |
| 12 | Kullanılabilir GPIO pinlerini belirleyin. | Üretici şeması ve kart ölçümü, ayrılmış işlevler dışında kullanılabilir pinleri doğruladı. |
| 13 | PIR besleme ve lojik seviyesini doğrulayın. | Modül beslemesi, çıkış seviyeleri ve lojik uyumluluğu kart bağlanmadan önce ölçüldü. |
| 14 | PIR'ı bağımsız test edin. | Fiziksel ısınma süresi, LOW/HIGH ve taze yükselen kenar gözlendi. Sürekli HIGH tekrar alarm üretmedi. |
| 15 | Buzzer beslemesini ve tetikleme polaritesini doğrulayın. | Ürün belgesi ile besleme, kontrol girişi ve aktif seviye ölçümü eşleşti. |
| 16 | Buzzer'ı bağımsız test edin. | Güç verildiğinde kapalı kaldı. Kontrollü tetikte çalıştı ve süre sonunda kapandı. |
| 17 | Birleşik firmware'i test edin. | Kamera, PIR ve buzzer birlikte çalıştı. Kamera meşgulken ve Wi-Fi kesikken alarm zaman aşımı, DISARM ve SILENCE doğrulandı. |
| 18 | Gerçek cihaz API entegrasyonunu test edin. | PC istemcisi beş uç noktayı, anahtar reddini, geçerli JPEG'i, hızlı DISARM–ARM sonrası `409 arm_session_mismatch` ve 15 sn heartbeat fallback'i doğruladı. |
| 19 | Telegram entegrasyonunu test edin. | İzinli hesapla komut ve bildirim doğrulandı. Yetkisiz hesap reddedildi. Ağ kesilince yerel alarm çalıştı. |
| 20 | Bilgisayar kapalıyken çalışmayı test edin. | Heartbeat zaman aşımıyla STANDALONE modu, yerel PIR ve buzzer, ham Telegram fotoğrafı ve internet kesintisinde yerel alarm doğrulandı. |
| 21 | Tam sistem kararlılığını test edin. | En az 30 dakikalık kayıtta reset, sızıntı ve kilitlenme görülmedi. Yeniden bağlantı, JPEG başarısı, alarm süreleri ve uçtan uca gecikme ölçüldü. |

Her adım için kart profili, firmware sürümü, ölçüm, beklenen ve gerçek sonuç kaydedilir. Başarısız elektriksel veya kart doğrulaması, ilgili sonraki fiziksel bağlantıya geçmeden çözülür. Gerçek anahtar, parola ve token test loglarına eklenmez.

API adımında yanlış anahtar, bozuk ve aşırı büyük JSON, kesilen JPEG istemcisi ve eşzamanlı alarm işlemi denenir. Telegram adımında sertifika zinciri, saat senkronizasyonu öncesi komut reddi, gelecekteki veya süresi geçmiş mesaj, NVS yazma hatası ve yeniden başlatma sonrası offset davranışı kaydedilir. Ağ ve fotoğraf aktarımı sürerken fiziksel buzzer kapanışı ayrıca ölçülür. Genel `s3_compile` hedefi bu fiziksel kontrollerin yerine geçmez.

## SC-006.4 PIR ve buzzer bağlantı taslağı

Fiziksel kablolamanın önkoşulları teknik mimar onayı, kartın kısa devre ve hat sürekliliği kontrolü, modül uç sıralarının doğrulanması ve karttan ayrı modül ölçümleridir. Bus ya da LED paylaşımı, GPIO üzerindeki gerilim ve besleme akım bütçesi her iki aday için belgelenir. ESP32 için tek USB besleme öngörülür. Ayrı modül beslemesi gerekirse lojik referans için GND ortak olur. Pozitif besleme hatlarının doğrudan birleştirilmesi USB'ye geri akım riski taşır. Kart üzerindeki `5V` pininin VBUS bağlantısı ve akım bütçesi bilinmediğinden besleme çıkışı olarak kullanımı bekler.

### HW-416-B PIR

| Modül ucu | Koşullu bağlantı | Doğrulama |
| --- | --- | --- |
| VCC | Doğrulanmış ve akım sınırlı 5 V besleme | Satıcı HC-SR501 için 5–12 V besleme ve 5 V nominal kullanım bildiriyor. Fiziksel modül etiketi ve akımı ölçülür. |
| GND | ESP32 ve besleme ile ortak GND | Modül üzerindeki pin sırası etiket ve süreklilik kontrolüyle belirlenir. |
| OUT | GPIO1 dijital giriş, seviye ve güç sıralaması doğrulandığında | Nominal HIGH 3,3 V. Modül karttan ayrı beslenirken boşta, hareket ve ilk açılış seviyeleri ölçülür. ESP32'nin enerjisiz kaldığı durumda OUT üzerinden geri besleme olmaması doğrulanır. |

ESP32-S3 için 3,3 V beslemede `VIH` en az yaklaşık 2,48 V, `VIL` en fazla yaklaşık 0,83 V. Nominal 3,3 V PIR çıkışı bu eşiklerle uyumludur. Fiziksel OUT gerilimi ve geçişleri ölçülmeyi bekliyor. Uygun sınırların dışında kalan çıkış veya bağımsız besleme sıralamasında geri besleme riski için, GPIO'ya bağlamadan önce uygun seviye uyarlaması gerekir. Fiziksel ısınma ölçümü için 30–60 saniye referans alınır ve kararlı LOW gözlenir. Yazılımın 10 saniyelik PIR ısınma değeri korunur. [HC-SR501 satıcı verileri](https://www.komponentci.net/hc-sr501-pir-sensor-hareket-algilama-sensoru-pmu350) · [Espressif ESP32-S3 elektriksel özellikleri](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf) · [Adafruit PIR stabilizasyon testi](https://learn.adafruit.com/pir-passive-infrared-proximity-motion-sensor/testing-a-pir)

### LOW etiketli GND/I/O/VCC buzzer

Satıcı 3,3–5 V besleme bildiriyor. Sayfadaki tetik açıklaması modülün LOW etiketini, I/O iç bağlantısını ve giriş akımını doğrulamaya yetmiyor. Karttan ayrı testte aktif seviye, boşta I/O gerilimi, giriş akımı, yük akımı ve açılış davranışı ölçülür. [KSTK-6185 satıcı verileri](https://www.komponentci.net/arduino-buzzer-ses-karti-pmu6340)

| Modül ucu | 3,3 V dalı, ölçüm uygunsa | 5 V gerekiyorsa veya I/O 5 V'a çekiliyorsa |
| --- | --- | --- |
| VCC | Uygun akım kapasitesine sahip, GPIO ile uyumlu açılış/kapanış sağlayan doğrulanmış 3,3 V hat | Akım sınırlı, doğrulanmış 5 V modül beslemesi |
| GND | Ortak GND | Ortak GND, MOSFET source ile aynı referans |
| I/O | GPIO14. LOW etkin, HIGH kapalı olduğu ölçülür. Reset sırasında girişin kapalı kalması için 3,3 V'a harici pull-up. | GPIO14 yalnız 3,3 V ile sürülebilen N-MOSFET'in gate ucunu kontrol eder. Drain modül I/O'ya, source GND'ye gider. Gate pull-down reset sırasında transistörü kapatır. I/O, modül tarafında kendi beslemesine çekilerek kapalı tutulur. |

3,3 V dalında pull-up için 10 kΩ başlangıç adayıdır. Değer, ölçülen giriş devresi ve kapalı durum eşiğine göre seçilir. Gelecekteki fiziksel sürücü, çıkış yönünü seçmeden önce pasif seviyeyi hazırlar. 5 V dalında MOSFET'in 2,5–3,3 V gate gerilimindeki iletimi ve giriş akımını karşılaması doğrulanır. GPIO14 HIGH modül I/O'yu LOW'a çeker. GPIO14 LOW veya yüksek empedanstayken buzzer kapalı kalır. 5 V'a çekilen I/O'nun ESP32 pad'ine doğrudan bağlanması, ESP32 açık drenç modunda olsa bile pad'i 5 V'a maruz bırakır. Modül yük akımı beslemeden gelir. Her iki dalda da `BuzzerOutput::set_active(bool)` sözleşmesi korunur. Sürücü bileşenleri ve ölçümler bekliyor. [Espressif ESP32-S3 elektriksel özellikleri](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf)

### Kondansatör ve MB102

| Parça | Plan |
| --- | --- |
| 1000 µF / 16 V elektrolitik | İlk testte kullanılmaz. Ölçülen gerilim düşüşü gerektirirse akım sınırlı veya kontrollü kalkışlı ayrı 5 V modül hattında, buzzer VCC/GND yakınına paralel değerlendirilir. `+` ucu doğrulanmış 5 V'a, gövdede eksi çizgisiyle belirtilen `−` ucu GND'ye gelir. USB VBUS'a doğrudan eklenmesi ilk akım darbesi yaratır. |
| MB102 830 pin breadboard | ESP32 kartı ve kamera FPC'si yalıtkan bir destek üzerinde kalır. Kart genişliği ve başlık açıklığı ölçülünceye kadar breadboard'a oturtma planlanmaz. Modül ve sürücü devresi MB102 üzerinde konumlanır. ESP32 erkek başlığında jumper'ın dişi ucu, breadboard'da erkek ucu kullanılır. Dişi-dişi jumper, iki ucu da erkek başlıklı modüllere uygundur. 2,54 mm delik aralığı, güç rayı bölmeleri ve aynı sıradaki bağlı delikler süreklilikle kontrol edilir. |

[TI USB ilk akım ve VBUS kapasitesi](https://www.ti.com/lit/ds/symlink/tpd1s414.pdf#page=14) · [830 noktalı breadboard bağlantı çizimi](https://makerselectronics.com/wp-content/uploads/2025/04/ZY-201-Solderless-Breadboard-830-Points.pdf#page=2)

### Onay sonrası fiziksel test sırası

| Adım | Kabul kanıtı |
| --- | --- |
| 0. Elektriksel ön kontrol | Güç kapalıyken lehim köprüsü, besleme hatları ve aday pinler kontrol edilir. ESP32'den ayrı koşullarda PIR'ın seviyeleri, buzzer'ın boşta I/O seviyesi, polaritesi ve akımı kaydedilir. Kontrol tamamlanmadan bağlantılı teste geçilmez. |
| 1. Yalnız PIR | Fiziksel ısınma ve boşta LOW kaydedilir. Hareketle yükselen kenar, darbe uzunluğu ve LOW'a dönüş ölçülür. Sürekli HIGH ve ARM anında zaten HIGH olan hattın yeni yükselen kenar üretmediği doğrulanır. |
| 2. Yalnız buzzer | Güç veriş, RESET ve firmware başlatma boyunca kapalı kalır. Kontrollü alarm etkinleşir ve 5.000 ms sonunda kendiliğinden kapanır. `DISARM` ve `SILENCE` erken kapanışı ayrıca ölçülür. |
| 3. PIR ve buzzer | `DISARM` iken hareketle alarm çıkmaz. `ARM + STANDALONE` durumunda yeni yükselen kenar yerel alarm üretir ve 30 sn PIR cooldown korunur. `AI_ACTIVE` iken PIR yerel alarm başlatmaz. Heartbeat 15 sn zaman aşımında STANDALONE'a geçiş gözlenir. `SILENCE` alarmı keser, ARM korunur. `DISARM` hem alarmı keser hem ARM durumunu kapatır. |
| 4. Kamera ve Wi-Fi ile eşzamanlı | 20 ardışık kareyi ve 60 saniyelik 2 FPS denemesini SC-006.3-F ile karşılaştır. JPEG/CRC ve tampon iadesiyle birlikte gecikme, besleme düşümü, bellek ve reset nedenlerini kaydet. Çekim ve Wi-Fi kesintisi sırasında fiziksel alarmın zamanında kapanması ile yerel `DISARM` davranışını doğrula. |

Isınma, besleme düşümü, reset, brownout, watchdog veya beklenmeyen tetiklemede ilgili test durur. Her fiziksel adım **BLOCKED**.

### SC-006.4-C-FIX GPIO1 boş giriş deneyi

SC-006.4-C kaydında planlı reset sonrası `READY` 60.009 ms'de, GPIO1 HIGH ve sayaç 0 iken görüldü. Hareket komutu öncesi 88.269–99.419 ms arasında 30 yükselen ve 30 düşen kenar kaydedildi. Cihaz zaman damgalarıyla hesaplanan, her iki kenarı gözlenen 29 HIGH aralığı 10 / 373,79 / 4.820 ms, 30 LOW aralığı 10 / 10,33 / 20 ms (minimum / ortalama / maksimum). İlk ve son HIGH aralıkları kesik gözlem olduğu için bu hesaba alınmadı. 10 ms örnekleme, kısa geçişlerin elektriksel darbe genişliğini tek başına belirleyemez.

`s3_pir_diagnostics` mevcut `INPUT` seçimini korur. `s3_pir_diagnostics_pulldown` aynı GPIO1, 115200 baud, 60 saniye başlangıç süresi ve 10 ms örneklemeyle `INPUT_PULLDOWN` seçer. Tanılama, örneklenen tüm kenarları filtre uygulamadan kaydeder. İlk seri kayıttaki `PIR_CONFIG` satırı pull-down seçimini bildirir.

1. Teknik mimar ve ayrı yükleme onayı sonrasında, kart enerjisizken PIR'ın VCC, OUT ve GND uçları tamamen ayrılmış olarak test hazırlanır. GPIO1 boş kalır. Buzzer ve kondansatör kullanılmaz.
2. İmaj doğrulandıktan sonra yalnız pull-down tanılama uygulaması yüklenir. USB seri kaydı 115200 baud'da açılıştan itibaren alınır. `PIR_CONFIG` ve yaklaşık 60 saniyede `READY` kaydedilir. `READY` sonrasında en az 60 saniye daha izlenir.
3. Kabul ölçütü tüm gözlenen kayıtlarda GPIO1 LOW, sıfır ham kenar, sıfır sayaç ve kesintisiz artan uptime. Beklenmeyen HIGH, reset, watchdog veya brownout görülürse koşu durdurulur ve ham çıktı saklanır.

Boş giriş sonucu yalnız bu kurulumda GPIO1'in kararlılığını gösterir. PIR, bağlantı ve besleme ile ilgili kök nedenler ayrı inceleme gerektirir. Fiziksel yükleme ve elektriksel doğrulama **BLOCKED**.

### SC-007.2 üretim adayı fiziksel test planı

1. Teknik mimar ve ayrı yazma onayı alındıktan sonra PIR ve buzzer'ın ayrılığı teyit edilir. Güncel USB kimliği, çalışan HTTP kamera geri dönüş yedeği, uygulama bölümü ve aday imajın hash'i doğrulanır. Adayın yazacağı, sektör sınırına yuvarlanmış uygulama aralığı değişiklik öncesinde ayrıca yedeklenir. Yükleme kapsamı yalnız gereken uygulama alanıyla sınırlanır.
2. 115200 baud USB kaydında reset nedeni, OV3660 PID, dinamik istasyon IPv4 adresi ve PSRAM durumu kaydedilir. Yerel yetkili istemciyle `/health`, `/status`, `/snapshot`, `/heartbeat` ve `/control` sınanır. Anahtarsız ve yanlış anahtarlı istekler, JPEG boyutu ve çözünürlüğü ile hata kodları doğrulanır.
3. `ARM` sonrasında geçerli oturum kimliği, `DISARM` sonrasında oturumun kapanması ve eski oturumun `409 arm_session_mismatch` ile reddi kaydedilir. Heartbeat kesilince 15 saniye sonrasında `STANDALONE` beklenir. `SILENCE` ve alarm zamanlayıcısı yalnız mantıksal durum olarak değerlendirilir.
4. Git dışında tutulan yerel yapılandırmayla FastAPI ve YOLO hattı aynı cihazı kullanır. Atlanan JPEG ve eşzamanlı istemci denemelerinde sınırsız kuyruk oluşmaması, kesik aktarım sonrası yeni snapshot ve kararlı bellek kaydedilir. En az 60 saniyede FPS, HTTP gecikmesi ve kamera işlevi tekrar ölçülür. Doğrulanmış görüntü çözünürlüğü ve YOLO modeli korunur.

Elektriksel ölçüm, varsayılan poligonda fiziksel ayak konumu, PIR, sesli alarm ve gerçek Telegram **BLOCKED**. Beklenmeyen reset, watchdog, brownout veya kamera başlatma hatasında fiziksel koşu durur.

### SC-007.3 fiziksel entegrasyon kabul kaydı

- Üretim uygulaması yalnız uygulama alanına yazıldı ve geri dönüş yedeği korundu. Sonraki koşuda cihaz kimliği tekrar doğrulandı ve mevcut imaj kullanıldı. Her iki tarafın IPv4 adresleri yerel ölçüm kayıtlarında tutuldu.
- Gerçek kamera, beş cihaz API ucu, anahtar reddi, ARM oturumu, heartbeat ve FastAPI/SQLite işleyişi doğrulandı. Fiziksel buzzer veya PIR kabulü verilmedi.
- Varsayılan poligonda ayaklar kadraja girmediğinden fiziksel kabul verilmedi. İzole merkez poligonunda gerçek kişi kutularıyla dışarıda olay oluşmaması ve içeride üçüncü uygun karede mantıksal alarm ve tek SQLite kaydı doğrulandı. Test sonunda varsayılan poligon geri getirildi.
- 120 saniyelik performans koşusunda 131 başarılı kare, 0 HTTP hatası, 1,092 FPS ve 21 başarılı heartbeat ölçüldü. 2 FPS ve varsayılan poligonda ayak konumu açık görevler olarak kalır. Elektriksel doğrulama BLOCKED.
- Ölçümün ardından kartın USB bağlantısı planlı olarak kesildi. Panel durum ve fotoğraf uçlarında 504 döndürdü. Aynı USB girişinden yeniden bağlanınca gerçek JPEG ve `AI_ACTIVE` geri geldi, sistem `DISARM` kaldı. Bu ağ kesintisi doğrulaması, kamera modülünün tek başına arızalanması senaryosunu kapsamaz.

### SC-008 Telegram fiziksel test planı

1. PIR, buzzer ve kondansatör ayrıyken yüklü uygulama okunur ve geri dönüş özeti doğrulanır. Kullanıcı onayıyla yalnız uygulama alanı güncellenir. USB seri kaydında kamera PID, Flash, PSRAM, yön ve Telegram sayaçları izlenir.
2. Özel sohbetten `/start`, `/yardim`, `/durum` ve `/foto` denenir. Kullanıcı gerçek fotoğrafı ve mesajları gördüğünü doğrular. Yabancı sohbet, kullanıcı, grup, bot, yönlendirilmiş mesaj ve geçmiş güncelleme reddi native regresyonlarla sınanır. İkinci `getUpdates` tüketicisi başlatılmaz.
3. FastAPI ve YOLO çalışırken `/alarm_ac` gönderilir. Gerçek kişiye ait üç ardışık uygun karede SQLite kaydı, işaretli 640×480 fotoğraf, mantıksal alarm ve Telegram teslimatı doğrulanır. Telefon teyidi ayrı kaydedilir. Ardından `/sustur` ve `/alarm_kapat` sonrası cihaz durumu kontrol edilir. Ayak konumu kadraja alınamıyorsa geçici merkez bölgesi yalnız test veritabanında kullanılır.
4. FastAPI ve AI kapatılır, USB beslemesi açık tutulur. Son heartbeat'ten yaklaşık 15 sn sonra `STANDALONE` beklenir. `/durum`, `/foto`, `/alarm_ac` ve `/alarm_kapat` onayları fiziksel cihaz durumu ve kullanıcı teyidi ile kaydedilir.
5. Backend başlatılıp Chrome paneliyle en az 120 sn ölçülür. FPS, HTTP gecikmesi, heartbeat, Telegram yanıtı ve teslimat süresi, tampon iadesi, heap, PSRAM ve reset kayıtları incelenir. Kullanıcı hesabı ve ağ yapılandırması, imajlar, fotoğraflar ve ham kayıtlar Git dışında tutulur.

Elektriksel doğrulama, varsayılan poligon ayak konumu, PIR hareketi, fiziksel sesli alarm ve bilgisayarın tamamen kapalı olduğu güç senaryosu ayrı kabul koşullarıdır.

Fiziksel kayıt. Yedi komutun yanıtları ve iki kullanım biçimindeki fotoğraflar telefon üzerinden teyit edildi. AI_ACTIVE olayında üç ardışık gerçek kare ve SQLite arşivi doğrulandı. FastAPI kapalıyken USB beslemesinde STANDALONE geçişi 15,158 sn sonra ve Telegram üzerinden ARM/DISARM gözlendi. Son 120 sn koşusunda 1,567 FPS, 22/22 heartbeat, 179/179 tampon iadesi ve 7/27 Telegram polling hatası görüldü. Cihaz HTTP, reset, watchdog veya brownout hatası oluşmadı. 2 FPS kriteri FAIL ve teknik mimar onayı bekliyor. [Uygulama ve sayaç ayrıntıları](PROGRESS.md#13-aralık-2026--sc-008-telegram-ve-uzaktan-kontrol)

### SC-008.3 fiziksel bağlantı kararı

Her iki modül ayrık tutulur. Aşağıdaki tablo kablolama onayı içermez. USB gücü kesilmişken modülün kimliği, pin yazıları ve ilgili kart hattı doğrulandıktan sonra yalnız bir modülle ilerlenir.

| Modül ucu | Koşullu bağlantı | Açık doğrulama |
| --- | --- | --- |
| PIR VCC | Doğrulanmış modül beslemesi | Standart HC-SR501 referansında 5 V kullanılır. Eldeki HW-416-B revizyonu ve dış uçların yönü açık. |
| PIR OUT | GPIO1 dijital giriş adayı | Referansta orta sinyal ucu. Gerçek kartta pin yönü, OUT seviyeleri, ortak toprak, enerjisiz ESP32'ye geri besleme ve Qwiic SDA paylaşımı açık. |
| PIR GND | Ortak GND | Ucun konumu doğrulanmalı. |
| Buzzer VCC | Doğrulanmış modül beslemesi | Kabul edilen gerilim, çalışma ve açılış akımı, aktif/pasif tip açık. |
| Buzzer I/O | GPIO14 aday kontrol hattı | Girişin eşikleri, akımı ve boşta seviyesi açık. I/O üzerinde 5 V pull-up varsa doğrudan GPIO bağlantısı yapılmaz. Reset sırasında LOW tetiklemeyi önleyecek devre doğrulanmalı. |
| Buzzer GND | Ortak GND | Modül pin etiketi ve yükün dönüş yolu doğrulanmalı. |

PIR doğrulanabilirse ilk koşu yalnız PIR ile yapılır. 60 sn stabilizasyonun ardından boş sahnede ham kenarlar ve üç ayrı kontrollü hareket kaydedilir. 10 sn yazılım ısınması ve 30 sn cooldown ayrı doğrulanır. Hareketsizken hızlı kenarlar, beklenmeyen reset veya ısınma yeniden görülürse test durdurulur. Önceki anormal geçişler filtreyle gizlenmez. `ARM + STANDALONE` durumunda ayrı hareket için tek Telegram JPEG'i beklenir. `AI_ACTIVE` modunda aynı PIR kenarı yerel alarm üretmemelidir.

Buzzer ayrı değerlendirilir. Elektriksel koşullar sağlanırsa açılışta sessizlik, 5 sn ses, DISARM ve `/sustur` ile erken kapanış ve alarm sırasında heartbeat kontrol edilir. Birleşik koşuya yalnız ayrı ayrı kabul edilen bileşenler girer. Bugünkü donanım doğrulaması **BLOCKED**. Teslim referansı, çevre birimleri devre dışı olan çalışan SC-008 imajıdır. [GPIO14 açılış kaydı](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf#page=18)

Mevcut imajın 122,943 sn regresyonu. Gerçek kamera ve Telegram `/durum` ile `/foto` çalıştı. 52 geçerli JPEG ve 56/56 tampon iadesi görüldü. İki snapshot zaman aşımı ile 17,171 sn heartbeat yanıt aralığı oluştu. 16 gönderilen heartbeat'in tamamı yanıtlandı. Son ölçüm `AI_ACTIVE` ve DISARM. Fiziksel PIR, sesli alarm, GPIO ve besleme doğrulaması **BLOCKED**. [SC-008.3 kayıtları](PROGRESS.md#13-aralık-2026--sc-0083-pir-ve-buzzer-incelemesi)

### SC-008.3-B MH-FMD tanılama hazırlığı

Fotoğraflardan `GND`, `I/O` ve `VCC` uçları belirlendi. Planlanan hatlar `GND → GND`, `I/O → GPIO14` ve `VCC → 3V3`. Bu eşleme koşulludur. Çalışan kamera GPIO haritasında GPIO14 kullanılmıyor ve GOOUUU referansında başlıkta yer alıyor. KSTK-1351 üzerindeki gerçek hattın elektriksel doğrulaması açık. MH-FMD işaretiyle satılan modüllerin besleme verileri çelişiyor. Bir satıcı 3,3–5 V, bir diğerinin aktif MH-FMD belgesi 3,5–5,5 V belirtiyor. Eldeki modülün 3,3 V beslemesi, I/O eşikleri ve çalışma akımı doğrulanmadı. [GOOUUU pin başlığı](https://github.com/profharris/GOOUUU_ESP32-S3-CAM/blob/main/README.md) · [MikroElectronic](https://www.mikroelec.com/product/300/mh-fmd-buzzer-low-level-trigger) · [Synacorp](https://synacorp.my/v3/en/index.php?controller=attachment&id_attachment=740#page=1)

`s3_buzzer_diagnostics`, USB-Serial/JTAG üzerinden 115200 baud'da satır sonlu `TEST` ve `STOP` alır. Başlatma sırasında GPIO14 çıkış sürücüsü açılmadan önce HIGH hazırlanır. `TEST` bir kez 1.000 ms LOW üretir ve etkin darbe sırasında gelen ek `TEST` komutları süreyi uzatmaz. Otomatik bitişte `DONE`, `STOP` ile erken bitişte `STOPPED` yazılır. Tanılama profili üretim uygulamasından ayrıdır.

1. Teknik mimar ve ayrı fiziksel yazma onayı sonrasında, buzzer ayrıkken kartın USB kimliği ve SC-008 geri dönüş imajının özeti doğrulanır. Yalnız uygulama alanına tanılama imajı yazılır. Seri port açıldığında `READY GPIO14 ACTIVE_LOW: TEST, STOP` beklenir. Komutsuz durumda GPIO14'ün HIGH kaldığı ve `TEST` ile tek LOW darbe ürettiği doğrulanır.
2. Modülü bağlamadan önce, bu varyantın 3,3 V besleme ve I/O uyumu ile açılışta güvenli kapalı durumu doğrulanır. Espressif, GPIO14'te güç verildiğinde tipik 60 µs LOW darbesi bildiriyor. Yazılımın HIGH ön yüklemesi, kod çalışmadan oluşan bu geçişi kapsamaz. Doğrulama tamamlanınca USB gücü kesilerek yalnız buzzer bağlanır. [ESP32-S3 veri sayfası](https://documentation.espressif.com/esp32_s3_datasheet_en.pdf#page=18)
3. Güç geri geldiğinde komutsuz sessizlik gözlenir. Sonra bir `TEST` gönderilir ve tek sesin yaklaşık bir saniye içinde bitmesi beklenir. Ayrı bir koşuda `TEST` ve darbe bitmeden `STOP` gönderilir. Sesin hemen kesildiği ve yeniden başlamadığı doğrulanır. Sürekli ses, anormal ısınma veya reset görülürse USB gücü kesilir. Test sona erince kart enerjisizken buzzer ayrılır ve doğrulanmış SC-008 uygulamasına dönülür.

Derleme **PASS**. İmaj başlığı 16 MiB Flash bildiriyor. Statik RAM 23.276 bayt, uygulama Flash kullanımı 301.057 bayt. Sahte Arduino ve GPIO ile altı masaüstü senaryosu geçti. Tanılama imajı SC-008.3-B-TEST kapsamında yalnız uygulama alanına yüklendi. SC-008 uygulama kopyasının SHA-256 özeti `F844135302F8A4171B8CC5FCC360204C140D82BE05AAB452572D08EBFB0124EC` ile eşleşiyor.

#### Bağlı MH-FMD için düzeltilen ses sonucu

| Kontrol | Sonuç |
| --- | --- |
| Seri `TEST` → `DONE` | **PASS** · COM6 üzerinden tek komut. Yanıt aralığı 1.000,6 ms. |
| Bir saniyelik duyulur uyarı | **FAIL** · Kullanıcı yalnız anlık bir tık duydu. Yaklaşık bir saniye süren ton oluşmadı. |
| GPIO14 dalga şekli ve 3,3 V uyumu | **BLOCKED** · Pin ve besleme ölçümü yapılmadı. |
| Fiziksel PWM denemesi | **PASS** · SC-008.3-B-PWM koşusunda yaklaşık bir saniye kesintisiz ton duyuldu. |

Sabit LOW ile yalnız geçiş anında tık duyulması pasif elemanla uyumlu. MH-FMD etiketiyle aktif ve pasif varyantlar satılıyor. 3,3 V altında çalışamayan bir aktif varyant veya yük altındaki besleme düşüşü de açık olasılıklar. `DONE` seri komutun tamamlanma zamanını gösterir. [Synacorp aktif ve pasif varyant belgesi](https://synacorp.my/v3/en/index.php?controller=attachment&id_attachment=740) · [3,3 V destekli pasif varyant](https://ssdielect.com/buzzer/5294-mh-fmd.html)

Mevcut `3V3 / GND / GPIO14` bağlantısında PWM, ancak eldeki varyantın 3,3 V beslemesi, yük akımı ve I/O uyumu doğrulanırsa kontrollü bir tanılama olarak uygundur. 2 kHz ve %50 görev döngülü kısa bir uyarı, iki pasif modül kaynağındaki frekans aralıklarının ortak noktasında başlangıç adayıdır. Düşük tetikleme için test dışında, `STOP` sonrasında ve zaman aşımında GPIO14 HIGH kalmalıdır. LEDC donanımı PWM üretimini ve durdurmada HIGH seviyesini destekler. PWM, 3,3 V besleme ve GPIO uyum kontrollerinin yerine geçmez. [Pasif varyant aralığı](https://ssdielect.com/buzzer/5294-mh-fmd.html) · [ESP32-S3 LEDC](https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-reference/peripherals/ledc.html#_CPPv49ledc_stop11ledc_mode_t14ledc_channel_t8uint32_t)

#### SC-008.3-B-PWM son deneme

- Aynı `s3_buzzer_diagnostics` profilinde `PWMTEST`, GPIO14'te 2 kHz ve %50 görev döngüsünü 1.000 ms uygular. Süre bitince veya `STOP` gelince LEDC durur ve çıkış HIGH olur. Etkin darbe yeni komutla uzamaz. Derleme ve altı masaüstü senaryosu geçti. [ESP32-S3 LEDC durdurma API'si](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32s3/api-reference/peripherals/ledc.html#_CPPv49ledc_stop11ledc_mode_t14ledc_channel_t8uint32_t)
- Kullanıcı VCC→3V3, GND→GND, I/O→GPIO14 ve PIR'ın ayrık olduğunu doğruladı. Modülün 3,3 V uyumu, yük akımı ve GPIO seviyeleri ölçülmedi. Kullanıcı bu elektriksel riski kabul ederek yalnız uygulama alanı yazımını ve tek fiziksel denemeyi onayladı. Besleme 3,3 V kaldı.
- İlk imajda LEDC çağrısı fade hizmeti bulunmadığı için PWM başlatamadı. `STOPPED` yanıtı alındı. Aynı profil, tek görevden `ledc_set_duty` ve `ledc_update_duty` çağıracak şekilde düzeltildi ve yeni kullanıcı onayıyla yalnız `0x10000` uygulama alanına yazıldı. Yazım özeti doğrulandı.
- **Fiziksel ses testi PASS.** Düzeltilmiş imajda bir `PWMTEST` gönderildi. `PWM_DONE` 1.001,1 ms sonra geldi. Kullanıcı yaklaşık bir saniye kesintisiz ton duydu. Seri hata görülmedi. Süre seri yanıta aittir. İşlevsel ses sonucu, elektriksel uyumu veya gerçek PWM dalga şeklini ölçmüş sayılmaz. SC-008 geri dönüş yedeği Git dışında korundu.

### SC-008.4 üretim buzzer'ı ve PIR hazırlığı

- Teknik mimar, GPIO14 ve 3,3 V beslemeyle alınan fiziksel PWM sonucunu işlevsel olarak onayladı. SC-008 Telegram üretim profili ile mevcut buzzer tanılama profili aynı LEDC sürücüsünü kullanıyor. GPIO14, 2 kHz ve %50 görev döngüsüyle sürülüyor. LOW tetikleme için alarm dışında ve duruşta GPIO14 HIGH tutuluyor. Kamera yapılandırmasındaki zamanlayıcı 0 ve kanal 0 korunurken buzzer zamanlayıcı 1 ve kanal 1'i kullanıyor. [ESP32-S3 LEDC](https://docs.espressif.com/projects/esp-idf/en/v6.1.1/esp32s3/api-reference/peripherals/ledc.html)
- Buzzer üretimde `DeviceIo` üzerinden mevcut mantıksal alarmı izler. Beş saniyelik süre mevcut alarm sayacıyla yönetilir. DISARM ve Telegram `/sustur` komutları aynı durum makinesi üzerinden buzzer'ı durdurur. LEDC hatasında sürücü GPIO14'ü HIGH seviyesine almaya çalışır ve sesli çıkışı devre dışı bırakır. Kamera, Telegram ve heartbeat işleyicileri kendi akışlarında çalışır.
- Elektriksel ölçüm, GPIO14 dalga şekli ve güç verildiği andaki geçiş doğrulaması yapılmadı. Beş saniyelik üretim alarmının, DISARM ve `/sustur` davranışlarının kart üzerinde doğrulanması fiziksel yükleme onayından sonraki adımdır. Karttaki tanılama imajına bu aşamada yazılmadı.
- PIR üretimde devre dışı. Bağlı HW-416-B koşusunda görülen 60 ham kenar ile sensörsüz pull-down koşusundaki sıfır kenar yeniden değerlendirildi. GPIO1 kart tarafında aday. Sensör üzerindeki VCC/GND yönü, GPIO1 hattının kullanımı ve OUT seviyeleri doğrulanmayı bekliyor. Kesin eşleme olmadan PIR beslenmez. Bağlantı teyidinden sonra mevcut `s3_pir_diagnostics` ve `s3_pir_diagnostics_pulldown` profilleri yeniden kullanılabilir. [Önceki GPIO1 deneyi](#sc-0064-c-fix-gpio1-boş-giriş-deneyi)

### SC-009 final sistem doğrulaması

- Üretim imajı ve SC-008 geri dönüş imajının SHA-256 ve ESP32-S3 imaj doğrulamaları geçti. COM6 üzerinden `0x10000` bölgesindeki 1.355.776 baytlık yazım alanı okundu ve karttaki veriyle eşleştirildi. Kullanıcı onayıyla yalnızca `0x10000` adresine 1.352.304 baytlık SC-008.4 uygulaması yazıldı ve geri okuma özeti eşleşti. Yedekler Git dışında tutulur.
- Açılışta OV3660 PID `0x3660`, 180° sensör yönü, 16 MiB Flash, 8 MiB PSRAM ve `pir=disabled buzzer=ready` görüldü. İlk açılışta IP alınamadı. Telefon erişim noktası yeniden başlatıldıktan sonra DHCP adresi alındı. Kimlik doğrulamalı 640×480 JPEG, FastAPI panel oturumu ve RTX 4060 üzerinde `cuda:0` doğrulandı.
- Bu kadrajda ayaklar görünmediği için varsayılan bölgenin fiziksel testi **BLOCKED**. Ayrı final arşivinde alt kenara uzanan geçici merkez poligonuyla yapılan gerçek çekimde üç ardışık ihlal karesi, mantıksal alarm, 640×480 işaretli JPEG, SQLite `APPLIED/SENT` satırı ve Telegram API kabulü doğrulandı. Kullanıcı işaretli fotoğrafın telefona ulaştığını ve yaklaşık beş saniyelik sesin kendiliğinden durduğunu teyit etti. Karttan alarmın etkin ve pasif olarak gözlendiği iki örnek arasında 5,11 saniye geçti. Sonra DISARM uygulandı ve varsayılan bölge geri yüklendi.
- PIR, GPIO14 gerilimi, PWM dalga şekli ve buzzer akımı için elektriksel kabul **BLOCKED**. Bu bölümdeki işitsel ve yazılımsal sonuçlar elektriksel ölçümün yerine geçmez.
- 120 saniyelik gerçek panel ölçümünde 224 geçerli AI karesi, 0 kare hatası, 340 başarılı cihaz HTTP isteği ve 24/24 paylaşılan panel JPEG'i görüldü. Hız 1,867 FPS, ortalama HTTP 231,67 ms, YOLO 9,48 ms ve uçtan uca 244,55 ms. Snapshot en fazla 1.577,43 ms sürdü. 23/23 heartbeat başarılı, yanıtlar arası en uzun boşluk 5,67 sn. Önceki testteki 15 sn aşımı bu koşuda gözlenmedi.
- Seri örneklerde 215/215 tampon iadesi, 121.776–180.484 bayt boş heap, 8.233.736–8.244.928 bayt boş PSRAM ve −40 ile −28 dBm RSSI görüldü. Beklenmeyen reset, watchdog ve brownout kaydı yok. Telegram 26 sorgunun 13'ünde hata kaydetti. 2 FPS ve hatasız Telegram sorgu sürekliliği **FAIL**.
- `/alarm_kapat` tekrarında kullanıcı komutu gönderdiğinde fiziksel ses kesildi ve cihaz alarmı kapatıp DISARM'a geçti. İlk alarm ve kapanış durum örnekleri arasında 2,46 saniye vardı. İlk deneme kullanıcı komutu gönderemeden süre dolduğu için sonuçsuzdu. FastAPI durdurulduğunda STANDALONE ilk kez son başarılı heartbeat yanıtından 15,05 saniye sonra gözlendi.
- STANDALONE denemesinde HTTP durum örnekleri DISARM → ARM → DISARM geçişlerini gösterdi. ARM sırasında yeni oturum açıldı ve DISARM sonrasında oturum temizlendi. PIR kapalı kaldı ve bu denemede otomatik hareket alarmı beklenmedi.
- Kullanıcı STANDALONE `/durum`, `/foto`, `/alarm_ac` ve `/alarm_kapat` işlemlerini telefonda doğruladı. Etkin alarmı Telegram `/sustur` ile erken kapatma kabulü **FAIL**. Son kontrollü denemede kullanıcı komutu gönderdi, ses yanıt gelmeden kapandı ve kart örnekleri arasında alarm 5,21 saniye açık kaldı. Örnekler, komutun sesi doğal süresinden önce kestiğini göstermedi. Native C++ SILENCE zamanlama ve kapatma testleri geçti.
- Ayrı USB güç kaynağına geçerken COM6 bilgisayardan kayboldu. Kart ağda tekrar erişilebilir olduktan sonra kimlik doğrulamalı 640×480 JPEG, STANDALONE, DISARM ve alarmın kapalı olduğu doğrulandı. Kullanıcı Telegram'da STANDALONE durum yanıtını ve gerçek fotoğrafı aldı. Bağımsız çalışma **PASS**. FastAPI aynı SQLite arşiviyle yeniden başlatıldığında kart ayrı güçteyken AI_ACTIVE ve DISARM doğrulandı. Son panel oturumunda gerçek kamera JPEG'i alındı.
