# PetSimulator opencode.md

- Görev: 3D sahne bozukluğu + Türkçe karakter sorunu kökten çözüldü.
- `game/render_base.py`: TriMesh.to_model içindeki cffi tamponları (vertices/normals/texcoords/colors) atama sonrası GC tarafından serbest bırakılıyordu; `_MESH_BUFFER_KEEPALIVE` ile referans tutuldu. Index tamponu kaldırıldı (non-indexed draw), köşe sınırı 300000.
- `app.py` + `game/play.py`: her karede `rl.clear_background` çağrılmıyordu; derinlik tamponu temizlenmediği için önceki karenin derinliği yeni kareyi kesiyor, gökyüzü delikleri/şeritler oluşuyordu. Eklendi.
- `game/csg.py`: küre alt başlık üçgenleri ve wedge yüzeyleri ters sarımdı (içe dönük normaller / BSP union bozulması); düzeltildi.
- `game/psm.py`: subtract/intersect parçaları renksiz olduğundan kesim yüzeyleri gri kalıyordu; son geçerli renk devralınıyor.
- `game/ui.py`: pyray sarmalayıcısı `ffi.new("int[]")` dizisini `int(*)[N]`'e çevirip load_font_ex'i patlatıyordu; istisna yutulup varsayılan ASCII bitmap fontuna düşülüyordu (Türkçe harfler '?'). `ffi.cast("int *", ...)` ile düzeltildi; Segoe UI / Bahnschrift Türkçe gliflerle yükleniyor.

## Ana menü render + mantık hataları (2. tur)
- `game/ui.py`: `c()` fonksiyonu RGBA demetlerinde 4. bileşeni (alfa) yok sayıp her zaman 255 veriyordu; tüm yarı saydam paneller/kaplamalar opak kalıyor, menüde siyah panel 760px'te sert kesiliyordu. 4 bileşenli demetlerde alfa artık kullanılıyor (clamp 0-255).
- `game/showcase.py`: diorama yeniden çerçevelendi; kamera sahne merkezi etrafında döner, bakış noktası sola kaydırılarak diorama sağ panele ortalanır. Maden kapısı uzaklaştırıldı/küçültüldü (0.78 ölçek, z=-12.4), zemin katmanları ayrıştırıldı, TOP_Y platform üst yüzeyiyle eşitlendi (0.62*0.68), eşyalar/kediler/altınlar dengeli yerleştirildi.
- `app.py`: menü sol paneli düz koyu zemin + yumuşak alfa geçişi (580→850px); gökyüzü güneşi (0.925, 0.10) sağ üste alındı. `render()` artık modal açıkken (logs/help) alttaki menü/dünya listesini çizmiyor; `_draw_worlds` create/sil modalı açıkken yalnızca modalı çiziyor → arka plan butonlarına tıklama sızması bitti.
- `game/play.py`: HUD pet yuvaları modal açıkken tıklanamıyor; ölü `if ... pass` kaldırıldı.
- Durum: tamamlandı; menü, dünya listesi, oluşturma modalı, oyun içi ve duraklatma ekran görüntüleriyle doğrulandı.

