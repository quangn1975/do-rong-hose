"""Du phong GitHub cho Kho du lieu chung khoan Mr Son (file Google "8. Du phong GitHub").

Chay tren GitHub, khong can may BOT. Cach goi:
  python du_phong_kho.py lay        -> lay so ca thi truong tu iBoard SSI (du phong: SSI API v3),
                                       ghi vao file 8 voi "Moc lay" = 11:30 / 14:30 / Dong cua (tu tinh theo gio)
  python du_phong_kho.py kiem_tra   -> ~17:00: xem kho (Google Sheet 1, 2, 3 do may BOT chep) co so hom nay chua;
                                       thieu thi bao dien thoai va ghi Nhat ky chay (so du phong da nam san o file 8)
Khoa nam trong GitHub Secrets: GOOGLE_SA_JSON (tai khoan may), NTFY_TOPIC, SSI_API_KEY, SSI_API_SECRET. Khong in khoa.
File 8 chi giu SO_PHIEN_GIU phien gan nhat de khong vuot gioi han o cua Google Sheet.
"""
import json, os, sys, time
from datetime import datetime, timezone, timedelta
import requests

VN = timezone(timedelta(hours=7))
NOW = datetime.now(VN)
FILE8 = "15Qcg3dO_9_MSmz_Cz7GAZQLs1KeontfG6EImnOszxrA"
FILE1 = "1YaZGMJlVCaKaOtA_hwGKBOwyCOdHAWq_TLIEl6zMkMI"
FILE2 = "14DPC5E67Zoxicpw9nlJGWmDk8izxH64gRUjDyGH1bqo"
FILE3 = "1-jfweRQXbmIZH-gHflBhPZWqPvUrpT4_PMcPWg83hjw"
SO_PHIEN_GIU = int(os.getenv("SO_PHIEN_GIU", "10"))
SAN = {"hose": "HOSE", "hnx": "HNX", "upcom": "UPCoM"}
CHI_SO = [("VNINDEX", "VN-Index"), ("VN30", "VN30"), ("VN100", "VN100"), ("HNXINDEX", "HNX-Index"),
          ("HNXUPCOMINDEX", "UPCoM-Index"), ("VNMIDCAP", "VNMidcap"), ("VNSMALLCAP", "VNSmallcap")]
KHOA = [v for v in (os.getenv(k, "") for k in ("SSI_API_KEY", "SSI_API_SECRET", "NTFY_TOPIC")) if v]


def log(*a):
    s = " ".join(str(x) for x in a)
    for v in KHOA:
        s = s.replace(v, "***")
    print(s, flush=True)
    return s


