"""Builds the Turkish teacher report (one HTML for web + print). Charts are plain HTML rows."""
import sys
OUT = sys.argv[1]

def bars(rows, unit="%", mx=100):
    """rows: (label, value, class, note)"""
    h = '<div class="bars">'
    for lab, v, cls, note in rows:
        t = f"{v:.1f}".replace(".", ",")
        val = f"%{t}" if unit == "%" else f"{t} {unit}"
        h += f'<div class="br"><span class="bl">{lab}</span><span class="bt"><i class="{cls}" style="width:{max(v / mx * 100, .6):.1f}%"></i></span><span class="bv">{val}{" <small>" + note + "</small>" if note else ""}</span></div>'
    return h + "</div>"

def heat(head, rows):
    h = '<div class="scroll"><table class="num"><thead><tr>' + "".join(f"<th>{x}</th>" for x in head) + "</tr></thead><tbody>"
    for r in rows:
        base = r[1:]
        h += f"<tr><td>{r[0]}</td>"
        for i, v in enumerate(base):
            cls = ""
            if isinstance(v, tuple): v, cls = v
            h += f'<td class="r {cls}">{str(v).replace(".", ",")}</td>'
        h += "</tr>"
    return h + "</tbody></table></div>"

css = """
/* VOICE: sade, resmi danışman raporu. IDEA: soru ve cevap. PICTURE: ölçüm çubukları. COLOUR: beyaz, siyah, lacivert, kırmızı uyarı. TYPE: Hanken Grotesk. */
:root{color-scheme:light dark;--bg:light-dark(#fff,#171918);--ink:light-dark(#151515,#ecebe8);--mut:light-dark(#55585c,#a9adb2);--line:light-dark(#d8d8d4,#3a3d3f);--blue:light-dark(#0b5394,#6fa8e0);--red:light-dark(#b5382b,#e8796c);--gry:light-dark(#9a9d9f,#777b7e);--soft:light-dark(#f1f1ee,#222524);--ok:light-dark(#1f6b3a,#79c795)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Hanken Grotesk",system-ui,"Segoe UI",sans-serif;overflow-x:clip}
main{max-width:860px;margin:0 auto;padding:40px max(20px,4vw) 64px}
h1{font-size:34px;line-height:1.1;margin:0 0 10px;font-weight:600;text-wrap:balance}
h2{font-size:25px;line-height:1.2;margin:48px 0 12px;padding-top:14px;border-top:3px solid var(--ink);font-weight:600;text-wrap:balance}
h3{font-size:18px;margin:28px 0 6px;font-weight:600;text-wrap:balance}
p{margin:0 0 12px}ul,ol{margin:0 0 12px;padding-left:22px}li{margin-bottom:6px}
.meta,.cap{color:var(--mut);font-size:14px}.cap{margin-top:8px}
.ans{background:var(--soft);padding:16px 20px;margin:14px 0}.ans p:last-child,.ans ol:last-child,.ans ul:last-child{margin-bottom:0}
table{border-collapse:collapse;width:100%;font-size:14.5px;margin:6px 0 6px}
th,td{text-align:left;vertical-align:top;padding:7px 9px;border-bottom:1px solid var(--line)}
th{font-weight:600;border-bottom:2px solid var(--ink)}
.num td.r,.num th:not(:first-child){text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.bad{color:var(--red);font-weight:600}.ok{color:var(--ok);font-weight:600}
.scroll{overflow-x:auto}
.bars{margin:8px 0}.br{display:grid;grid-template-columns:minmax(0,210px) minmax(0,1fr) 132px;gap:10px;align-items:center;margin:5px 0;font-size:14.5px}
.bt{background:var(--soft);height:18px;display:block}.bt i{display:block;height:18px;background:var(--blue)}.bt i.g{background:var(--gry)}.bt i.x{background:var(--red)}
.bv{font-variant-numeric:tabular-nums;font-weight:600}.bv small{font-weight:400;color:var(--mut)}
.bh{font-weight:600;margin:12px 0 2px;font-size:14.5px}
figure{margin:16px 0 20px}
a{color:var(--blue);overflow-wrap:anywhere}
@media(max-width:600px){h1{font-size:28px}table{font-size:13px}.br{grid-template-columns:1fr 96px}.bl{grid-column:1/-1}
.stack thead{display:none}.stack tr{display:block;padding:10px 0;border-bottom:1px solid var(--line)}.stack td{display:block;border:0;padding:2px 0}.stack td:first-child{font-weight:600}}
@page{size:A4;margin:16mm 16mm}
@media print{:root{color-scheme:light}body{font-size:11.5pt;-webkit-print-color-adjust:exact;print-color-adjust:exact}main{max-width:none;padding:0}
table{font-size:10.5pt}h2{break-before:page;margin-top:0}h2.keep{break-before:auto;margin-top:30px}
figure,table,tr,li,p,.ans,.br,.bars{break-inside:avoid}h2,h3,.bh,.lead{break-after:avoid}.cap{break-before:avoid}.scroll{overflow:visible}}
"""

