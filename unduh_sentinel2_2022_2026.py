# ==============================================================================
# TAHAP 1: KOMPOSIT MEDIAN SENTINEL-2 L2A BULAN JUNI 2022-2026 (PLANETARY COMPUTER)
# Gratis, tanpa akun, tanpa billing. Jalankan di Google Colab.
# Cara kerja: SEMUA scene Juni tiap tahun diunduh, piksel awan/bayangan/cacat
# (SCL 0, 1, 3, 8, 9, 10) dibuang, lalu tiap piksel diambil MEDIAN dari pengamatan
# yang bersih. Bila celah awan sisa > 10% AOI, tahun itu diperluas ke Mei–Juli
# (ditandai jelas di metadata).
# Hasil: S2_L2A_KIPP_IKN_{tahun}_10m.tif untuk 2022, 2023, 2024, 2025, 2026
#   - 6 kanal berurutan: B02, B03, B04, B08, B11, SCL (format sama dengan sebelumnya)
#   - uint16, reflektans x 10000 (offset baseline >= 04.00 sudah dikoreksi -1000),
#     nodata = 0, EPSG:32750, piksel 10 m
#   - kanal SCL komposit: kelas SCL asli dari pengamatan bersih; 9 = celah awan
#     (tidak ada pengamatan bersih sama sekali); 0 = di luar cakupan
# Sumber data: Contains modified Copernicus Sentinel data 2022-2026
# ==============================================================================
# Di Colab, jalankan dulu baris ini (hapus tanda # di depannya):
# !pip install -q pystac-client planetary-computer rasterio

import json, math, time, warnings, os
warnings.filterwarnings("ignore")          # sembunyikan peringatan 'All-NaN slice' dll. (bukan error)
os.environ.setdefault("GDAL_HTTP_MAX_RETRY", "5")
os.environ.setdefault("GDAL_HTTP_RETRY_DELAY", "3")
import numpy as np
import rasterio
import pystac_client
import planetary_computer
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_origin
from rasterio.windows import Window

GEOJSON_PATH = "aoi_kipp_ikn.geojson"   # unggah berkas AOI ke Colab, atau ganti path-nya
OUT_DIR = ""                            # mis. "/content/drive/MyDrive/Tubes_PCD_Kelompok1/"
TAHUN = [2022, 2023, 2024, 2025, 2026]
PERIODE_UTAMA = ("Juni", "{th}-06-01/{th}-06-30")
PERIODE_LUAS = ("Mei–Juli", "{th}-05-01/{th}-07-31")   # dipakai hanya bila celah > BATAS_CELAH
BATAS_CELAH = 10.0                      # % AOI tanpa pengamatan bersih yang masih diterima
MIN_BERSIH = 5.0                        # scene dengan piksel bersih < 5% AOI tidak dipakai (hemat waktu)
META_CSV = "metadata_scene_juni_2022_2026.csv"

BANDS = ["B02", "B03", "B04", "B08", "B11", "SCL"]
DST_CRS, RES = "EPSG:32750", 10.0
SCL_AWAN = [3, 8, 9, 10]                # bayangan awan, awan sedang, awan tebal, cirrus
SCL_BUANG = [0, 1, 3, 8, 9, 10]         # + tanpa data, piksel cacat

# ---- Grid target 10 m dari batas AOI ----
with open(GEOJSON_PATH) as f:
    aoi_geom = json.load(f)["features"][0]["geometry"]
lons = [c[0] for c in aoi_geom["coordinates"][0]]
lats = [c[1] for c in aoi_geom["coordinates"][0]]
BBOX = [min(lons), min(lats), max(lons), max(lats)]
l, b, r, t = transform_bounds("EPSG:4326", DST_CRS, *BBOX)
l, b = math.floor(l / RES) * RES, math.floor(b / RES) * RES
r, t = math.ceil(r / RES) * RES, math.ceil(t / RES) * RES
W, H = int(round((r - l) / RES)), int(round((t - b) / RES))
DST_T = from_origin(l, t, RES, RES)
print(f"Grid AOI: {W} x {H} piksel ({W*RES/1000:.1f} x {H*RES/1000:.1f} km), {DST_CRS}")

catalog = pystac_client.Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")

