# SecureCam AI fiziksel donanım test planı

**Durum BLOCKED.** Sipariş verildi. Fiziksel kart, PCB sürümü ve pin haritası teslimat sonrası doğrulanacak. Bu belge gelecekteki kontrol sırasını kaydeder.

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
- Kesin kart şeması ile PCB sürümü uyuşmadan GPIO ataması ve bağlantı şeması yapmayın. Kamera, flash/PSRAM, USB ve başlangıç işlevleriyle çakışan pinleri üretici şemasından kontrol edin. [Pin ve donanım doğrulama kaydı](PINOUT.md)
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