## Otomatik pet saldırısı + yeni petler (3. tur)
- `game/model_defs.py`: RABBIT_PALETTES/FOX_PALETTES ve `_rabbit_spec()` / `_fox_spec()` eklendi (uzun kulaklı tavşan, büyük kuyruklu tilki; parça adları body/head/tail). `all_specs()` içine rabbit.psm, fox.psm eklendi; ilk çalıştırmada yazıldı.
- `game/assets.py`: PSM_FILES'a rabbit/fox eklendi; `self.pets[species][rarity]` + `pet_parts()` (cats geriye dönük alias).
- `game/world_render.py`: `draw_pet(..., species="cat")` eklendi.
- `game/economy.py`: 9 pet (eski 3 kedi uyumluluk + 3 tavşan + 3 tilki), `CRATES` (standart 50 altın tavşan %75/%22/%3, kraliyet 200 altın tilki %62/%30/%8), `crate_infos`, `crate_odds`, `odds_text`, `roll_egg(crate_id, rng)`, `make_pet` artık `model` alanı da döndürür.
- `config.py`: `ROYAL_EGG_COST = 200`, `PET_ATTACK_INTERVAL = 0.7`.
- `net/server.py`: `buy_egg` mesajı `crate` alır; `_process_pet_attacks(now)` takılı petlerin toplam bonusunu tıklanan altına her 0.7 sn'de bir uygular (`pet_hit` olayı), hedef altın tükenirse/envanter boşalırsa/oyuncu `MINE_REACH+0.9` dışına çıkarsa hedef temizlenir. Snapshot'a oyuncu `target` ve pet `model` eklendi; welcome config `crates` + `pet_attack_interval`.
- `game/play.py`: `pet_hit` olayı (yüzen +N, kıvılcım, tükenme bildirimi, `pet_lunge` vuruş animasyonu); petler `_pet_tracks` ile yumuşak takip eder, hedef altın varken etrafına koşup yönelir, vuruşta hamle yapar; uzaklaşınca oyuncunun yanına döner. Pet paneli iki kasa kartı gösterir; egg modal kasa maliyetiyle aynı kasadan tekrar açar. Toast'lar modal üstüne binmez.
- `game/showcase.py` + `app.py`: menü dioramasında tavşan/tilki sergilenir; açıklama ve yardım metinleri güncellendi.
- Durum: tamamlandı; sunucu uçtan uca test + menü/panel/egg/oyun içi ekran görüntüleriyle doğrulandı.

## Envanter + pet satışı + yan yana kasalar + hasarlı altın görünümü (4. tur)
- Web araştırması (Pet Simulator X/99): spawn bölgesinde yumurtalar/kasalar yan yana sıralanır, breakable'lar hasar aldıkça küçülür/parçalanır. Uygulandı.
- `game/model_defs.py` + `game/assets.py`: yeni `egg_stand_royal.psm` (mermer sütun, mavi kadife, altın taç, elmaslar) — standart kasadan farklı siluet; `assets.egg_crates` sözlüğü.
- `game/layout.py`: `EGG_STAND_XS = (-2.25, 2.25)` iki kasa yan yana, `EGG_STAND_RADII = (0.95, 1.08)` çarpışma yarıçapları.
- `game/world_render.py`: `draw_static` iki farklı kasa modelini çizer; `gold_visual(node)` ile altın oranına göre görsel tür/kademe (sandık/varil → yığın, yığınlar küçülür) `draw_gold` ve `PlaySession` etiket/merkez/yarıçap hesabında kullanılır.
- `game/economy.py`: `SELL_PRICES` (kasadan beklenen değerin yarısı: tavşan 33/114/833, tilki 161/333/1250, kedi 30/100/700), `pet_sell_price`, `sell_pet`, `pet_visual` (tür/nadirlik/palet), `rarity_rank`.
- `net/server.py`: `sell` niyeti → `_on_sell` (altın ekler, takılıysa çıkarır, kayıt/log).
- `game/ui.py`: `pet_icon(cx, cy, r, palette, species)` — 3B modellere göre tavşan (uzun kulak), tilki (sivri/koyu uçlu kulak, beyaz yanak), kedi vektör ikonları; HUD yuvaları, kasa kartları, envanter ve egg modal bu ikonları kullanır.
- `game/play.py`: pet paneli 808x676'ya büyütüldü; envanterde tür sekmeleri (Tümü/Tavşan/Tilki/Kedi), arama kutusu, nadirliğe göre sıralama (Efsanevi→Nadir→Normal), Tak/Sat butonları ve satış fiyatı; equipped kartlarda Çıkar/Sat; ESC önce arama odağını bırakır; toast panel alt kenarında.
- Durum: tamamlandı; panel/filtre/satış/altın bozulması/menü ekran görüntüleri ve sunucu testiyle doğrulandı.