def so(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def tron(x, n):
    return "" if x is None else round(x, n)


def gui_ntfy(tieu_de, noi_dung):
    kenh = os.getenv("NTFY_TOPIC", "")
    if not kenh:
        return
    try:
        requests.post("https://ntfy.sh/", json={"topic": kenh, "title": tieu_de, "message": noi_dung}, timeout=15)
    except requests.RequestException:
        pass


# ---------- Google Sheet ----------
_gc = None


def gs():
    global _gc
    if _gc is None:
        import gspread
        _gc = gspread.service_account_from_dict(json.loads(os.environ["GOOGLE_SA_JSON"]))
    return _gc


def ghi_tab(ten_tab, dong_moi, ngay, moc):
    """Thay cac dong (ngay, moc) cu bang dong_moi; giu SO_PHIEN_GIU ngay gan nhat; phien moi o tren."""
    tab = gs().open_by_key(FILE8).worksheet(ten_tab)
    # File 8 dung dinh dang Viet Nam: ghi RAW (giu kieu so) va doc UNFORMATTED de "6.61" khong thanh ngay/chu
    cu = tab.get_all_values(value_render_option="UNFORMATTED_VALUE")
    tieu_de, du_lieu = cu[0], [d for d in cu[1:] if any(o not in ("", None) for o in d)]
    so_cot = len([c for c in tieu_de if c])
    du_lieu = [(list(d) + [""] * so_cot)[:so_cot] for d in du_lieu]
    giu = [d for d in du_lieu if not (str(d[0]) == ngay and d[so_cot - 1] == moc)]
    tat_ca = [["" if o is None else o for o in d] for d in dong_moi] + giu
    cac_ngay = sorted({str(d[0]) for d in tat_ca}, reverse=True)[:SO_PHIEN_GIU]
    tat_ca = [d for d in tat_ca if str(d[0]) in cac_ngay]
    thu_tu = {"Đóng cửa": 0, "14:30": 1, "11:30": 2}
    tat_ca.sort(key=lambda d: (str(d[0]), -thu_tu.get(d[so_cot - 1], 3)), reverse=True)
    trang = max(0, len(du_lieu) - len(tat_ca))
    vung = tat_ca + [[""] * so_cot for _ in range(trang)]
    if tab.row_count < len(vung) + 1:
        tab.add_rows(len(vung) + 1 - tab.row_count)
    if vung:
        tab.update(vung, "A2", value_input_option="RAW")
    time.sleep(2)
    return len(dong_moi)


def nhat_ky(viec, ket_qua, bu=""):
    try:
        tab = gs().open_by_key(FILE8).worksheet("Nhật ký chạy")
        tab.insert_row([NOW.strftime("%Y-%m-%d"), NOW.strftime("%H:%M"), viec, ket_qua, bu], 2,
                       value_input_option="RAW")
    except Exception as e:
        log("khong ghi duoc nhat ky:", type(e).__name__, str(e)[:200])


# ---------- Nguon so ----------
H_IBOARD = {"Referer": "https://iboard.ssi.com.vn/", "Origin": "https://iboard.ssi.com.vn",
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def iboard():
    """3 lan goi cho ca 3 san. Tra ve danh sach dong co phieu (dict)."""
    tat_ca = []
    for san in SAN:
        try:
            r = requests.get(f"https://iboard-query.ssi.com.vn/stock/exchange/{san}", headers=H_IBOARD, timeout=30)
            r.raise_for_status()
            d = r.json()
        except Exception as e:
            # Tu 28/12/2026 co phieu HNX chuyen sang HOSE: san HNX co the trong/loi, khong lam hong ca luot
            if san == "hnx":
                log("iBoard HNX loi/trong, bo qua:", type(e).__name__)
                continue
            raise
        d = d.get("data", d) if isinstance(d, dict) else d
        for x in d or []:
            if str(x.get("stockType", "")).lower() == "s":
                x["_san"] = SAN[san]
                tat_ca.append(x)
        time.sleep(1.5)
    if len(tat_ca) < 1000:
        raise RuntimeError(f"iBoard chi tra {len(tat_ca)} ma")
    return tat_ca


def ro_iboard(ten):
    """Danh sach ma cua ro VN30/VN100 tu iBoard (co the khong co: tra ve rong)."""
    try:
        r = requests.get(f"https://iboard-query.ssi.com.vn/stock/group/{ten}", headers=H_IBOARD, timeout=30)
        r.raise_for_status()
        d = r.json()
        d = d.get("data", d) if isinstance(d, dict) else d
        return {x.get("stockSymbol") for x in d or [] if x.get("stockSymbol")}
    except Exception as e:
        log("khong lay duoc ro", ten, type(e).__name__, str(e)[:120])
        return set()


_ssi = None


def ssi():
    """Dang nhap SSI API v3 MOT lan moi luot chay."""
    global _ssi
    if _ssi is None:
        r = requests.post("https://api.ssi.com.vn/api/v3/auth/token",
                          json={"apiKey": os.environ["SSI_API_KEY"], "apiSecret": os.environ["SSI_API_SECRET"]}, timeout=30)
        r.raise_for_status()
        j = r.json()
        tok = (j.get("data") or j).get("accessToken")
        if not tok:
            raise RuntimeError("SSI khong tra accessToken")
        _ssi = {"Authorization": "Bearer " + tok}
    return _ssi


def ssi_get(path, **params):
    time.sleep(1.1)
    for cho in (5, 15, 60, None):   # 429: SSI dang chan vi luot "Lay so SSI" vua chay cung khoa -> cho roi thu lai
        r = requests.get("https://api.ssi.com.vn/api/v3/data/" + path, headers=ssi(), params=params, timeout=30)
        if r.status_code != 429 or cho is None:
            break
        log("SSI 429, cho", cho, "giay")
        time.sleep(cho)
    r.raise_for_status()
    j = r.json()
    return (j.get("data") if isinstance(j, dict) else j) or []


def khop_chi_so(ma, ngay, dong):
    """KL/GT KHOP LENH cua chi so tu indexSummary (giong kho nhom 1: totalMatch, totalMatchValue).
    indexSummary chi tra phien moi nhat -> chi nhan khi indexValue trung diem dong cua ohlc cua ngay."""
    try:
        d = ngay.replace("-", "/")
        r = ssi_get("indexSummary", index=ma, **{"from": d, "to": d})
        r = r if isinstance(r, list) else [r]
        for x in r:
            td = str(x.get("tradingDate") or "")[:10].replace("/", "-")
            if td and td != ngay:
                continue
            if dong is None or so(x.get("indexValue")) is None or abs(so(x.get("indexValue")) - dong) > 0.05:
                continue
            return so(x.get("totalMatch")), so(x.get("totalMatchValue"))
        log("chi so", ma, "indexSummary khong khop ngay", ngay, "-> bo trong KL/GT")
    except Exception as e:
        log("loi indexSummary", ma, type(e).__name__, str(e)[:150])
    return None, None


def chi_so(ngay):
    """OHLC + KL + GT cua 7 chi so (SSI API v3). Loi chi so nao thi bo qua chi so do."""
    tu = (datetime.strptime(ngay, "%Y-%m-%d") - timedelta(days=12)).strftime("%Y/%m/%d")
    den = ngay.replace("-", "/")
    kq = []
    for ma, ten in CHI_SO:
        try:
            r = ssi_get("ohlc", symbol=ma, timeFrame="1d", pageIndex=1, pageSize=50,
                        **{"from": tu + " 00:00:00", "to": den + " 23:59:59"})
            r = sorted(r, key=lambda x: str(x.get("tradingDate")))
            hom = [x for x in r if str(x.get("tradingDate"))[:10].replace("/", "-") == ngay]
            if not hom:
                log("chi so", ma, "chua co so ngay", ngay)
                continue
            h = hom[-1]
            if not (so(h.get("volume")) or 0) > 0:
                # Chi so ngung tinh (vd HNX-Index sau khi HNX chuyen HOSE 28/12/2026): khong ghi dong KL 0, gia lap
                log("chi so", ma, "KL 0 ngay", ngay, "-> bo qua")
                continue
            truoc = [x for x in r if str(x.get("tradingDate"))[:10].replace("/", "-") < ngay]
            dong, dong_truoc = so(h.get("close")), so(truoc[-1].get("close")) if truoc else None
            pct = (dong / dong_truoc - 1) * 100 if dong and dong_truoc else None
            kl, gt = khop_chi_so(ma, ngay, dong)
            kq.append([ngay, ten, tron(so(h.get("open")), 2), tron(so(h.get("high")), 2), tron(so(h.get("low")), 2),
                       tron(dong, 2), tron(pct, 2), tron(kl, 0), tron(gt / 1e9 if gt else None, 2)])
        except Exception as e:
            log("loi chi so", ma, type(e).__name__, str(e)[:150])
    return kq


def do_rong(ds, ten):
    tang = giam = dung = tran = san = 0
    kl_tang = kl_giam = 0.0
    for x in ds:
        gia, tc = so(x.get("matchedPrice")), so(x.get("refPrice"))
        kl = so(x.get("nmTotalTradedQty")) or 0
        if not gia or not tc:
            continue
        if gia > tc:
            tang += 1; kl_tang += kl
        elif gia < tc:
            giam += 1; kl_giam += kl
        else:
            dung += 1
        if so(x.get("ceiling")) and gia >= so(x.get("ceiling")):
            tran += 1
        if so(x.get("floor")) and gia <= so(x.get("floor")):
            san += 1
    trin = (tang / giam) / (kl_tang / kl_giam) if giam and kl_giam and kl_tang else None
    return [ten, tang, giam, dung, tran, san, int(kl_tang), int(kl_giam), tron(trin, 2)]


def moc_lay():
    hm = (NOW.hour, NOW.minute)
    if os.getenv("MOC_LAY"):
        return os.environ["MOC_LAY"]
    if NOW.weekday() >= 5 or hm >= (15, 0):
        return "Đóng cửa"
    return "14:30" if hm >= (13, 0) else "11:30"


def viec_lay():
    moc = moc_lay()
    ds = iboard()
    ngay_so = max(str(x.get("tradingDate", "")) for x in ds)
    ngay = f"{ngay_so[:4]}-{ngay_so[4:6]}-{ngay_so[6:8]}"
    if moc != "Đóng cửa" and ngay != NOW.strftime("%Y-%m-%d"):
        return log(f"Hom nay khong co phien (so moi nhat {ngay}), bo qua moc {moc}"), 0
    ds = [x for x in ds if str(x.get("tradingDate")) == ngay_so]
    gia, kn = [], []
    for x in sorted(ds, key=lambda x: -(so(x.get("nmTotalTradedValue")) or 0)):
        dong = so(x.get("matchedPrice")) or so(x.get("priorClosePrice"))
        kl = so(x.get("nmTotalTradedQty")) or 0
        gia.append([ngay, x.get("stockSymbol"), x["_san"], tron((so(x.get("openPrice")) or 0) / 1000 or None, 2),
                    tron((so(x.get("highest")) or 0) / 1000 or None, 2), tron((so(x.get("lowest")) or 0) / 1000 or None, 2),
                    tron(dong / 1000 if dong else None, 2), tron(so(x.get("priceChangePercent")), 2), int(kl),
                    tron((so(x.get("nmTotalTradedValue")) or 0) / 1e9, 3), int(so(x.get("ptTotalTradedQty")) or 0), moc])
        bm, bb = so(x.get("buyForeignQtty")) or 0, so(x.get("sellForeignQtty")) or 0
        gm, gb = (so(x.get("buyForeignValue")) or 0) / 1e9, (so(x.get("sellForeignValue")) or 0) / 1e9
        if bm or bb:
            kn.append([ngay, x.get("stockSymbol"), int(bm), int(bb), tron(gm, 3), tron(gb, 3), tron(gm - gb, 3), "", moc])
    kn.sort(key=lambda d: -abs(d[6]))
    # Chi tinh san con co phieu giao dich (HNX co the khong con co phieu tu 28/12/2026)
    rong = [[ngay] + do_rong(c, s) + [moc] for s in SAN.values()
            for c in [[x for x in ds if x["_san"] == s]] if len(c) >= 20]
    for ro in ("VN30", "VN100"):
        ma = ro_iboard(ro)
        if ma:
            rong.append([ngay] + do_rong([x for x in ds if x.get("stockSymbol") in ma], ro) + [moc])
    cs = []
    if moc == "Đóng cửa":   # chi goi SSI sau dong cua, tranh khung gio BOT cu dang dung SSI
        try:
            cs = [d + [moc] for d in chi_so(ngay)]
        except Exception as e:
            log("SSI API loi, bo qua chi so:", type(e).__name__, str(e)[:150])
    n = {"Giá cổ phiếu": ghi_tab("Giá cổ phiếu", gia, ngay, moc), "Khối ngoại": ghi_tab("Khối ngoại", kn, ngay, moc),
         "Độ rộng sàn": ghi_tab("Độ rộng sàn", rong, ngay, moc)}
    if cs:
        n["Chỉ số"] = ghi_tab("Chỉ số", cs, ngay, moc)
    kq = f"OK {ngay} mốc {moc}: " + ", ".join(f"{k} {v}" for k, v in n.items())
    nhat_ky(f"Lấy số ({moc})", log(kq))
    return kq, len(gia)


def viec_kiem_tra():
    """Kho (Sheet 1/2/3 do may BOT chep luc 16:45) co so hom nay chua? Thieu thi bao."""
    hom_nay = NOW.strftime("%Y-%m-%d")
    ds = iboard()
    ngay_so = max(str(x.get("tradingDate", "")) for x in ds)
    if f"{ngay_so[:4]}-{ngay_so[4:6]}-{ngay_so[6:8]}" != hom_nay:
        return log("Hom nay khong co phien, khong kiem tra")
    # Bao dam file 8 da co so dong cua hom nay (lam moc so sanh)
    cs8 = gs().open_by_key(FILE8).worksheet("Chỉ số").get_all_values(value_render_option="UNFORMATTED_VALUE")
    hn8 = [d for d in cs8[1:] if d and str(d[0]) == hom_nay and d[-1] == "Đóng cửa"]
    # Luot 15:2x hay thieu: indexSummary chua chot (KL/GT trong) hoac SSI 429 (thieu chi so) -> toi lay lai
    if len(hn8) < 6 or any(len(d) < 9 or d[7] in ("", None) for d in hn8):
        viec_lay()
        cs8 = gs().open_by_key(FILE8).worksheet("Chỉ số").get_all_values(value_render_option="UNFORMATTED_VALUE")
    vni8 = [so(d[5]) for d in cs8[1:] if d and str(d[0]) == hom_nay and d[1] == "VN-Index" and d[-1] == "Đóng cửa"]
    thieu = []
    # Gia: phai co >= 600 ma hom nay (kho chi giu ma co giao dich, 800-930 ma/phien), khoi ngoai >= 200; Chi so: VN-Index dong cua cua kho phai khop so chot (kho chep ca trong phien nen chi co ngay chua du)
    for ma_file, tab, ten, toi_thieu in ((FILE1, "Giá cổ phiếu", "giá", 600), (FILE2, "Khối ngoại", "khối ngoại", 200),
                                         (FILE3, "Độ rộng sàn", "độ rộng", 2)):  # HOSE + UPCoM (HNX co the khong con tu 28/12/2026)
        try:
            cot = gs().open_by_key(ma_file).worksheet(tab).col_values(1)
            if cot.count(hom_nay) < toi_thieu:
                thieu.append(f"{ten} ({cot.count(hom_nay)} dòng)")
        except Exception as e:
            thieu.append(f"{ten} (không đọc được: {type(e).__name__})")
        time.sleep(2)
    try:
        cs1 = gs().open_by_key(FILE1).worksheet("Chỉ số").get_all_values(value_render_option="UNFORMATTED_VALUE")
        vni1 = [so(d[5]) for d in cs1[1:] if d and str(d[0]) == hom_nay and d[1] == "VN-Index"]
        if vni8 and vni8[0] is not None and (not vni1 or vni1[0] is None or abs(vni1[0] - vni8[0]) > 0.05):
            thieu.append(f"chỉ số chưa chốt (kho {vni1[0] if vni1 else 'trống'}, chốt {vni8[0]})")
    except Exception as e:
        thieu.append(f"chỉ số (không đọc được: {type(e).__name__})")
    if thieu:
        nd = f"Kho chưa có số {hom_nay}: {', '.join(thieu)}. Bản dự phòng đã nằm trong file 8; máy BOT bật lại sẽ tự bù."
        nhat_ky("Kiểm tra 17:00", log(nd), "Chờ máy BOT bù")
        gui_ntfy("Kho thiếu số hôm nay", nd)
    else:
        nhat_ky("Kiểm tra 17:00", log(f"Kho đủ số {hom_nay}"), "Không cần")


if __name__ == "__main__":
    viec = sys.argv[1] if len(sys.argv) > 1 else "lay"
    try:
        viec_kiem_tra() if viec == "kiem_tra" else viec_lay()
    except Exception as e:
        nd = log("HONG:", type(e).__name__, str(e)[:300])
        nhat_ky("Kiểm tra 17:00" if viec == "kiem_tra" else "Lấy số", nd)
        gui_ntfy("Dự phòng GitHub hỏng", nd)
        sys.exit(1)