body = f"""
<main>
<h1>Düğümde hangi veriyi tutuyoruz, başarıyı nasıl ölçüyoruz, yeni olan ne?</h1>
<p class="meta">BM495 danışman raporu, 10 Aralık 2026. Barış Yaman, Tolga Seymen, Yakup Karataş. Danışman: Öğr. Gör. Dr. Muhammet Ünal</p>

<p>Son toplantıda sorduğunuz üç soruyu cevaplamak için ns-3.47 üzerinde yeni testler yaptık. Daha önce kullanmadığımız tohumlarla @@RUNS@@ koşu tamamlandı.</p>

<div class="ans">
<p><b>1. Hangi veri?</b> Her düğüm, komşusu için dört bilgi tutmalı: hedefe yakınlık, güven, bağlantı kalitesi ve kuyruk. Bunlara kalan enerji eklenmeli. Bu veri ağı çökertmiyor; ağı çökerten, mesajı büyütmek veya çok sık göndermek.</p>
<p><b>2. Başarı ölçütü ne?</b> On ölçüt öneriyoruz. Bugünkü sistem altısını karşılıyor, dördünü karşılamıyor.</p>
<p><b>3. Yeni olan ne?</b> Yeni olan, yöntemlerin birleşimi: bulanık kurallar, çok ajanlı öğrenmenin (MAPPO) karar katmanının içinde ve güven bilgisiyle çalışıyor. Parçaların her biri literatürde var; üçünü MANET yönlendirmede birleştiren bir yayın bulamadık.</p>
</div>

<h2>Soru 1. Düğüm hangi veriyi tutmalı?</h2>
<h3>Bugün tutulan veri ve kararımız</h3>
<p>Bir düğüm, komşusunu iki yoldan tanıyor: komşunun saniyede bir yayınladığı HELLO mesajından ve kendi dinlemesinden. Her veriyi tek tek gizleyip teslim oranının ne kadar düştüğünü ölçtük.</p>
<table class="stack">
<thead><tr><th>Veri</th><th>Nereden geliyor</th><th>Bulanık mantıkta ne işe yarıyor</th><th>Karar</th></tr></thead><tbody>
<tr><td>Hedefe yakınlık</td><td>HELLO mesajı</td><td>Uygunluk: hedefe yaklaştırıyor mu</td><td class="ok">Tut (zorunlu)</td></tr>
<tr><td>Güven skoru ve kanıt miktarı</td><td>Kendi dinlemesi</td><td>Risk: paketleri gerçekten iletiyor mu</td><td class="ok">Tut (zorunlu)</td></tr>
<tr><td>Bağlantı kalitesi (PRR)</td><td>HELLO sayımı</td><td>Uygunluk ve risk</td><td class="ok">Tut</td></tr>
<tr><td>Kuyruk doluluğu</td><td>HELLO mesajı</td><td>Uygunluk: komşu tıkalı mı</td><td class="ok">Tut</td></tr>
<tr><td>Kalan enerji</td><td>Bugün komşuya gönderilmiyor</td><td>Henüz yok</td><td class="bad">Ekle</td></tr>
<tr><td>RSSI, hız, kendi enerjisi, gönderim gücü</td><td>Radyo ve düğüm</td><td>Hiçbiri; kararda okunmuyor</td><td>Karar verisinden çıkar</td></tr>
<tr><td>Gidiş-dönüş süresi (RTT), paket aciliyeti</td><td>ns-3'te ölçülmüyor</td><td>Model hep aynı sabit değeri görüyor</td><td class="bad">Ölç veya çıkar</td></tr>
</tbody></table>

<figure>
<p class="bh">Veriyi gizlersek teslim oranı (%) ne oluyor?</p>
{heat(["Gizlenen veri", "Blackhole, elmas ağ", "800 kbps yük", "Hızlı hareket", "20 düğüm"], [
 ["Hiçbiri (bugünkü sistem)", 82.6, 97.1, 78.8, 99.8],
 ["Hedefe yakınlık", 82.6, (48.3, "bad"), (60.4, "bad"), (3.8, "bad")],
 ["Güven", (23.5, "bad"), 92.5, 83.2, 99.4],
 ["Bağlantı kalitesi", 82.6, 94.4, 77.5, 99.9],
 ["Kuyruk", 82.6, 96.0, 78.8, 99.8],
 ["RSSI, hız, enerji, gönderim gücü", 82.6, 97.1, 78.8, 99.8]])}
<p class="cap"><b>Tablo 1.</b> 10 tohumun ortalaması. Kırmızı: anlamlı düşüş (eşleştirilmiş işaret testi, p &lt; 0,05). Bağlantı ve kuyruk için fark küçük ve anlamlı değil. Hızlı harekette standart sapma 18 puan olduğu için güvenin 83,2'ye çıkması da anlamlı değil.</p>
</figure>

<h3>Bu veri ağı çökertir mi?</h3>
<p>Bugünkü haliyle hayır. Çökme, veriyi gereğinden büyük veya gereğinden sık gönderince başlıyor.</p>
<figure>
<p class="bh">HELLO mesajını büyütürsek (10 düğüm)</p>
{bars([("Bugünkü mesaj, 380 bayt", 100, "", ""), ("886 bayt", 100, "", ""), ("1.881 bayt", 98.3, "", ""), ("4.351 bayt", 88.4, "g", ""), ("10.231 bayt", 16.9, "x", "çöktü")])}
<p class="bh">HELLO mesajını sık gönderirsek (30 düğüm, hepsi yakın)</p>
{bars([("2 saniyede bir", 97.6, "", ""), ("1 saniyede bir (bugün)", 97.8, "", ""), ("0,5 saniyede bir", 96.9, "", ""), ("0,2 saniyede bir", 7.8, "x", "çöktü"), ("0,1 saniyede bir", 0.1, "x", "çöktü")])}
<p class="cap"><b>Şekil 1.</b> Teslim oranı, 5 tohum. Çöken durumda HELLO trafiği tek başına 1,5 Mbps'e ulaşıyor, yani 6 Mbps'lik kanalın dörtte birine. 0,6 Mbps'te (kanalın %10'u) ağ hâlâ çalışıyordu.</p>
</figure>
<ul>
<li><b>Gönderim sıklığı:</b> 1 saniye doğru seçim. Hızlı harekette 2 saniyeye çıkınca teslim oranı %78,8'den %66,2'ye iniyor; 0,5 saniyeye inmek kazandırmıyor (%76,9).</li>
<li><b>Boyut sınırı:</b> Mesaj 1.472 baytı geçince birden çok çerçeveye bölünüyor ve tek parça kaybolunca hepsi kayboluyor. Hesabımıza göre bugünkü JSON biçiminde bu sınır yaklaşık 29 komşu. Aynı bilgi ikili (binary) biçimde gönderilirse 10 komşuda 689 bayt yerine yaklaşık 80 bayt tutar.</li>
<li><b>Uzun süreli güven kaydı:</b> Güven bilgisini 5 saniye yerine uzun süre saklamayı da denedik. Teslim oranını iyileştirmedi, bu yüzden daha fazla veri tutmayı önermiyoruz.</li>
</ul>

<h3>Bu veri ezberlemeye (overfitting) yol açıyor mu?</h3>
<p>Fuzzy-MAPPO için buna dair bir işaret görmedik: 5 düğümlü ortamda eğitilen model, 10 farklı yerleşimde 10, 20, 30 ve 50 düğüme çıkınca da %100 teslim etti (sabit ve saldırısız ağda; kolay bir sınama). Ancak ilk yöntemimiz MAPPO v1 düğüm numarasını da girdi olarak kullanıyordu. Bu, ezberlemeye açık bir veri; Fuzzy-MAPPO'da yok.</p>
<div class="ans"><p><b>Önceki raporumuzda bir düzeltme.</b> Kasım'da “MAPPO v1 elmas ağda daha iyi” demiştik. Saldırganı yalnızca 1 numaralı düğümde denemiştik. Saldırganı 2 numaraya alınca sonuç tersine döndü: Fuzzy-MAPPO %100, MAPPO v1 %89. İki konumun ortalaması neredeyse eşit (%91,3 ve %91,1). Yani eski fark, yöntemin değil deney düzeninin sonucuydu. O tablodaki ±0,0 sapma da aynı koşunun tekrarlanmasından geliyordu.</p></div>

<h3>Güven ve sürdürülebilirlik için yeterli mi?</h3>
<p>İki eksik bulduk ve ikisini de denedik.</p>
<figure>
<p class="bh">Sürdürülebilirlik: yol üzerindeki komşunun pili bitiyor</p>
{bars([("Bugünkü veri", 86.2, "g", ""), ("Komşunun enerjisi eklenince", 100, "", "")])}
<p class="bh">Güven: saldırgan paketlerin yarısını atıyor (Grayhole)</p>
{bars([("Bugünkü güven hesabı", 80.9, "g", ""), ("Düzeltilmiş güven hesabı", 92.6, "", "")])}
<p class="cap"><b>Şekil 2.</b> Teslim oranı, 10 tohum, elmas ağ. Üstte pili bitmek üzere olan komşu 1 numarada; 2 numarada olduğunda iki yöntem de %100. Altta saldırganın iki konumunun ortalaması.</p>
</figure>
<ul>
<li><b>Enerji:</b> HELLO mesajına tek bir sayı eklemek yetiyor. Deneyde bu bilgiyi düğümlere saniyede bir verdik; HELLO protokolüne henüz eklemedik.</li>
<li><b>Güven:</b> Bugünkü hesap, duyulmayan bir iletimi dörtte bir ağırlıkla sayıyor. Bu yüzden paketlerin yarısını atan düğüm bile 0,70 güven alıyor. Ağırlığı geri hesaplayınca Grayhole yakalanıyor.</li>
<li><b>Bedeli:</b> Düzeltme, yoğun trafikte dürüst düğümlerin yanlış alarm oranını %2,9'dan %8,0'a çıkarıyor. Paketlerin yalnızca dörtte birini atan saldırganı da yakalayamıyor. Bu yüzden henüz ana sisteme almadık.</li>
<li><b>Veriyle çözülmeyen durum:</b> Bazı 10 düğümlü ağlarda saldırgan fark edildi ama teslim oranı saldırı sırasında %0'da kaldı. Nedeni, hedefe yaklaştıran tek komşunun saldırgan olması ve kuralımızın yana doğru yol aramaması.</li>
</ul>

<h2>Soru 2. Projenin başarısını nasıl ölçeceğiz?</h2>
<p>SRS'te sayısal hedef yoktu. Ölçütleri MANET değerlendirmesi için yazılmış RFC 2501'deki başlıklara (teslim, gecikme, verimlilik, ölçek) dayandırdık ve projemizin konusu olan güvenlik ile sürdürülebilirliği ekledik.</p>
<table class="stack">
<thead><tr><th>Ölçüt</th><th>Hedef</th><th>Bugün</th><th>Sonuç</th></tr></thead><tbody>
<tr><td>1. Teslim oranı (saldırısız, sabit ağ)</td><td>en az %95</td><td>%97,1 (800 kbps yükte)</td><td class="ok">Karşılıyor</td></tr>
<tr><td>2. Gecikme</td><td>en çok 150 ms</td><td>86 ms (800 kbps yükte)</td><td class="ok">Karşılıyor</td></tr>
<tr><td>3. Ölçeklenme</td><td>50 düğümde en az %95</td><td>%100</td><td class="ok">Karşılıyor</td></tr>
<tr><td>4. Kontrol yükü</td><td>kanalın en çok %10'u</td><td>%4,5 (30 yakın düğüm)</td><td class="ok">Karşılıyor</td></tr>
<tr><td>5. Karar süresi</td><td>en çok 10 ms</td><td>0,095 ms</td><td class="ok">Karşılıyor</td></tr>
<tr><td>6. Blackhole altında teslim</td><td>en az %90</td><td>%91,3</td><td class="ok">Karşılıyor</td></tr>
<tr><td>7. Grayhole altında teslim</td><td>en az %90</td><td>%80,9 (düzeltmeyle %92,6)</td><td class="bad">Karşılamıyor</td></tr>
<tr><td>8. Yanlış alarm</td><td>en çok %5</td><td>%2,9; saldırı varken %5,4</td><td class="bad">Karşılamıyor</td></tr>
<tr><td>9. Sürdürülebilirlik (pili biten komşu)</td><td>en az %95</td><td>%86,2 (enerji verisiyle %100)</td><td class="bad">Karşılamıyor</td></tr>
<tr><td>10. Öğrenmenin katkısı</td><td>yalnız bulanık mantıktan anlamlı olarak iyi (p &lt; 0,05)</td><td>800 kbps'de +5,9 puan, p = 0,125</td><td class="bad">Karşılamıyor</td></tr>
</tbody></table>
<p class="cap"><b>Tablo 2.</b> 6 ve 7, saldırganın elmas ağdaki iki konumunun ortalaması; 7'de saldırgan paketlerin yarısını atıyor. 5 numara Kasım ölçümü. Hızlı hareketi (2,5–5 m/s) hedefe bağlamadık: %78,8 (±18) sonucu henüz çok değişken.</p>
<div class="ans"><p><b>Başarının özeti.</b> Proje, saldırı altında teslim oranını koruyor (6, 7), bunu dürüst düğümleri suçlamadan yapıyor (8) ve öğrenme bulanık mantığa ölçülebilir bir katkı sağlıyorsa (10) başarılıdır. Diğer ölçütler, bunu yaparken ağa zarar vermediğimizi gösterir.</p>
<p><b>Sizden onay istediğimiz nokta:</b> Hedefleri sonuçları gördükten sonra yazdık. Onaylarsanız hedefleri donduracağız ve son değerlendirmeyi hiç kullanılmamış tohumlarla yapacağız.</p></div>

<h2>Soru 3. Önceki çalışmalardan farkımız ne?</h2>
<table class="stack">
<thead><tr><th>Çalışma</th><th>Bulanık mantık</th><th>Öğrenme</th><th>Güven / saldırı</th><th>Bizden farkı</th></tr></thead><tbody>
<tr><td><a href="https://doi.org/10.3390/electronics9040576">FQ-AGO (2020)</a></td><td>Var</td><td>Q-learning</td><td>Yok</td><td>Güvenlik yok; öğrenme tablo tabanlı</td></tr>
<tr><td><a href="https://arxiv.org/abs/2111.15013">DeepCQ+ (2021)</a></td><td>Yok</td><td>Çok ajanlı PPO</td><td>Yok</td><td>Öğrenme bize en yakın; bulanık mantık ve güven yok</td></tr>
<tr><td><a href="https://doi.org/10.3233/jifs-232003">FQ-SPM (2024)</a></td><td>Var</td><td>Q-learning</td><td>Sinkhole</td><td>Derin ve çok ajanlı öğrenme yok</td></tr>
<tr><td><a href="https://doi.org/10.1007/s10586-025-05381-2">ANF-TBR (2025)</a></td><td>ANFIS</td><td>Yok</td><td>Blackhole, Sinkhole</td><td>ANFIS yalnızca güven hesaplıyor; IoT ağı</td></tr>
<tr><td><a href="https://arxiv.org/abs/2507.01039">ANFIS + PPO (2025)</a></td><td>ANFIS</td><td>PPO, tek ajan</td><td>Yok</td><td>Karar modeli bize en yakın; ağ değil, CartPole problemi</td></tr>
<tr><td><a href="https://arxiv.org/abs/2508.00938">Güvenli İHA yönlendirme (2025)</a></td><td>Yok</td><td>Çok ajanlı DQN</td><td>Blokzincirle güven</td><td>Bulanık mantık yok; blokzincir yükü var</td></tr>
<tr><td><a href="https://doi.org/10.70388/ijabs250167">AI-AODV (2026)</a></td><td>Var</td><td>Q-learning</td><td>Blackhole</td><td>Fikir olarak en yakın; ANFIS ve çok ajanlı öğrenme yok</td></tr>
<tr><td><b>Bizim çalışma</b></td><td><b>Mamdani + ANFIS</b></td><td><b>MAPPO</b></td><td><b>Blackhole, Grayhole</b></td><td><b>Üçü aynı karar katmanında</b></td></tr>
</tbody></table>
<p class="cap"><b>Tablo 3.</b> Karşılaştırma, yayınların özet ve tanıtım bilgilerine dayanıyor; tam metinleri tez yazımında okuyacağız. Sayıları yan yana koymadık, çünkü simülatörler ve ağlar farklı.</p>

<h3>Yeni olan algoritma mı, yöntem mi?</h3>
<ul>
<li><b>Algoritma yeni değil:</b> MAPPO, ANFIS, Mamdani ve Beta güven hesabı bilinen yöntemler. Yeni bir öğrenme algoritması bulduğumuzu söylemiyoruz.</li>
<li><b>Yöntem (mimari) yeni:</b> İncelediğimiz çalışmaların çoğunda bulanık mantık, öğrenmenin dışında bir ön işlem. Bizde öğrenen modelin kendisi 27 bulanık kuraldan oluşuyor; ayrıca bir bulanık risk kapısı, güveni düşük komşunun seçilme puanını doğrudan düşürüyor. Her düğüm yalnızca kendi gözlemiyle karar veriyor.</li>
<li><b>Ölçüm katkısı:</b> Düğümde tutulan her verinin hem yararını hem ağa maliyetini tek tek ölçtük.</li>
</ul>
<div class="ans"><p><b>Tek cümleyle:</b> Bulanık kuralları, çok ajanlı pekiştirmeli öğrenmenin içine yerleştirip komşu güveniyle birleştiren, dağıtık bir MANET yönlendirme yöntemi.</p>
<p><b>Henüz kanıtlayamadığımız:</b> Testlerin çoğunda Fuzzy-MAPPO ile yalnız bulanık mantık aynı sonucu verdi. Fark yoğun trafikte görülüyor ama istatistiksel olarak kesin değil. Özgünlüğü savunmak için ölçüt 10'u karşılamamız gerekiyor.</p></div>

<h2 class="keep">Sonraki adımlar</h2>
<ol>
<li>Kalan enerjiyi HELLO mesajına eklemek ve mesajı ikili biçime çevirmek.</li>
<li>Düzeltilmiş güven hesabını, yanlış alarmı %5'in altında tutacak biçimde ana sisteme almak.</li>
<li>Saldırgan tek ileri komşuysa yana doğru yol aramaya izin vermek.</li>
<li>RTT ve aciliyeti gerçekten ölçüp modeli ns-3'te yeniden eğitmek; ölçüt 10'u sınamak.</li>
</ol>

<h3>Testler nasıl yapıldı</h3>
<p class="meta">ns-3.47, 802.11g, 6 Mbps, 80 m menzil, 30 saniye. Beş test grubu: veri gizleme (420 koşu), güven ve saldırı (1.540), enerji (80), ölçek (230), kontrol yükü (200). Kontrol yükü grubunda 70 koşu ağdan değil, test programımızdaki 1 MB mesaj sınırından dolayı yarıda kaldı; sınırı kaldırıp gerekli olanları tekrarladık. Sahte yol ilanı gibi saldırılar ns-3'te hâlâ yok; AODV ve OLSR saldırı altında sınanamıyor. Ölçüt kaynağı: <a href="https://www.rfc-editor.org/rfc/rfc2501">RFC 2501</a>; gecikme hedefi: ITU-T G.114.</p>
</main>
"""
import json, glob, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
n = sum('"error"' not in l for f in glob.glob(D + "/*.jsonl") for l in open(f))
body = body.replace("@@RUNS@@", f"{n:,}".replace(",", "."))
font = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400;600;700&display=swap">'
html = f'<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Veri, ölçüt ve özgünlük raporu</title><meta name="claude:search" content="MANET bitirme projesi danışman raporu: düğümde tutulan veriler, başarı ölçütleri ve önceki çalışmalardan fark. Tablolar ve ölçüm çubukları içeren okuma sayfası.">{font}<style>{css}</style></head><body>{body}</body></html>'
open(OUT, "w", encoding="utf-8").write(html); print("runs", n)
