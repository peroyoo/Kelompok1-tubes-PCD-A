# Kelompok1-tubes-PCD-A
Tugas Besar Pengolahan Citra Digital Kelompok 1, Kelas A
# Kelompok1-tubes-PCD-A
Tugas Besar Pengolahan Citra Digital Kelompok 1, Kelas A
# Tugas Besar PCD Kelompok 1: Perubahan Lahan di KIPP IKN, Sepaku (Sentinel-2, Juni 2022–2026)

Mata kuliah Pengolahan Citra Digital (IF2514505) Kelas A, Informatika ITK, Gasal 2026/2027. Tema 07: Pembangunan IKN, Penajam Paser Utara.

**Pertanyaan terukur:** berapa hektare pertambahan lahan terbangun dan lahan terbuka di Kawasan Inti Pusat Pemerintahan (KIPP) IKN antara 2022 dan 2026?

Anggota: Abiem Akmal Fadhil (11231002, ketua), Dylan Sukma Yudha (11241027), Syahri Nasta’in (11241081), Veronika Thalila Putri (11241087).

## Isi folder

| Berkas | Fungsi |
|---|---|
| `Tubes_PCD_Kelompok1_FINAL.ipynb` | Notebook utama Tahap 1–7 dengan citra asli dan ground truth 180 titik yang sudah diproyeksikan ke citra asli. |
| `unduh_sentinel2_2022_2026.py` | Mengunduh dan membuat komposit median Sentinel-2 L2A bulan Juni 2022–2026 dari Microsoft Planetary Computer. |
| `tampilkan_rgb_2022_2026.py` | Menampilkan komposit warna asli kelima tahun berdampingan beserta celah awan. |
| `aoi_kipp_ikn.geojson` | Batas AOI: 116,66°–116,77° BT, 0,90°–1,01° LS (±12,2 × 12,2 km, 148,84 km²). |
| `ground_truth_kipp_ikn_2026.csv` / `.geojson` | 180 titik referensi (60 vegetasi, 60 lahan terbuka, 60 lahan terbangun) dengan koordinat lon/lat dan UTM 50S. |
| `metadata_scene_juni_2022_2026.csv` | Tabel metadata scene Sentinel-2 bulan Juni 2022–2026. |
| `atribut_objek_2026.csv` | Atribut tiap objek hasil segmentasi 2026 (hitung ulang untuk laporan). |

## Data

- **Sumber:** Sentinel-2 Level-2A (reflektans permukaan) dari Microsoft Planetary Computer, koleksi `sentinel-2-l2a`. Gratis dan tanpa akun.
- **Waktu:** bulan Juni tiap tahun 2022, 2023, 2024, 2025, 2026. Analisis utama membandingkan 2022 (acuan) dan 2026 (pembanding).
- **Komposit:** semua scene Juni di AOI dipakai. Piksel SCL 0, 1, 3, 8, 9, 10 (tanpa data, cacat, bayangan awan, awan, cirrus) dibuang, lalu tiap piksel diambil **median** dari pengamatan yang bersih. Bila celah awan sisa lebih dari 10% AOI, periode tahun itu diperluas ke Mei–Juli dan ditandai di metadata.
- **Keluaran unduhan:** `S2_L2A_KIPP_IKN_{tahun}_10m.tif`, 6 kanal (B02, B03, B04, B08, B11, SCL), uint16 reflektans × 10.000, nodata 0, EPSG:32750, piksel 10 m. B11 di-resample bilinear dan SCL dengan tetangga terdekat. Metadata scene di `metadata_scene_juni_2022_2026.csv`.
- **Atribusi wajib:** *Contains modified Copernicus Sentinel data 2022–2026.*

Berkas `.tif` tidak disimpan di folder ini karena ukurannya besar. Jalankan sel Tahap 1 Bagian A di notebook (atau `unduh_sentinel2_2022_2026.py`) untuk membuatnya.

## Cara menjalankan (Google Colab)

1. Buka `Tubes_PCD_Kelompok1_FINAL.ipynb` di Colab.
2. Unggah `aoi_kipp_ikn.geojson` dan `ground_truth_kipp_ikn_2026.csv` ke `/content` (atau ke Google Drive, lalu isi `DATA_DIR` di sel pertama, mis. `/content/drive/MyDrive/Tubes_PCD_Kelompok1/`).
3. Jalankan semua sel berurutan. Sel Tahap 1 Bagian A mengunduh citra (beberapa menit per tahun) dan dilewati otomatis bila kelima `.tif` sudah ada. Simpan `.tif` ke Drive agar tidak perlu mengunduh ulang.
4. Pustaka yang dipakai dipasang di sel pertama: `rasterio`, `scikit-image`, `opencv-python-headless`, `geopandas`, `scikit-learn`, `pystac-client`, `planetary-computer`.