def _baca_jendela(src):
    sl, sb, sr, st = transform_bounds(DST_CRS, src.crs, l, b, r, t)
    pad = 3 * abs(src.transform.a)
    row0, col0 = src.index(sl - pad, st + pad)
    row1, col1 = src.index(sr + pad, sb - pad)
    win = Window(col0, row0, col1 - col0 + 1, row1 - row0 + 1)
    arr = src.read(1, window=win, boundless=True, fill_value=0)
    return arr, src.window_transform(win), src.crs

def baca_kanal(item, key):
    """Baca hanya jendela AOI dari COG, lalu proyeksikan ke grid 10 m."""
    resamp = Resampling.nearest if key == "SCL" else Resampling.bilinear
    out = np.zeros((H, W), np.uint16)
    for coba in range(4):                  # ulangi bila koneksi putus / token kedaluwarsa
        try:
            href = planetary_computer.sign(item.assets[key].href)   # tanda tangan baru tiap baca
            with rasterio.open(href) as src:
                arr, wt, scrs = _baca_jendela(src)
            break
        except Exception as e:
            if coba == 3:
                raise RuntimeError(f"Gagal membaca {key} dari {item.id}: {e}")
            print(f"    [ulang {coba+1}] {item.id} {key}: {type(e).__name__}, coba lagi...")
            time.sleep(5 * (coba + 1))
    reproject(arr, out, src_transform=wt, src_crs=scrs,
              src_nodata=0, dst_transform=DST_T, dst_crs=DST_CRS, dst_nodata=0,
              resampling=resamp)
    if key != "SCL":
        baseline = float(item.properties.get("s2:processing_baseline", "0") or 0)
        if baseline >= 4.0:   # sejak 25 Jan 2022 ada BOA_ADD_OFFSET = -1000
            v = out.astype(np.int32)
            out = np.where(v > 0, np.clip(v - 1000, 1, 65535), 0).astype(np.uint16)
    return out

def mosaik(items, key):
    """Gabungkan beberapa tile pada tanggal yang sama (isi piksel kosong)."""
    out = np.zeros((H, W), np.uint16)
    for it in items:
        a = baca_kanal(it, key)
        out = np.where(out == 0, a, out)
    return out

def awan_aoi(scl):
    valid = scl > 0
    cakupan = valid.mean() * 100
    awan = np.isin(scl, SCL_AWAN)[valid].mean() * 100 if valid.any() else 100.0
    return awan, cakupan

def cari_lintasan(periode):
    """Item dikelompokkan per (tanggal, lintasan orbit); duplikat produk olah-ulang dibuang."""
    items = list(catalog.search(collections=["sentinel-2-l2a"], bbox=BBOX,
                                datetime=periode, query={"eo:cloud_cover": {"lt": 95}}).items())
    unik = {}
    for it in items:
        k = (it.properties.get("s2:mgrs_tile"), it.datetime)
        if k not in unik or str(it.properties.get("s2:processing_baseline")) > str(unik[k].properties.get("s2:processing_baseline")):
            unik[k] = it
    grup = {}
    for it in unik.values():
        orb = it.properties.get("sat:relative_orbit", 0) or 0
        grup.setdefault(f"{it.datetime:%Y-%m-%d}_R{int(orb):03d}", []).append(it)
    return dict(sorted(grup.items()))

def komposit_median(periode):
    """Kembalikan (stack uint16 6xHxW, celah %, cakupan %, daftar scene)."""
    grup = cari_lintasan(periode)
    tumpuk = {b: [] for b in BANDS[:-1]}
    scl_list, daftar = [], []
    for k, its in grup.items():
        scl = mosaik(its, "SCL")
        bersih = (scl > 0) & ~np.isin(scl, SCL_BUANG)
        awan, cakupan = awan_aoi(scl)
        pakai = bersih.mean() * 100 >= MIN_BERSIH
        print(f"  {k}: awan {awan:6.2f}% | cakupan {cakupan:5.1f}% | bersih {bersih.mean()*100:5.1f}% AOI | {'DIPAKAI' if pakai else 'dilewati'}")
        daftar.append((k, its, awan, pakai))
        if not pakai:
            continue
        for b in BANDS[:-1]:
            a = mosaik(its, b).astype(np.float32)
            a[~bersih] = np.nan
            tumpuk[b].append(a)
        scl_list.append((bersih.mean(), np.where(bersih, scl, 0)))
    if not scl_list:
        return None, 100.0, 0.0, daftar
    stack = []
    for b in BANDS[:-1]:
        med = np.nanmedian(np.stack(tumpuk[b]), axis=0)          # median per piksel
        stack.append(np.where(np.isnan(med), 0, np.clip(np.round(med), 1, 65535)).astype(np.uint16))
        tumpuk[b] = None
    # SCL komposit: kelas dari pengamatan bersih terbaik; 9 = celah awan; 0 = di luar cakupan
    scl_c = np.zeros((H, W), np.uint16)
    for _, s in sorted(scl_list, key=lambda x: -x[0]):
        scl_c = np.where(scl_c == 0, s, scl_c)
    celah = (scl_c == 0) & (stack[3] == 0)
    scl_c[celah] = 9
    stack.append(scl_c)
    celah_pct = celah.mean() * 100
    return np.stack(stack), celah_pct, 100.0, daftar

