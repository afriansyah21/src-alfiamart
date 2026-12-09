"""GET /v1/summaries: kartu ringkasan di dasbor, muncul tanpa owner bertanya (sesi 3).

Alur menurut sumber data (app/data_client.py: get_data_source):
- Header X-Stub-Scenario aktif (STUB_SCENARIOS=true): jawaban skenario uji, tanpa LLM. Dengan sumber selain data contoh,
  skenario apa pun dijawab no_data, supaya angka contoh tidak pernah tampil seolah-olah angka toko.
- SampleData      : angka contoh dari build_summary (app/stub.py), teks dari tulis_ringkasan.
- BackendData     : angka dihitung dari data asli oleh app/fakta.py, teks template dari teks_template, lalu ditulis
                    ulang LLM lewat tulis_ringkasan (penjaga angka tetap berlaku; gagal = template, fallback true).
- UnavailableData, atau data gagal diambil (DataUnavailable): facts null, fallback true, tanpa LLM.

Log hanya memuat jenis, periode, sumber, fallback, dan jumlah baris (dari app/fakta.py). Angka bisnis, nama produk,
dan isi teks tidak dicatat.
"""
import logging
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query

from ..config import settings
from ..data_client import BackendData, DataUnavailable, SampleData, get_data_source
from ..fakta import ambil_fakta_penjualan, ambil_fakta_perubahan_harga
from ..llm_client import LLMClient, get_llm
from ..periods import PeriodName, now_wib, resolve_period
from ..request_context import mulai_permintaan
from ..ringkasan import teks_template, tulis_ringkasan
from ..schemas import ERROR_RESPONSES, SummaryData, SummaryPeriod, SummaryResponse
from ..stub import StubScenario, apply_failure_scenario, build_summary

logger = logging.getLogger("ai-service")
router = APIRouter(tags=["ringkasan"])

Jenis = Literal["sales", "price_changes"]


async def _dari_backend(kind: Jenis, period: PeriodName, now: datetime, sumber: BackendData,
                        llm: LLMClient) -> SummaryData:
    """Fakta dari data asli, teks template sebagai cadangan, lalu teks LLM bila lolos penjaga."""
    try:
        if kind == "sales":
            facts = await ambil_fakta_penjualan(sumber, period, now)
        else:
            facts = await ambil_fakta_perubahan_harga(sumber, period, now)
    except DataUnavailable as e:
        # Pesan DataUnavailable hanya memuat path, status, atau jenis error (tanpa isi data).
        logger.warning("ringkasan tanpa data type=%s period=%s alasan=%s", kind, period, e)
        return build_summary(kind, period, now, "no_data")

    awal, akhir = resolve_period(period, now)
    # SummaryData.text wajib terisi saat dibuat, padahal teks_template butuh SummaryData: isi sementara lalu diganti.
    data = SummaryData(type=kind, period=SummaryPeriod(name=period, from_=awal, to=akhir), facts=facts, text="-",
                       fallback=False, generated_at=now)
    data = data.model_copy(update={"text": teks_template(data)})
    return await tulis_ringkasan(llm, data)


@router.get("/summaries", response_model=SummaryResponse, responses=ERROR_RESPONSES, summary="Ringkasan untuk dasbor")
async def summaries(
    # `type` adalah nama bawaan Python, jadi di kode dinamai `kind`; di URL tetap ?type=
    kind: Literal["sales", "price_changes"] = Query(alias="type", description="Jenis ringkasan"),
    period: PeriodName = Query(default="kemarin", description="Periode yang sudah lewat, dihitung dalam WIB"),
    x_stub_scenario: StubScenario | None = Header(
        default=None, description="Khusus pengujian: fallback, no_data, slow, unavailable, crash"
    ),
    llm: LLMClient = Depends(get_llm),
) -> SummaryResponse:
    mulai_permintaan(f"ringkasan-{kind}-{period}", settings.data_timeout_s)
    scenario = x_stub_scenario if settings.stub_scenarios else None
    await apply_failure_scenario(scenario)
    now = now_wib()
    sumber = get_data_source()

    if scenario is not None:
        # Skenario uji (fallback, no_data) sengaja tidak memanggil LLM. Angka contoh hanya untuk data contoh.
        nama_sumber = "skenario"
        data = build_summary(kind, period, now, scenario if sumber.is_sample else "no_data")
    elif isinstance(sumber, SampleData):
        nama_sumber = "contoh"
        data = await tulis_ringkasan(llm, build_summary(kind, period, now, None))
    elif isinstance(sumber, BackendData):
        nama_sumber = "backend"
        data = await _dari_backend(kind, period, now, sumber, llm)
    else:
        # UnavailableData: backend belum disambungkan dan data contoh tidak diizinkan.
        nama_sumber = "tidak_tersedia"
        data = build_summary(kind, period, now, "no_data")

    logger.info("summary type=%s period=%s sumber=%s fallback=%s", kind, period, nama_sumber, data.fallback)
    return SummaryResponse(data=data)