## Alur pengolahan

| Tahap | Isi |
|---|---|
| 1. Akuisisi | Unduh komposit median Juni 2022–2026, potong ke AOI, tabel metadata scene. |
| 2. Eksplorasi | Statistik per kanal, histogram, persentase awan, citra warna asli lima tahun. |
| 3. Prapemrosesan | Resampling B11 20 → 10 m, masker awan SCL (irisan 2022 dan 2026), filter median 3 × 3, normalisasi antarwaktu dengan piksel vegetasi invarian (PIF), peregangan kontras P2–P98 untuk tampilan. |
| 4. Segmentasi | NDVI, NDBI, BU = NDBI − NDVI; **Otsu buatan sendiri** (diverifikasi dengan scikit-image dan OpenCV); perbandingan 3 metode; uji sensitivitas ambang dan kernel; morfologi opening-closing 3 × 3; komponen terhubung. |
| 5. Ekstraksi fitur | **GLCM buatan sendiri** (diverifikasi dengan scikit-image); peta tekstur jendela 7 × 7; pemisahan lahan terbuka dan terbangun dengan Otsu pada GLCM Contrast; fitur bentuk per objek; luas per tahun 2022–2026. |
| 6. Representasi | Kode rantai Freeman 8 arah, *signature*, deskriptor Fourier, peta tematik perubahan, tabel luas (ha). |
| 7. Evaluasi | Akurasi terhadap 180 titik ground truth (OA, Kappa, presisi, recall, F1, IoU), penelusuran kasus gagal; bonus Random Forest dan SVM. |

## Ground truth: yang sudah diperbaiki dan yang masih perlu dikerjakan

Perbaikan di notebook:

- Titik referensi diambil dari `ground_truth_kipp_ikn_2026.csv` dan posisinya dihitung ulang dari **lon/lat** ke baris/kolom citra asli. Kolom `row`/`col` lama (dari grid sintetis 600 × 600) tidak dipakai lagi. Titik yang tertutup awan dibuang.
- Analisis kasus gagal sekarang memakai titik GT yang salah kelas. Versi lama membandingkan prediksi dengan dirinya sendiri sehingga tidak pernah ada kasus gagal, dan proporsi sumber galat (28,5%, 19,0%, 52,5%) ditulis tangan. Sekarang proporsinya dihitung dari data.
- Tahap 7B (Random Forest, SVM) kini juga dinilai pada titik GT. Tabel lama hanya mengukur kecocokan dengan peta hasil aturan PCD, jadi metode aturan otomatis bernilai 100%.

**Masih perlu dikerjakan kelompok:** label `true_class` di CSV dibuat waktu notebook masih memakai citra sintetis, jadi belum tentu benar di citra asli. Setelah notebook dijalankan, sel Tahap 7A membuat:

- `cek_label_gt_2026.png`: potongan RGB 2026 (310 × 310 m) untuk setiap titik dengan tanda silang di tengah.
- `ground_truth_kipp_ikn_2026_verifikasi.csv`: salinan CSV dengan kolom kosong `label_verifikasi`.

Cek setiap titik (di lembar cek atau Google Earth Pro dengan citra 2026), isi `label_verifikasi` dengan 0 (vegetasi), 1 (lahan terbuka), atau 2 (lahan terbangun), simpan sebagai `ground_truth_kipp_ikn_2026.csv`, lalu jalankan ulang Tahap 7. Notebook otomatis memakai label hasil verifikasi bila kolom itu terisi.

## Keterbatasan

- Awan tropis bulan Juni membuat sebagian AOI tidak punya pengamatan bersih; luas hanya dihitung pada piksel bersih di kedua tahun (dan di semua tahun untuk analisis lima tahun).
- B11 asli 20 m, sehingga jalan dan bangunan yang lebih sempit dari ±20 m bercampur dengan sekitarnya.
- Jendela GLCM 7 × 7 (70 × 70 m) menimbulkan efek halo di tepi objek. Peta tekstur lokal memakai `np.roll`, sehingga 1 piksel di tepi citra terpengaruh sisi seberangnya.
- Pelatihan Random Forest dan SVM di Tahap 7B memakai label dari peta aturan PCD (bukan anotasi manual), jadi model belajar meniru aturan tersebut.

## Lisensi data

Citra Sentinel-2: *Contains modified Copernicus Sentinel data 2022–2026*, mengikuti ketentuan data Copernicus.