## Kare konferans salonu + Forest Crate + yeni pet modelleri (5. tur)
- `game/model_defs.py`: yeni türler `monkey` (Maymun), `tiger` (Kaplan), `lion` (Aslan/Mythic), `dino` (Dinozor/Mythic) — palet + gövde/kafa/kuyruk PSM tanımları; `egg_stand_forest.psm` (kütük, yosun, yaprak, yeşil benekli yumurta); `_lobby_spec` kare salon olarak yenilendi (24x20 taban, halı yollar, köşe sütunları, altın trim, güney merdivenleri). `ensure_models` artık spec değiştiyse .psm dosyasını yeniden yazıyor.
- `game/layout.py`: LOBBY_HALF_X/Z=12/10, LOBBY_Z=37, SPAWN_Z=42.5; kare zemin + merdiven `ground_height`; `inside_lobby_footprint`; üç kasa `EGG_STAND_XS=(-7.2, 0, 7.2)`, EGG_STAND_Z=30.2, EGG_STAND_RADII 3'lü; altın clearance kare alana göre.
- `game/economy.py`: `mythic` nadirlik kademesi (pembe), `forest` kasası (Forest Crate, 400 altın, ağırlık 60/28/8/4 → Normal %60, Nadir %28, Mythic %12), yeni petler ve satış fiyatları (otomatik), `crate_odds` aynı nadirliği topluyor, `crate_infos` ikon türü/peti döndürüyor.
- `config.py`: `FOREST_EGG_COST=400`.
- `game/assets.py`: yeni PSM'ler ve tür paletleri; `egg_crates` 3 kasa.
- `game/world_render.py`: 3 farklı kasa modeli yan yana, geniş zemin halkası, kare salon clearance; `draw_pet` tür desteği önceki turdan.
- `game/ui.py`: `pet_icon` maymun, kaplan, aslan (yeleli), dinozor (tepeli/dişli) vektör ikonları.
- `game/play.py`: kasa kartları 3 sütun; envanter sekmeleri sahip olunan türlere göre dinamik (Tavşan/Tilki/Kedi/Maymun/Kaplan/Aslan/Dinozor), arama kutusu başlık satırında, `mythic` yuva rengi.
- `game/showcase.py`: diorama kare salon + 3 kasa + ölçek 0.52.
- `app.py`: yardım metni Forest Crate/Mythic ve pet satışıyla güncellendi.
- Durum: tamamlandı; menü, spawn/hol, 3 kasa kartı, envanter, Mythic egg modalı ve 4 yeni pet modeli görsel doğrulandı.

## Yumurta menüleri + animasyon + 4 duvar + kasa panelleri + tür bazlı saldırı (6. tur)
- `game/layout.py`: 4 duvarlı harita için salon güney duvarına yaslandı (LOBBY_Z=43.5, 28×22 m, HALF_X=14/HALF_Z=11), geniş 18 m 4 basamaklı merdiven kuzeye bakar (STEP_START/END=11/12.95), kasa yolları -8.4/0/+8.4, EGG_STAND_Z=50.7, spawn z=37.5 yaw=0. `near_egg_station` artık salon içi veya kasa yakınında True → spawn'da para varken yumurta açılabilir.
- `game/model_defs.py`: `_lobby_spec` 28×22 + halı yolları (dönüşe göre renkler) + 4 sütun + 4 geniş basamak.
- `game/world_render.py`: güney duvarı (`_build_one_wall` "south" desteği, içe dönük yüzey); salon 180° döndürülmüş (merdiven kuzeyde), kasalar kuzeye dönük, zemin halkası genişletildi.
- `game/showcase.py`: diorama yeni salon ölçeği 0.44, 3 kasa yol sonlarında.
- `game/play.py`: `fmt_int` K/M/B kısaltması; `cam_yaw` başlangıç π, kamera güney duvarı içinde kalır; ESC/Enter yumurta animasyonunu atlar.
- Kasa panelleri: kasa kartı butonu "İncele · X altın" → `_draw_crate_panel` ayrı panel (kasa özeti, her pet için ikon, nadirlik rozeti, çıkma oranı %, bonus, satış, açıklama, büyük "Yumurta Aç" butonu); geri dönüş.
- Yumurta açma animasyonu: `_draw_egg_hatch_anim` — sallanan yumurta + ilerleyen çatlaklar → kabuk parçaları saçılır, flaş, pet büyüyerek çıkar (EGG_ANIM_TIME=1.25).
- Tür bazlı saldırı: `PET_ATTACK_STYLE` (rabbit hop, fox dash, monkey spin, tiger pounce, lion roar, dino stomp, cat paw) + `PET_ATTACK_FX` (ring/slash/burst renkleri) → `_spawn_pet_fx` + `_draw_pet_fx` 2B FX katmanı.
- Doğrulama: spawn'da satın alma, animasyon kareleri, Forest Crate paneli, dinozor/aslan/kaplan saldırı FX'i ekran görüntüleriyle test edildi.
- Durum: tamamlandı.

