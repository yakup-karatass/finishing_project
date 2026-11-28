"use strict";
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "..");
const resultPath = path.join(root, "results", "attack_matrix_runs.json");
if (!fs.existsSync(resultPath)) throw new Error("Run npm run summarize:attacks first.");
const { summary, runs } = JSON.parse(fs.readFileSync(resultPath, "utf8"));
if (summary.length !== 42 || summary.some(x => x.repeats !== 3) || runs.length !== 126) throw new Error("Expected 42 complete cells and 126 runs.");
const arch = { fuzzy_main: "A1 - Ana mimariye sadık", fuzzy_compact: "A2 - Kompakt komşu özeti", fuzzy_geo: "A3 - Coğrafi ilerleme" };
const attack = { none: "Temiz taban", blackhole: "Blackhole", grayhole: "Greyhole", sinkhole: "Sinkhole", wormhole: "Wormhole", flooding: "Flooding", ddos: "DDoS" };
const order = ["fuzzy_main", "fuzzy_compact", "fuzzy_geo"], policies = ["fuzzy_only", "mappo"], attacks = ["none", "blackhole", "grayhole", "sinkhole", "wormhole", "flooding", "ddos"];
const fmt = (x, d=1) => Number.isFinite(x) ? x.toFixed(d) : "-";
const pct = x => Number.isFinite(x) ? (100*x).toFixed(1)+"%" : "-";
const get = (a,p,t) => summary.find(r => r.architecture===a && r.policy===p && r.attack===t);
const table = (heads, rows) => "| "+heads.join(" | ")+" |\n|"+heads.map(()=>"---").join("|")+"|\n"+rows.map(r=>"| "+r.join(" | ")+" |").join("\n")+"\n";
const diagram = `## Üç mimarinin karar akışları

Üç seçeneğin tamamında Security Mamdani saldırı/güven riskini, Network Mamdani link ve trafik uygunluğunu üretir. Rota keşfi geçerli next-hop adaylarını sağlar. Politika katmanı Fuzzy-only veya eğitilmiş MAPPO'dur.

### A1 - Ana mimariye sadık

Yerel PRR/RTT + komşu queue EWMA + yerel Beta trust/tutarlılık → Security Mamdani risk + Network Mamdani uygunluğu → AODV-benzeri aday keşfi ve döngü/tazelik filtresi → Fuzzy-only veya MAPPO yerel aktörü → next-hop → ACK/PRR geri besleme.

### A2 - Kompakt komşu özeti

Ölçümler → yuvarlanmış/quantize PRR-RTT, queue EWMA, güven özeti ve ölçüm yaşı → aynı iki Mamdani FIS → aday next-hop'lar → Fuzzy-only veya MAPPO → iletim ve özet yenileme.

### A3 - Coğrafi ilerleme

Yerel ölçümler + komşu koordinat ilanı + hedef koordinatı → aynı iki Mamdani FIS; Network FIS'e geometrik ilerleme eklenir → erişilebilir adaylar → Fuzzy-only veya MAPPO → iletim/ACK.

> Koordinatlar testte sabit sanal topoloji girdileridir; GPS ölçümü değildir. A3'ün Sinkhole davranışı bu varsayımla sınırlıdır.
`;
const method = `## Test ortamı ve teknoloji

| Başlık | Uygulama |
|---|---|
| Düğümler ve ağ | Docker Compose ile beş Linux konteyneri; Node.js 24 süreçleri; gerçek UDP soketleri ve Linux ağ yığını |
| Topoloji | Kaynak 1, hedef 5; yollar 1-2-4-5 ve 1-3-4-5; Wormhole'da 2-5 overlay kestirmesi |
| Bulanık mantık | Her varyantta Mamdani Security ve Network FIS; üyelik kümeleri, MIN/MAX kural bileşimi ve centroid durulaştırma |
| Politikalar | Fuzzy-only ve eğitilmiş MAPPO aktörü; aynı FIS katmanı korunur |
| Deney planı | 3 mimari × 2 politika × 7 koşul × 3 tekrar = 126 adet, her biri 20 saniyelik koşu |
| Trafik/metric | Meşru trafik 5 paket/s; tüm koşular M2: PRR/RTT ve queue EWMA |
| Metrikler | Hedef düğümde tekilleştirilmiş meşru teslim / kaynak üretimi PDR (ACK sayacı ayrıca saklanır), meşru akış mean/p95 gecikme, kontrol uygulama baytı/s, komşu state boyutu, risk F1/recall/FPR, saldırı davranışı oranı |
| Bu deneyde kullanılmayan teknoloji | C++20, Python/PyTorch ve ns-3 bu saldırı matrisinde test edilmedi; SRS hedef önerileridir |

Literatür eşlemesi: Blackhole/Greyhole ve Sinkhole/Wormhole/Flooding paylaşılan Türkçe literatür taramasının 2.4.2-2.4.3 bölümlerinde, DDoS ise güvenli çok yollu yönlendirme kısmında yer alır.

### Saldırı davranışlarının ölçüm tanımı

| Koşul | Test davranışı | Saldırı etkisi oranı |
|---|---|---|
| Blackhole | Node 2 sahte çekici rota yanıtı yollar, üstünden geçen veriyi düşürür | Kara delik tarafından alınan paketlerde düşürülen pay |
| Greyhole | Node 2 iletilen paketin deterministik %50'sini düşürür | Saldırganın aldığı paketlerde düşürülen pay |
| Sinkhole | Node 2 yanlış iyi queue/link/konum ilan eder, paketi iletir | Kaynağın saldırganı next-hop seçme payı |
| Wormhole | Node 2-5 arasında yapılandırılmış mantıksal tünel/overlay kısa yolu | Tünelden geçen meşru paketlerin payı |
| Flooding | Node 2 sınırlı hızda RREQ ve veri üretir | Enjekte edilen veri paketlerinin hedefe teslim payı |
| DDoS | Node 2, 3, 4 aynı sınırlı hızda trafik üretir | Enjekte edilen veri paketlerinin hedefe teslim payı |
`;
let performanceRows=[];
for(const a of order) for(const p of policies) for(const t of attacks){
 const r=get(a,p,t); if(!r) throw new Error(`Missing ${a}/${p}/${t}`);
 const delay=r.meanDelayMsMean==null?"-":fmt(r.meanDelayMsMean)+" / "+fmt(r.p95DelayMsMean);
 performanceRows.push([arch[a],p,attack[t],pct(r.pdrMean)+" ["+pct(r.pdrMin)+"-"+pct(r.pdrMax)+"]",delay,fmt(r.pdrDeltaVsBenignPp),fmt(r.controlBytesPerSecondMean,0)+" ("+fmt(r.controlOverheadDeltaVsBenignPct)+"%)",fmt(r.stateBytesTotalMean,0)+" / "+fmt(r.maxNodeStateBytesMean,0)]);
}
let performance = `### Saldırıya göre meşru akış performansı

Her hücrede üç tekrarın ortalama PDR'si ve min-max aralığı vardır. Gecikme sütunu mean/p95 ms'dir. Kontrol sütunu application-level B/s ve aynı mimari/politikanın temiz tabanına göre yüzde değişimdir. State sütunu toplam komşu state / en büyük düğüm state baytı. Gecikme saldırı verisi hariç meşru hedef trafiğinden hesaplanmıştır.

`+table(["Mimari","Politika","Koşul","PDR ort. [min-max]","Mean / p95 ms","Temiz tabana PDR farkı (puan)","Kontrol B/s (fark %)","Toplam / max state B"],performanceRows);
let detectionRows=[];
for(const a of order) for(const p of policies) for(const t of attacks.filter(x=>x!=="none")){
 const r=get(a,p,t); const kind=t==="blackhole"||t==="grayhole"?"Atılan pay":t==="sinkhole"?"Next-hop seçimi":t==="wormhole"?"Tünel kullanımı":"Saldırı verisi teslimi"; const effect=t==="sinkhole"?r.attackerSelectionRateMean:r.attackSuccessRateMean;
 detectionRows.push([arch[a],p,attack[t],pct(r.detF1Mean),pct(r.detRecallMean),pct(r.falsePositiveRateMean),pct(effect)+" ("+kind+")"]);
}
let overviewRows=[];
for(const t of attacks.filter(x=>x!=="none")){
 const rs=summary.filter(r=>r.attack===t),lo=rs.reduce((x,y)=>y.pdrMean<x.pdrMean?y:x),pmin=Math.min(...rs.map(r=>r.pdrMean)),pmax=Math.max(...rs.map(r=>r.pdrMean)),omin=Math.min(...rs.map(r=>r.controlOverheadDeltaVsBenignPct)),omax=Math.max(...rs.map(r=>r.controlOverheadDeltaVsBenignPct)),fmin=Math.min(...rs.map(r=>r.detF1Mean)),fmax=Math.max(...rs.map(r=>r.detF1Mean));
 overviewRows.push([attack[t],pct(pmin)+" - "+pct(pmax),arch[lo.architecture]+" / "+lo.policy+" ("+pct(lo.pdrMean)+")",fmt(omin)+"% - "+fmt(omax)+"%",pct(fmin)+" - "+pct(fmax)]);
}
const observed=`
### Saldırı türlerine göre toplu bulgu

Her aralık üç mimari ve iki politika hücresinden gelir. Saldırı etkisi paydaları farklı tanımlandığı için birbirleriyle kıyaslanamaz.

`+table(["Saldırı","PDR min-max","En düşük PDR hücresi","Kontrol yükü farkı min-max","Risk F1 min-max"],overviewRows);
const interpretation=`

## Sonuçların yorumu

- Blackhole meşru PDR’yi altı hücrede 28,6%-76,1% aralığına düşürdü. Saldırgan düğüme ulaşan paketlerin düşürülme payı %100’dür. Security FIS risk F1 hücreye göre değişse de seçim yolunda sert next-hop engeli yoktur; yüksek F1 otomatik korunma anlamına gelmez.
- Greyhole, saldırgana yönlenen paketin yaklaşık yarısını düşürdü; meşru PDR 64,3%-83,2% oldu. FIS risk F1 hücrelerinin çoğunda düşük kaldı; ACK/PRR trust ve tutarlılık kanıtı iyileştirilmelidir.
- Sinkhole koşullarında saldırgan next-hop olarak 15,2%-47,9% aralığında seçildi; meşru PDR 88,5%-97,4% idi. FIS risk işaretlemesi çoğu hücrede sıfır veya düşük. Kod yolundaki rapor tutarlılığı yön/sahiplik sorunu nedeniyle bu bulgu tanısaldır.
- Wormhole koşulunda tünel kullanımı 79,2%-99,3% aralığındaydı; meşru PDR 89,4%-98,9% oldu. Yüksek PDR tespit başarısını göstermez. Tünel fiziksel radyo tüneli değil, graf overlay bağlantısıdır.
- Flooding’de meşru PDR 97,0%-98,5% seviyesinde kaldı; kontrol uygulama trafiği temiz tabana göre 108,5%-116,5% arttı. Belirgin etki PDR kaybından çok kontrol düzlemi overhead’idir.
- DDoS’ta meşru PDR 97,4%-99,6% iken kontrol trafiği temiz tabana göre 315,9%-328,4% arttı. A1, architecture.md akışına en doğrudan uyumlu referanstır; ancak bütün saldırılarda ölçüm tablosunun kazananı değildir. A2 ve A3 bazı koşullarda daha yüksek PDR verir. Üç tekrar aralığı ve deney sınırları nedeniyle tek saldırı sonucuyla genel kazanan ilan edilmemelidir.
- M2 saldırı matrisinde sabit kullanıldığı için bu rapor M1-M5 paketlerini saldırı dayanımı açısından kıyaslamaz. A1 + M2, SRS'de kontrol edilebilir başlangıç seçimi; A2 ve A3 ise alternatifler olarak tutulmalıdır.
`;
const securityTable = `## Saldırı risk tanı sonuçları

Precision/recall/F1 ve FPR, FIS risk çıktısının 0,60 eşiği ile sonradan sınıflandırılmasıdır. Bu eşik testte next-hop'ı otomatik engellemez. Saldırı başarı metriği tür başına farklıdır.

`+table(["Mimari","Politika","Saldırı","Risk F1","Recall","FPR","Saldırı etkisi başarı oranı"],detectionRows);
const decisions=`

## SRS için öneriler

| Karar | Öneri | Deneyin söylediği / kanıt sınırı |
|---|---|---|
| Referans mimari | A1, ana mimariye sadık çift Mamdani ve yerel karar | Mimari uyumu en yüksek; attack-matrix genel performans şampiyonu olduğu iddia edilmiyor |
| Metrik paketi | M2: PRR/RTT + queue EWMA | Bu saldırı matrisinde sabit kaldı; overhead ile link/kuyruk sinyalini dengeler |
| Komşu telemetrisi | Link PRR/ETX, RTT/yaş, queue EWMA, seq/version ve dar trust özeti | Ham geçmiş ve bütün düğüm telemetrisi taşımadan gerekli karar sinyalleri |
| Düğüm kodu | C++20; nihai kablosuz test ns-3 ile | Önceki dil testinde RSS/CPU açısından uygun; saldırı matrisi bu dilleri kıyaslamadı |
| MAPPO | Python/PyTorch offline eğitim; düğümde yerel aktör | SRS araç tercihi; bu saldırı testinde ölçülen RL uygulaması Node.js prototipidir |
| Taşıma/kayıt | UDP + sürümlü, boyutu sınırlı binary TLV beacon; JSONL deney kaydı | JSONL prototip/log içindir, üretim beacon overhead ölçümü değildir |
| Sonraki doğrulama | Risk için sert güvenlik maskesi, Sinkhole tutarlılık düzeltmesi, saldırı oran/seed/topoloji taraması, ns-3 | Docker UDP sonuçlarını kablosuz katmanda doğrular |
`;
const limitations=`

## Geçerlilik sınırları

PDR, hedef d\u00fc\u011f\u00fcmde tekille\u015ftirilmi\u015f me\u015fru teslim say\u0131s\u0131n\u0131n kaynakta olu\u015fturulan me\u015fru paket say\u0131s\u0131na oran\u0131d\u0131r. Tekrarl\u0131 ACK sayac\u0131 baz\u0131 ko\u015fullarda %100\u2019\u00fc a\u015fabildi\u011fi i\u00e7in PDR hesab\u0131nda de\u011fil, ek tan\u0131 verisi olarak tutuldu.

1. Ölçümler beş Linux UDP konteynerinde uygulama-katmanı emülasyonudur; 802.11 PHY/MAC, SINR/CBR, airtime, pasif watchdog, fiziksel mobilite, enerji ve radyo kanal rekabeti yoktur.
2. DDoS sınırlı uygulama trafiğidir; fiziksel kablosuz kanalı doyurmaz. Wormhole graf overlay'idir; fiziksel tünel değildir.
4. Security FIS riski bir analiz metriği olarak ölçülür; çalışan seçim yolunda sert saldırı engeli değildir. PDR, savunma sisteminin saldırıyı bloke ettiğini kanıtlamaz.
5. Sinkhole rapor tutarlılığı hesaplamasında bilinen yön/sahiplik sorunu vardır; sonuç o sınırlamayla okunmalıdır.
5. Her hücre üç tekrar içerir. Min-max tekrar aralığı verilmiştir; istatistiksel güven aralığı/anlamlılık testi yapılmamıştır.
6. M2 dışında metrik paketi test edilmedi. Kontrol B/s uygulama JSON baytıdır; 802.11 gerçek hava overhead'i değildir. UDP/IP için +28 bayt tahmini results JSON içindedir.
`;
const provenance=`

## Sonuçların yeniden üretilmesi

Ham düğüm kayıtları data/attack-*-node-*.jsonl içindedir. Tek koşu satırları results/attack_matrix_runs.csv; özetler results/attack_matrix_summary.csv ve results/attack_matrix_runs.json içindedir. Özet için npm run summarize:attacks; raporları üretmek için npm run report:attacks çalıştırın. Sonuç raporu özet JSON içinden üretilmiştir; her hücre üç tekrara dayanır.
`;
const advisor=`# Saldırı Dayanıklılığı, Mimari ve SRS Teknoloji Kararı

**Danışmana sunulacak teknik rapor**  
**Tarih:** 5 Kasım 2026  
**Kapsam:** Ana architecture.md ile uyumlu üç Fuzzy mimarisinin, Fuzzy-only ve eğitilmiş MAPPO politikası altında Docker saldırı testleri.

## Yönetici özeti

Üç mimarinin tümünde gerçek Mamdani Security ve Network çıkarımı yer alır. 126 canlı Docker UDP koşusu üç tekrarlı olarak tamamlandı. Blackhole meşru PDR'yi ciddi düşürdü; Greyhole da belirgin kayıp oluşturdu. Sinkhole/Wormhole'da seçim/tünel davranışı önem kazandı. Flooding ve DDoS meşru PDR'yi görece yüksek tutarken kontrol trafiğini artırdı. Güvenlik riski skorlandı fakat prototipte next-hop sert biçimde karantinaya alınmadı. Rapor tabloları bu nedenle emülasyon davranışını ve tanı metriklerini gösterir, kanıtlanmış kablosuz savunma başarısını değil.

${diagram}

${method}

## Saldırı bazlı PDR, gecikme, kontrol ve state sonuçları

${performance}

${observed}

${securityTable}

${interpretation}

${decisions}

${limitations}

${provenance}
`;
fs.writeFileSync(path.join(root,"reports","saldiri_matrisi_srs_mimari_karari.md"),advisor,"utf8");
const fullPath=path.join(root,"reports","m1_m5_bulanik_mappo_detayli_sistem_raporu.md");
let full=fs.readFileSync(fullPath,"utf8");
const marker="\n## 15. Docker saldırı matrisi ve SRS kararı";
const pos=full.indexOf(marker); if(pos>=0)full=full.slice(0,pos);
const integrated=`
## 15. Docker saldırı matrisi ve SRS kararı

Üç Mamdani varyantı Fuzzy-only ve eğitilmiş MAPPO politikasıyla Blackhole, Greyhole, Sinkhole, Wormhole, Flooding ve DDoS koşullarında test edildi. Aşağıdaki PDR, gecikme ve FIS risk özeti saldırı karar raporundaki 42 hücrelik tam tablolarla birlikte okunmalıdır. Bu 126 Docker UDP koşusu M2 metrik paketini sabit tuttu; fiziksel Wi-Fi/PHY güvenlik doğrulaması değildir. Risk eşiği 0,60 yalnızca tanı sınıflamasıdır, prototipte sert next-hop engeli yoktur.

`+table(["Mimari","Politika","Saldırı","PDR ort.","Mean delay ms","Kontrol B/s","Risk F1 / recall / FPR","Saldırı etkisi"],detectionRows.map(r=>[r[0],r[1],r[2],pct(get(order.find(a=>arch[a]===r[0]),r[1],attacks.find(t=>attack[t]===r[2])).pdrMean),fmt(get(order.find(a=>arch[a]===r[0]),r[1],attacks.find(t=>attack[t]===r[2])).meanDelayMsMean),fmt(get(order.find(a=>arch[a]===r[0]),r[1],attacks.find(t=>attack[t]===r[2])).controlBytesPerSecondMean,0),r[3]+" / "+r[4]+" / "+r[5],r[6]]))+`

${limitations}

Tam akış görselleri, deney teknolojisi, temiz taban farkları ve SRS önerisi [danışman karar raporunda](saldiri_matrisi_srs_mimari_karari.md) yer alır.
`;
full+=integrated;
fs.writeFileSync(fullPath,full,"utf8");
console.log("Generated 126-run advisor report and integrated results into the full system report.");
