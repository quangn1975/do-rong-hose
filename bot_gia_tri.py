"""BOT Gia tri that (anh Son duyet 29/11/2026) - chi LENH GIAY, khong phai tien that.

Goi tu lay_so_ssi.py sau buoc 6 (dung lai bang gia px da tai, khong goi them SSI).
Ro "gia tri that" = so/ro_gia_tri.csv (ma duoc nhieu cong ty chung khoan cham re, cap nhat moi thang).

3 nhom lenh giay de so sanh (moi nhom toi da 5 ma, moi ma 20 trieu dong, lo 100 cp):
  A  Gia tri + can kiet : chi mua khi phien CAN KIET HOSE; ma trong ro gia tri giam tu 10%/20 phien VA RSI14 < 30
  B  Gia tri + qua ban  : khong can can kiet; ma trong ro gia tri giam tu 10%/20 phien VA RSI14 < 30
  C  VN100 + qua ban    : doi chung cua B, cung luat nhung ro la ca VN100
Mua bang gia dong cua phien SAU phien tin hieu. Uu tien ma giam nhieu nhat.
Ban: cat lo khi dong cua lo tu 15% (tu phien thu 3); du 20 phien; rieng A va B: cham gia muc tieu trung vi
hoac ma roi khoi ro gia tri. A va B giu toi da 2 ma ngan hang cung luc.
Ket qua: so/bot_gia_tri_lenh.csv, so/bot_gia_tri_tong_ket.csv, so/bot_gia_tri_ro.csv, so/bot_gia_tri_trang_thai.txt
"""
import os
import pandas as pd

VON_MOI_LENH, TOI_DA, CAT_LO, GIU_TOI_DA, NGAN_HANG_TOI_DA = 20_000_000, 5, 0.15, 20, 2
PHI_MUA, PHI_BAN = 0.0015, 0.0025            # 0,15% phi mua; 0,15% phi + 0,1% thue khi ban
COT = ["nhom", "ma", "ngay_tin_hieu", "ngay_mua", "gia_mua", "so_cp", "ly_do_mua", "trang_thai",
       "ngay_ban", "gia_ban", "ly_do_ban", "so_phien_giu", "gia_hien_tai", "lai_lo_pct", "lai_lo_sau_phi_pct", "lai_lo_dong"]
TEN_NHOM = {"A": "A · Giá trị + cạn kiệt", "B": "B · Giá trị + quá bán", "C": "C · VN100 + quá bán (đối chứng)"}