## E envanter + kasa yanında E + 3x açma + çöl/yağmur ormanı + geçit + 4 kat ucuza satış (7. tur)
- `game/psm.py`: `load_compiled` pickle önbelleği (içerik sha256, `assets/models/.cache`); açılış 3 sn'ye düştü. Boş mesh listesi (tail) artık geçerli.
- `game/layout.py`: 4 kasa salonu (EGG_STAND_XS 4'lü, desert dahil), `CRATE_POSITIONS` 5 kasa, `near_egg_crate`/`nearest_egg_crate`, orman bölgesi (FOREST_MIN/MAX, RAINFOREST_CRATE 84,24), geçit (GATE_Z=12, GATE_HALF, GATE_X=56.6, GATE_ARCH_X=54.4, GATE_COST=1M), `resolve_player_position(x,z,gate_unlocked)` çoklu bölge + koridor, `inside_forest`, `pick_gold_position(zone)`, `FOREST_GOLD_COUNTS` (f001..f018, yüksek kademe, çok daha fazla altın), `normalize_saved_gold` eksik orman düğümlerini ekler/mevcut altını korur.
- `game/model_defs.py`: 8 yeni pet (roach, centipede, scorpion, sandworm, parrot, gecko, anaconda, dragon), 2 kasa modeli (egg_stand_desert, egg_stand_rainforest), gate_arch.psm, lobi 4 halı yol (sand/green/blue/red).
- `game/assets.py`: yeni PSM/paletler, egg_crates 5 kasa, gate_arch.
- `game/economy.py`: Çöl Yumurtası (750; Hamam Böceği/Kırkayak/Akrep/Kum Solucanı), Yağmur Ormanı Kasası (1500; Papağan/Gekko/Anakonda/Ejderha), satış fiyatı gerçek değerin 1/4'ü (4 kat ucuza), pet_visual yeni türler.
- `game/world_render.py`: doğu duvarında geçit açıklığı, orman bölgesi zemini + tropikal tepeler + 34 ağaç, 4 salon kasası + orman kasası, geçit kemeri, `PET_RIG` (böcek/sürüngen/kuş/ejderha baş-kuyruk ofsetleri).
- `game/ui.py`: roach/centipede/scorpion/sandworm/parrot/gecko/anaconda/dragon vektör ikonları.
- `game/play.py`: E normalde envanter (kasa kartları kaldırıldı, panel envantere göre yeniden düzenlendi); kasa yanında E kasa panelini açar; geçit yanında E 1.0M ile açar; kasa panelinde "Yumurta Aç" ve "3 Defa Aç" butonları; çoklu egg_result kuyruğu; havada kilitli/açık geçit tabelası; HUD kasa/geçit ipucu; tür bazlı yeni saldırı tarzları (skitter, whip, sting, burrow, flyby, zap, coil, fire) ve ejderha ağızdan alev FX'i; kamera orman sınırına kadar genişledi.
- `net/server.py` + `game/world_store.py`: kasa satın alma sadece o kasanın yanında (+1m tolerans), count=3 desteği, `unlock_gate` (1M düşer, kalıcı), gate_unlocked snapshot + save_runtime extra, orman düğümleri respawn zone ile, sunucu hareketi gate_unlocked'a göre.
- `game/showcase.py` + `app.py`: menüde 4 kasa, yardım metni güncel.
- Doğrulama: sunucu uçtan uca (kasa yakınlığı, 3x, geçit, kalıcılık, orman clamp), arayüz/orman/geçit/kasa panelleri ekran görüntüleriyle test edildi.
- Durum: tamamlandı.

## Ekonomi dengeleme + geçit 150K (8. tur)
- `game/economy.py`: `SELL_FRACTION` nadirliğe göre kasa fiyatının yüzdesi (Normal %8, Nadir %15, Efsanevi %30, Mythic %60). Satış fiyatları: standart 4/8/15, kraliyet 16/30/60, forest 32/60/240/240, çöl 60/112/225/450, orman 120/225/450/900. Beklenen satış getirisi kasa fiyatının ~%10-16'sı; al-sat kâr döngüsü kapandı.
- `game/layout.py`: `GATE_COST = 150_000`; docstring güncel.
- `game/play.py`, `net/server.py`, `app.py`: tüm 1.0M metinleri `fmt_int(GATE_COST)` / 150K olarak güncellendi.
- Durum: tamamlandı.

## Buz dünyası + 750K geçidi + dev sandık/merkez yığını + tüccarlar + kaykay (9. tur)
- `game/layout.py`: Ormanın kuzeyinde buz dünyası (x 58.2-98, z -54..-16.2, merkez 78.1,-35.1); ikinci geçit orman kuzeyinde `ICE_GATE_COST=750K` (koridor + kemer). Yeni dünyalar bu zincirle ekleniyor: ana -> orman -> buz; eski kayıtlar `normalize_saved_gold` ile buz düğümlerini otomatik kazanır. Altın Value'su zon çarpanıyla artar, boy büyümez: `ZONE_VALUE_MULT` main 1 / forest 4 / ice 12. Orman altınları sandık ağırlıklı yeniden dengelendi; en büyük orman yığını `Dev Altın Sandığı` (huge, x3 değer, 1.9 ölçek). Buz merkezinde sabit `i999` dev yığını (2.4M kapasite, 2.4 ölçek, 30 sn'de aynı noktada yeniden dolar).
- `config.py`: `ICE_EGG_COST=4000`, `SNOW_EGG_COST=20000`, `FROST_EGG_COST=120000`, `PET_SLOT_BASE_COST=50000`, `PET_SLOT_COST_STEP=25000`, `SKATEBOARD_COST=250000`, kaykay hızları 15.5/19.
- `game/economy.py`: 3 buz kasası (Buz/Kar/Ayaz) + 9 pet (Penguen/Fok/Mors, Kar Baykuşu/Kutup Ayısı/Ayaz Ejderi, Ayaz Pengueni/Buzul Foku/Kutup Kralı; bonus 90-2100). `slot_limit(bonus)` / `slot_cost(bonus)` (50K, her alışta +25K); `equip_pet`/`click_gain`/`equipped_bonus` limit parametreli.
- `game/model_defs.py`: 6 yeni tür (penguin, seal, walrus, snowowl, polarbear, frostwyrm), 3 buz kasası standı, 2 tüccar tezgâhı (slot/skate), `skateboard.psm`. `game/assets.py`: yeni PSM/palet/prop kayıtları, `egg_crates` 8 kasa.
- `game/world_render.py`: buz zemini (kar + buz patikası), bölge dışı kar çamları/buz sivriléri, orman ağaçları buz bölgesini dışlar; buz kasaları + tüccar tezgâhları + döndürülmüş buz geçit kemeri çizimi; dev yığınlarda `scale_factor` ölçeği; `draw_character(..., skateboard)` yerde kayan kaykay + öne eğilme (uçuş yok). `game/ui.py`: 6 yeni tür ikonu, `toast_box(left=)` sol sabitleme.
- `game/world_store.py`: oyuncu kaydına `pet_slot_bonus`, `achievements`, `has_skateboard`, `skate_equipped` kalıcı alanları.
- `net/server.py`: `unlock_ice_gate` (750K, kalıcı), `buy_slot` (kademeli fiyat), `skateboard` (250K al / tak-çıkar); hız sınırı kaykaylıyken 19; `_deplete_node` merkez yığınında `buz_merkez_yigini` başarımını bir kez verir; snapshot'a `pet_slots/skate/achievements` + altın `zone/huge/scale_factor` + buz geçidi durumu; welcome config'e yeni maliyetler.
- `game/play.py`: E bağlamı kasa > buz geçidi > orman geçidi > yuva tüccarı > kaykay tüccarı > envanter; HUD/panel dinamik yuva limiti (5+ yuva ızgarası), yeni tür sekmeleri/saldırı FX'leri (frost nefesi dahil); kaykay hızı + kar serpintisi izi; geçit/tüccar tabelaları; bildirimler solda (oyuncu kartının altında). `app.py`: menü bildirimi solda, yardım metni buz dünyasıyla güncellendi.
- Doğrulama: `py_compile` temiz; headless sunucu testi (kapı 750K düşümü, slot 50K/75K, kaykay al/tak-çıkar, buz yumurtası, merkez bitirme + başarım kalıcılığı, eski kayda buz düğümü eklenmesi) geçti; yeni PSM'ler derlendi; ekran görüntüleriyle buz merkezi/kasalar/tüccarlar/kaykay görsel kontrol edildi.
- Durum: tamamlandı.

