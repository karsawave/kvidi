import datetime as dt
import json

import pytest

import gate
import progress
from conftest import CHANNELS

KEPALA = "tanggal,channel,subscriber,jam_tonton,views_shorts_90,upload_90\n"


def hitung(tmp_path, isi, hari="2026-12-20"):
    f = tmp_path / "statistik.csv"
    f.write_text(KEPALA + isi, encoding="utf-8")
    (tmp_path / "channels.json").write_text(json.dumps(CHANNELS), encoding="utf-8")
    return progress.hitung(f, dt.date.fromisoformat(hari))


def test_sisa_dan_tercapai(tmp_path):
    z = hitung(tmp_path, "2026-12-20,homelab,600,3.200,0,4")["homelab"]
    assert z["fan_funding"]["tercapai"] is True
    iklan = z["iklan"]
    assert iklan["sisa"] == {"subscriber": 400, "jam_tonton": 800, "views_shorts_90": 10_000_000}
    assert iklan["tercapai"] is False and iklan["perkiraan"] is None


def test_shorts_bisa_menggantikan_jam(tmp_path):
    assert hitung(tmp_path, "2026-12-20,homelab,1000,0,10000000,3")["homelab"]["iklan"]["tercapai"] is True


def test_syarat_berubah_1_februari(tmp_path):
    baris = "2027-02-01,homelab,1000,4000,0,3"
    assert hitung(tmp_path, baris, "2027-01-31")["homelab"]["iklan"]["tercapai"] is True
    assert hitung(tmp_path, baris, "2027-02-01")["homelab"]["iklan"]["sisa"]["jam_tonton"] == 4000


def test_perkiraan_memakai_syarat_baru_kalau_lewat_februari(tmp_path):
    # 10 jam dan 10 subscriber per hari. Sisa 500 jam = 8 Februari, jadi targetnya 8.000 jam.
    isi = "2026-12-10,homelab,1000,3400,0,3\n2026-12-20,homelab,1100,3500,0,3"
    assert hitung(tmp_path, isi)["homelab"]["iklan"]["perkiraan"] == "2028-03-14"
    isi = "2026-12-10,homelab,1000,3600,0,3\n2026-12-20,homelab,1100,3800,0,3"
    assert hitung(tmp_path, isi)["homelab"]["iklan"]["perkiraan"] == "2026-12-30"


def test_upload_kurang(tmp_path):
    z = hitung(tmp_path, "2026-12-20,homelab,600,3200,0,2")["homelab"]["fan_funding"]
    assert z["tercapai"] is False and z["sisa"]["upload_90"] == 1


@pytest.mark.parametrize("isi", ["20/12/2026,homelab,1,1,1,1", "2026-12-20,lain,1,1,1,1", "2026-12-20,homelab,1K,1,1,1", ""])
def test_data_salah(tmp_path, isi):
    with pytest.raises(gate.Gagal):
        hitung(tmp_path, isi)