def chay(px, vn100, t6, OUT="so"):
    f_lenh, f_tt, f_ro = f"{OUT}/bot_gia_tri_lenh.csv", f"{OUT}/bot_gia_tri_trang_thai.txt", f"{OUT}/ro_gia_tri.csv"
    ro = pd.read_csv(f_ro, dtype={"ma": str}).set_index("ma")
    ngay = [d for d in px.index if d in t6.index]
    if len(ngay) < 30: return "BOT gia tri: thieu du lieu"
    D = ngay[-1]
    lenh = pd.read_csv(f_lenh, dtype=str) if os.path.exists(f_lenh) else pd.DataFrame(columns=COT)
    for c in COT:
        if c not in lenh.columns: lenh[c] = ""
    lenh = lenh[COT].fillna("")
    cuoi = open(f_tt).read().split("da_xu_ly=")[-1].split()[0] if os.path.exists(f_tt) and "da_xu_ly=" in open(f_tt).read() else ngay[-2]
    can_kiet = set(t6.index[t6["Cạn kiệt"] == "x"])

    g20 = (px / px.shift(20) - 1) * 100
    dlt = px.diff()
    up = dlt.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    dn = (-dlt.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    rsi = 100 - 100 / (1 + up / dn)
    vt = {d: i for i, d in enumerate(px.index)}
    ngan_hang = set(ro.index[ro["nganh"].astype(str).str.contains("Ngân hàng")])
    ds_nh = set()
    try:
        ds = pd.read_csv(f"{OUT}/danh_sach_ro.csv", dtype=str)
        ds_nh = set(ds.loc[ds["Ngành"].str.contains("Ngân hàng", na=False), "Mã"])
    except Exception: pass

    def gia(d, m):
        v = px.at[d, m] if m in px.columns else float("nan")
        return None if pd.isna(v) else round(float(v) * 1000)

    so_ngay = 0
    for d in [x for x in ngay if x > cuoi]:
        so_ngay += 1
        # 1. khop lenh cho mua (tin hieu phien truoc)
        for i in lenh.index[(lenh["trang_thai"] == "Chờ mua") & (lenh["ngay_tin_hieu"] < d)]:
            g = gia(d, lenh.at[i, "ma"])
            if g is None: continue
            sl = int(VON_MOI_LENH / g // 100 * 100)
            if sl <= 0: lenh.at[i, "trang_thai"] = "Bỏ (giá quá cao)"; continue
            lenh.loc[i, ["ngay_mua", "gia_mua", "so_cp", "trang_thai"]] = [d, str(g), str(sl), "Đang giữ"]
        # 2. xet ban
        for i in lenh.index[(lenh["trang_thai"] == "Đang giữ") & (lenh["ngay_mua"] < d)]:
            m, nh = lenh.at[i, "ma"], lenh.at[i, "nhom"]
            g = gia(d, m)
            if g is None: continue
            gm, phien = float(lenh.at[i, "gia_mua"]), vt[d] - vt[lenh.at[i, "ngay_mua"]]
            ly_do = ""
            if phien >= 3 and g <= gm * (1 - CAT_LO): ly_do = "Cắt lỗ −15%"
            elif nh in "AB" and m in ro.index and pd.notna(ro.at[m, "gia_mt_trung_vi"]) and g >= float(ro.at[m, "gia_mt_trung_vi"]): ly_do = "Chạm giá mục tiêu trung vị"
            elif nh in "AB" and m not in ro.index: ly_do = "Rời danh sách giá trị thật"
            elif phien >= GIU_TOI_DA: ly_do = f"Đủ {GIU_TOI_DA} phiên"
            if ly_do: lenh.loc[i, ["ngay_ban", "gia_ban", "ly_do_ban", "trang_thai"]] = [d, str(g), ly_do, "Đã bán"]
        # 3. tin hieu moi tai phien d
        cv = pd.DataFrame({"g20": g20.loc[d], "rsi": rsi.loc[d]}).dropna()
        dat = cv[(cv["g20"] <= -10) & (cv["rsi"] < 30)].sort_values("g20")
        for nh, ro_nhom, dieu_kien in [("A", list(ro.index), d in can_kiet), ("B", list(ro.index), True), ("C", list(vn100), True)]:
            if not dieu_kien: continue
            mo = lenh[(lenh["nhom"] == nh) & lenh["trang_thai"].isin(["Chờ mua", "Đang giữ"])]
            cho = TOI_DA - len(mo)
            vua_ban = set(lenh.loc[(lenh["nhom"] == nh) & (lenh["trang_thai"] == "Đã bán") & (lenh["ngay_ban"].map(lambda x: x in vt and vt[d] - vt[x] < 5)), "ma"])
            so_nh = sum(1 for x in mo["ma"] if x in (ngan_hang | ds_nh))
            for m, r in dat[dat.index.isin(ro_nhom)].iterrows():
                if cho <= 0: break
                if m in set(mo["ma"]) or m in vua_ban: continue
                if nh in "AB" and pd.notna(ro.at[m, "gia_mt_trung_vi"]) and (gia(d, m) or 0) >= float(ro.at[m, "gia_mt_trung_vi"]): continue
                if nh in "AB" and m in (ngan_hang | ds_nh):
                    if so_nh >= NGAN_HANG_TOI_DA: continue
                    so_nh += 1
                ld = f"{'Cạn kiệt HOSE; ' if nh == 'A' else ''}giảm {r['g20']:.1f}%/20 phiên, RSI {r['rsi']:.1f}"
                lenh.loc[len(lenh)] = [nh, m, d, "", "", "", ld, "Chờ mua", "", "", "", "", "", "", "", ""]
                cho -= 1

    # 4. cap nhat cot tinh toan
    for i in lenh.index:
        if lenh.at[i, "trang_thai"] not in ("Đang giữ", "Đã bán"): continue
        m, gm, sl = lenh.at[i, "ma"], float(lenh.at[i, "gia_mua"]), int(float(lenh.at[i, "so_cp"]))
        if lenh.at[i, "trang_thai"] == "Đã bán":
            gb, d_cuoi = float(lenh.at[i, "gia_ban"]), lenh.at[i, "ngay_ban"]
        else:
            gb, d_cuoi = (gia(D, m) or gm), D
        lenh.at[i, "gia_hien_tai"] = str(round(gb))
        lenh.at[i, "so_phien_giu"] = str(vt[d_cuoi] - vt[lenh.at[i, "ngay_mua"]])
        lenh.at[i, "lai_lo_pct"] = f"{(gb / gm - 1) * 100:.2f}"
        sau_phi = gb * (1 - PHI_BAN) / (gm * (1 + PHI_MUA)) - 1
        lenh.at[i, "lai_lo_sau_phi_pct"] = f"{sau_phi * 100:.2f}"
        lenh.at[i, "lai_lo_dong"] = str(round(sau_phi * gm * (1 + PHI_MUA) * sl))
    lenh.to_csv(f_lenh, index=False)

    # 5. tong ket tung nhom
    tk = []
    for nh in "ABC":
        x = lenh[lenh["nhom"] == nh]
        b = x[x["trang_thai"] == "Đã bán"]; s = pd.to_numeric(b["lai_lo_sau_phi_pct"], errors="coerce")
        g = x[x["trang_thai"] == "Đang giữ"]; sg = pd.to_numeric(g["lai_lo_sau_phi_pct"], errors="coerce")
        tk.append({"nhom": TEN_NHOM[nh], "so_lenh_da_ban": len(b), "so_lenh_lai": int((s > 0).sum()),
                   "ty_le_thang_pct": round((s > 0).mean() * 100, 1) if len(b) else "",
                   "lai_lo_tb_moi_lenh_pct": round(s.mean(), 2) if len(b) else "",
                   "tong_lai_lo_da_ban_dong": int(pd.to_numeric(b["lai_lo_dong"], errors="coerce").sum()),
                   "dang_giu": len(g), "lai_lo_tam_tinh_dang_giu_pct": round(sg.mean(), 2) if len(g) else "",
                   "cho_mua": int((x["trang_thai"] == "Chờ mua").sum())})
    pd.DataFrame(tk).to_csv(f"{OUT}/bot_gia_tri_tong_ket.csv", index=False)

    # 6. trang thai ro gia tri tai phien D
    r = pd.DataFrame(index=ro.index)
    r["nganh"] = ro["nganh"]
    r["gia_dong_cua"] = [gia(D, m) or "" for m in ro.index]
    r["gia_mt_trung_vi"] = ro["gia_mt_trung_vi"]
    r["con_cach_mt_pct"] = [round((float(ro.at[m, "gia_mt_trung_vi"]) / gia(D, m) - 1) * 100, 1) if gia(D, m) else "" for m in ro.index]
    r["giam_20_phien_pct"] = [round(g20.at[D, m], 1) if m in g20.columns and pd.notna(g20.at[D, m]) else "" for m in ro.index]
    r["rsi14"] = [round(rsi.at[D, m], 1) if m in rsi.columns and pd.notna(rsi.at[D, m]) else "" for m in ro.index]
    cvD = pd.DataFrame({"g20": g20.loc[D], "rsi": rsi.loc[D]}).dropna()
    datD = set(cvD[(cvD["g20"] <= -10) & (cvD["rsi"] < 30)].index)
    r["dat_qua_ban"] = ["CÓ" if m in datD else "" for m in ro.index]
    r.index.name = "ma"
    r.reset_index().to_csv(f"{OUT}/bot_gia_tri_ro.csv", index=False)
    open(f_tt, "w").write(f"da_xu_ly={D}\ncan_kiet_phien_D={'CO' if D in can_kiet else 'KHONG'}\n")
    return f"BOT gia tri: xu ly {so_ngay} phien den {D}, {len(lenh)} dong lenh giay"