## Liderlik tablosu (Tab) + yardım paneli kapatma (10. tur)
- `game/play.py`: `leaderboard_open` durumu; **Tab** açar/kapar (ESC ve "Kapat [Tab]" butonu da kapatır; envanter/yumurta/duraklatma açıkken veya yazarken Tab yok sayılır, hareket/kazma kilitlenir). `_draw_leaderboard`: snapshot oyuncuları altına göre sıralı; sıra rozeti (ilk 3 altın/gümüş/bronz), oyuncu (renk noktası, SEN vurgusu), altın, pet sayısı/takılı sayısı, tık gücü. Duraklatma ekranına Tab satırı eklendi.
- `app.py`: yardım paneli artık üst sağda **Kapat [ESC]** düğmesi, alttaki "Anladım", ESC ve panel dışına tıklama ile kapatılabiliyor (menü + dünyalar ekranında); kontrol metnine Tab satırı eklendi.
- Doğrulama: `py_compile` temiz; ekran görüntüleriyle liderlik tablosu ve yardım paneli (kapat düğmesi görünür) görsel kontrol edildi.
- Durum: tamamlandı.

## Updater düzeltmesi + en güçlü petleri tak (11. tur)
- `updater.py` bozuktu, iki kök neden giderildi: (1) "geliştirici koruması" yerel mtime'a bakıyordu; zip'ten çıkarılan kopyalarda dosyalar commit'ten yeni görünüp güncelleme sessizce atlanıyordu — mtime koruması kaldırıldı, karar yalnızca blob SHA karşılaştırması (geliştirici için `PETSIM_NO_UPDATE=1`). (2) Bazı ağlarda GitHub sertifika zinciri Python doğrulamasından geçemiyor ("Missing Authority Key Identifier") ve indirme sessizce düşüyordu — `_request_bytes` artık doğrulanmış bağlam → certifi demeti → gevşek bağlam sırasıyla dener (bütünlük SHA ile korunur); ağaç isteği 2 deneme, timeout 6 sn / indirme 15 sn.
- `app.py`: `main()` da açılışta `check_and_update()` çağırıyor; `py app.py` ile açanlar da güncellenir (`main.py` girişi zaten çağırıyordu, çift çağrı yok).
- `game/economy.py`: `strongest_pets(pets, limit)` (bonus desc, sonra nadirlik). `net/server.py`: `equip_strongest` niyeti yuva limiti kadar en güçlü peti takar. `game/play.py`: envanter panelinde TAKILI PETLER satırına **"En Güçlüleri Tak"** butonu + sonuç toast'ı.
- Doğrulama: sahte kökte updater planı testi (değişmiş dosya mtime'ı gelecekte olsa da planda; silinen dosya planda; değişmemiş kopyada düzeltmeyle değişen 5 dosya doğru listelendi), ham indirme testi, en güçlü equip sunucu testi geçti; `py_compile` temiz. Düzeltmenin arkadaşlara ulaşması için GitHub'a push gerekir (eski bozuk updater, yeni commit sonrası guard'a takılmazsa kendini de günceller; emin yol güncel zip dağıtmak).
- Durum: tamamlandı (push: kullanıcı şifresiyle gonder).

## Takas sistemi + tüm yumurtalara zam (12. tur)
- Zam (tüm kasalar ~2-2.5x): Standart 100, Kraliyet 400, Forest 800, Çöl 1500, Yağmur Ormanı 3000, Buz 8K, Kar 40K, Ayaz 250K (`config.py` + `game/economy.py` desert/rainforest; satış fiyatları yüzdeden otomatik). Yardım metni güncellendi.
- `net/server.py` takas: mesafe <=12m şartıyla `trade_request` (30 sn cevap süresi) -> `trade_accept` -> `choosing` (120 sn): `trade_offer` (yalnız takılı olmayan, elde petler), `trade_gold` (delta, bakiye clamp), `trade_ready` (iki taraf hazırsa `_execute_trade`: petler yeni uid ile alıcıya geçer, altın transfer, atomik; teklif değişince ready sıfırlanır). `trade_cancel`/red, süre dolumu (`_process_trades`), bağlantı kopması oturumu kapatır; satış/takma teklif listesinden peti düşürür (`_trade_discard_pet`). Olaylar: `trade_requested/update/done/closed`.
- `game/play.py`: liderlik satırında diğer oyunculara **Takas** butonu + **T** tuşu en yakın oyuncuya teklif; gelen teklif modalı (Kabul/Reddet); takas penceresi (iki teklif kutusu, altın ±1K/10K/100K adımlı teklif, Hazırım/Vazgeç, takılı olmayan petlerden seçim listesi, en güçlüler üstte). Pencere açıkken hareket/Tab/panel kilitli, ESC vazgeçer.
- Doğrulama: headless uçtan uca takas testi (uzak reddi, takılı pet reddi, tek taraf hazırda bekleme, iki taraf hazırda uid yenilemeli değişim + altın transferi, vazgeçme, süre dolumu) ve zam assert'leri geçti; takas penceresi ekran görüntüsüyle kontrol edildi; `py_compile` temiz.
- Durum: tamamlandı (push: kullanıcı şifresiyle gonder).
## Kayıt kök düzeltmesi (client_id kimliği) + updater silme senkronu (13. tur)
- Kök neden: oyuncu kimliği IP'ye bağlıydı. IP değişimi (DHCP/arayüz), host'un loopback yerine LAN IP'siyle katılması veya aynı IP'den iki oyuncu, kaydı yeni/boş kayıtla değiştirip altını "kaybettiriyordu". Normal soket akışında kayıt zaten çalışıyordu (çoğaltma testiyle doğrulandı).
- `game/world_store.py`: kimlik artık istemcinin sabit `client_id`'sine bağlı (`cid:<id>` anahtarı; hello'daki client_id sunucuda doğrulanan regex ile kullanılır). Eski IP kayıtları ilk bağlantıda aynı isimle taşınır (altın/petler korunur); client_id göndermeyen eski istemcide IP yedeği. `save_runtime` `save_key` ile yazar. `_write_json_atomic`: fsync + her yazımda `.bak` yedeği; `load_world` bozuk ana dosyayı `.bak`'ten kurtarır. Alanlar güvenli int ile okunur (bozuk değer kaydı düşürmez).
- `net/server.py`: hello'da `client_id` geçilir, oyuncuya `save_key/client_id` işlenir; `_persist` hata izolasyonu (kayıt hatası döngüyü/durdurmayı kesmez, dirty kalıp yeniden dener) + zorunlu kayıtlarda INFO logu (oyuncu sayısı/toplam altın/geçitler).
- `updater.py`: uzakta silinen dosyalar yerelden de silinir — yalnızca oyun kapsamı (`game/ net/ hnet/ assets/ tools/` + kök `.py`/`.bat`); kişisel dosyalar ve hariç klasörler (data/logs/screenshots) dokunulmaz.
- Doğrulama: legacy IP kaydının cid'ye taşınması, IP değişiminde gold korunumu, aynı IP'den iki cid ayrımı, `.bak` kurtarma, gerçek soketle IP değişimli yeniden katılmada gold korunumu, updater silme planı (yalnız `game/old_junk.py`); takas testi regresyonsuz geçti; `py_compile` temiz.
- Durum: tamamlandı (push: kullanıcı şifresiyle gonder).

## Dijital Dünya + Dijital Yumurta + takas açılmama düzeltmesi (14. tur)
- `game/layout.py`: Buzun kuzeyinde dijital bölge (x 58.2-98, z -94..-56.2, merkez 78.1,-75.1); üçüncü geçit `DIGI_GATE_COST=2.5M` (koridor + kemer, buz geçidi şart). Değer çarpanı digital x40; ortada sabit dev **Dijital Ana Sandık** (d555, 2.4M kapasite, 2.4 ölçek). `resolve_player_position` üçüncü geçit parametreli; eski kayıtlar dijital düğümleri otomatik kazanır.
- `config.py`/`game/economy.py`: **Dijital Yumurta 500K** — Python (nadir, +2800), Discord (efsanevi, +5200), DDOS (mythic, +9800). Satış yüzdeden otomatik.
- `game/model_defs.py`: python (sarmaşık yılan), discord (blurple yaratık), ddos (kutu robot) türleri + `egg_stand_digital.psm`. `game/assets.py` kayıtları; `game/ui.py` ikonları; `game/play.py` saldırı tarzı/FX (coil/zap/spin) + panel kategorileri.
- `game/world_render.py`: mavi-siyah dijital zemin (veri patikası), zeminde parlak **1/0 piksel desenleri**, bölge dışı veri kuleleri/sivriléri; buz zemini dijital bölgeye taşmaz (mesh sınırı -56.2, kar çamları dijitali dışlar); dijital kasa + geçit kemeri çizimi; kamera sınırları dijitale genişletildi.
- Takas düzeltmesi: menü açılmamasının sebebi mesafe şartıydı (liderlikten uzaktaki oyuncuya tıklayınca sunucu reddediyordu). Mesafe şartı kaldırıldı (aynı dünya oturumundaki herkesle takas), cevap süresi 30->60 sn, Kabul Et modalı anında kapatır. Dijital geçit akışı (E + HUD ipucu + tabela) eklendi.
- Doğrulama: dijital geçit/takas (uzak) testi, merkez sandık kapasitesi/konumu, x40 değerleri, 500K kasa assert'leri geçti; yeni PSM'ler derlendi; dijital sahne + gelen takas modalı ekran görüntüleriyle kontrol edildi; `py_compile` temiz.
- Durum: tamamlandı (push: kullanıcı şifresiyle gonder).

## Tıklama cooldown'u 0.05 sn (15. tur)
- `config.py`: `MINE_COOLDOWN` 0.09 -> **0.05** (sunucu zaten bu sabiti kullanıyor).
- `game/play.py`: kazma artık basılı tutmayla da çalışıyor; istemci `MINE_COOLDOWN` dolmadan yeni `mine` niyeti göndermiyor (`_mine_click_at`).
- Doğrulama: sunucu testi — t anında kabul, t+0.03 reddi, t+0.06 kabul; `py_compile` temiz.
- Durum: tamamlandı (push: kullanıcı şifresiyle gonder).

## Kapılar oyuncu başına + LAN kayıt kök düzeltmeleri (16. tur)
- Kapılar artık dünya-geneli değil **oyuncu başına**: herkes kendi parasıyla açar (orman 150K -> buz 750K -> dijital 2.5M zinciri kişisel bayraklarla). `world_store.resolve_identity/save_runtime` kayıt başına `gate_unlocked/ice_gate_unlocked/digital_gate_unlocked`; eski dünya-geneli bayraklar miras alınmaz (herkes kendi kapısını bir kez öder). Sunucu hareketi oyuncunun kendi bayraklarıyla çözer; snapshot oyuncu başına bayraklar taşır; istemci yardımcıları kendi bayrağını okur (`game/play.py _gate_flags`). Persist extra'sından dünya bayrakları kaldırıldı, log kapı sahibi sayılarını yazıyor.
- Profil kimliği kök düzeltmeleri (`game/world_store.py Profile`): dosyada client_id yoksa üretilen kimlik artık **dosyaya yazılıyor** (eskiden her açılışta yeni rastgele kimlik -> kayıt sıfırlanıyordu). Kopyalanmış profil tespiti: `_install` makine parmak izi (Windows MachineGuid özeti) uyuşmazsa kimlik yenilenir — klasörü kopyalanan arkadaşlar ortak kimlikle birbirinin kaydını ezemez.
- `net/server.py`: aynı client_id ile ikinci aktif bağlantı reddedilir (aynı kaydı ezme engeli; istemciye açık hata mesajı).
- Doğrulama: profil (eksik cid kalıcılaşması, kopya cid yenileme), oyuncu başına 3 kapı (ödeyen geçer/ödemeyen geçemez, zincir kişisel, kalıcılık), LAN soket testi (aynı IP'den iki farklı cid ile kazma + ayrılma + stop sonrası ayrı ayrı gold korunumu, yinelenen cid reddi) geçti; `py_compile` temiz.
- Durum: tamamlandı (push: kullanıcı şifresiyle gonder).

