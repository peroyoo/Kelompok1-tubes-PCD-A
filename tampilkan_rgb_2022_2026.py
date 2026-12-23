# ==============================================================================
# TAMPILKAN KOMPOSIT MEDIAN WARNA ASLI (B4-B3-B2) 2022-2026 BERDAMPINGAN + CELAH AWAN
# Jalankan setelah sel unduhan selesai. Hasil disimpan: rgb_kipp_ikn_juni_2022_2026.png
# ==============================================================================
import os
import numpy as np
import rasterio
import matplotlib.pyplot as plt

OUT_DIR = ""        # samakan dengan OUT_DIR di sel unduhan
TAHUN = [2022, 2023, 2024, 2025, 2026]
ATRIBUSI = "Contains modified Copernicus Sentinel data 2022-2026"

def baca_rgb(path):
    with rasterio.open(path) as src:
        r, g, b = (src.read(i).astype(np.float32) for i in (3, 2, 1))   # B04, B03, B02
        scl = src.read(6)
    rgb = np.dstack([r, g, b]) / 10000.0           # ke reflektans
    kosong = (r == 0) | (g == 0) | (b == 0)
    return rgb, kosong, scl

citra = {}
for th in TAHUN:
    p = f"{OUT_DIR}S2_L2A_KIPP_IKN_{th}_10m.tif"
    if os.path.exists(p):
        citra[th] = baca_rgb(p)
    else:
        print(f"[PERINGATAN] {p} belum ada, tahun {th} dilewati.")

if not citra:
    raise SystemExit("Belum ada file .tif. Jalankan dulu sel unduhan sampai selesai, dan samakan OUT_DIR.")

# Satu peregangan kontras (persentil 2-98) yang SAMA untuk semua tahun,
# agar perbedaan warna antartahun memang karena perubahan lahan, bukan karena stretch.
semua = np.concatenate([rgb[~kosong & (scl != 9)] for rgb, kosong, scl in citra.values()])
p2, p98 = np.percentile(semua, 2, axis=0), np.percentile(semua, 98, axis=0)

fig, axes2 = plt.subplots(2, len(citra), figsize=(4.2 * len(citra), 9.6), squeeze=False, constrained_layout=True)
axes = axes2[0]
for j, (th, (rgb, kosong, scl)) in enumerate(citra.items()):
    ax = axes[j]
    tampil = np.clip((rgb - p2) / (p98 - p2 + 1e-8), 0, 1)
    tampil[kosong] = 1.0                           # celah (tidak ada pengamatan bersih) = putih
    ax.imshow(tampil)
    with rasterio.open(f"{OUT_DIR}S2_L2A_KIPP_IKN_{th}_10m.tif") as src:
        tag = src.tags()
    celah = float(tag.get("CELAH_AWAN_PCT", np.isin(scl, [3, 8, 9, 10]).mean() * 100))
    periode = tag.get("PERIODE", "")
    tanda = " *diperluas" if periode and periode != "Juni" else ""
    ax.set_title(f"{th}: median {periode}{tanda}\n{tag.get('N_SCENE', '?')} scene, celah awan {celah:.1f}%", fontweight="bold", fontsize=10)
    h, w = scl.shape
    km = 2                                         # skala batang 2 km = 200 piksel
    ax.plot([w * 0.05, w * 0.05 + km * 100], [h * 0.94] * 2, color="white", lw=4)
    ax.text(w * 0.05, h * 0.91, f"{km} km", color="white", fontsize=9, fontweight="bold")
    ax.set_xticks([]); ax.set_yticks([])

    # Baris 2: masker awan dan bayangan awan dari SCL (merah = awan/bayangan)
    axm = axes2[1][j]
    abu = np.dot(tampil, [0.299, 0.587, 0.114])
    over = np.dstack([abu, abu, abu])
    m_celah = (scl == 9) | kosong          # piksel tanpa satu pun pengamatan bersih
    over[m_celah] = [1.0, 0.1, 0.1]
    axm.imshow(over)
    axm.set_title(f"Celah awan sisa {th} (merah): {celah:.1f}%", fontsize=10)
    axm.set_xticks([]); axm.set_yticks([])

fig.suptitle("Komposit median Sentinel-2 L2A bebas awan, warna asli (B4-B3-B2), KIPP IKN Sepaku, Juni 2022–2026",
             fontsize=13, fontweight="bold")
fig.supxlabel(ATRIBUSI, fontsize=9, style="italic")
nama = f"{OUT_DIR}rgb_kipp_ikn_juni_2022_2026.png"
plt.savefig(nama, dpi=200, bbox_inches="tight")
plt.show()
print("Gambar disimpan:", nama)