hasil_meta = []
ringkas = []
for tahun in TAHUN:
    nama, pola = PERIODE_UTAMA
    print(f"\n=== {tahun}: komposit median {nama.upper()} ===")
    stack, celah, _, daftar = komposit_median(pola.format(th=tahun))
    if stack is None or celah > BATAS_CELAH:
        print(f"  Celah awan {celah:.1f}% > {BATAS_CELAH:.0f}% -> diperluas ke {PERIODE_LUAS[0]}")
        nama, pola = PERIODE_LUAS
        stack, celah, _, daftar = komposit_median(pola.format(th=tahun))
        if stack is None:
            raise RuntimeError(f"Tidak ada pengamatan bersih untuk {tahun}.")
    n_pakai = sum(1 for d in daftar if d[3])
    keterangan = f"Komposit median {nama} {tahun} ({n_pakai} scene)"
    if nama != PERIODE_UTAMA[0]:
        keterangan += " – DIPERLUAS karena Juni berawan"
    path = f"{OUT_DIR}S2_L2A_KIPP_IKN_{tahun}_10m.tif"
    with rasterio.open(path, "w", driver="GTiff", height=H, width=W, count=6, dtype="uint16",
                       crs=DST_CRS, transform=DST_T, nodata=0, compress="deflate") as dst:
        dst.write(stack)
        for i, nm in enumerate(BANDS, 1):
            dst.set_band_description(i, nm)
        dst.update_tags(PERIODE=nama, KETERANGAN=keterangan, CELAH_AWAN_PCT=f"{celah:.2f}", N_SCENE=str(n_pakai))
    for k, its, awan, pakai in daftar:
        for it in its:
            p = it.properties
            hasil_meta.append({
                "Tahun": tahun,
                "Periode komposit": nama,
                "Keterangan": keterangan,
                "Dipakai": "ya" if pakai else "tidak",
                "Misi": p.get("platform"),
                "ID Produk": p.get("s2:product_uri", it.id).replace(".SAFE", ""),
                "Tanggal & Jam (UTC)": it.datetime.strftime("%Y-%m-%d %H:%M:%S"),
                "Level": "L2A",
                "Processing baseline": p.get("s2:processing_baseline"),
                "Lintasan (relative orbit)": p.get("sat:relative_orbit"),
                "Awan scene di AOI (%)": round(float(awan), 2),
                "Celah awan komposit (%)": round(float(celah), 2),
                "Kanal": "B02, B03, B04, B08, B11, SCL",
                "Ukuran piksel": "10 m (B11, SCL asli 20 m)",
                "Sistem koordinat": DST_CRS,
            })
    ringkas.append((tahun, nama, n_pakai, celah, keterangan))
    print(f"  -> {keterangan}: celah awan sisa {celah:.2f}% AOI, disimpan ke {path}")

print("\n=== RINGKASAN KOMPOSIT PER TAHUN ===")
for tahun, nama, n, celah, ket in ringkas:
    print(f"  {tahun}: {nama:15s} | {n:2d} scene | celah awan sisa {celah:5.2f}% | {ket}")
try:
    import pandas as pd
    df_meta_unduh = pd.DataFrame(hasil_meta)
    df_meta_unduh.to_csv(f"{OUT_DIR}{META_CSV}", index=False)
    print("Metadata semua scene disimpan:", f"{OUT_DIR}{META_CSV}")
    display(df_meta_unduh[df_meta_unduh["Dipakai"] == "ya"])
except Exception:
    for m in hasil_meta:
        print(m)
