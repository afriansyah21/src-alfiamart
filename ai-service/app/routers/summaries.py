"""GET /v1/summaries: kartu ringkasan di dasbor, muncul tanpa owner bertanya (sesi 3).

Angka ringkasan sementara masih angka contoh dari build_summary (app/stub.py), dan hanya dipakai bila sumber datanya
data contoh (SampleData, USE_SAMPLE_DATA=true). Teksnya ditulis LLM bila aktif dan lolos penjaga; kalau tidak, template.

Dengan sumber lain (BackendData atau UnavailableData) angka contoh TIDAK BOLEH tampil seolah-olah angka toko, jadi
jawabannya facts: null, fallback: true, tanpa memanggil LLM. Ringkasan dari data asli dikerjakan di tugas L4.
"""
import logging
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query

from ..config import settings
from ..data_client import get_data_source
from ..llm_client import LLMClient, get_llm
from ..periods import PeriodName, now_wib
from ..request_context import mulai_permintaan
from ..ringkasan import tulis_ringkasan
from ..schemas import ERROR_RESPONSES, SummaryResponse
from ..stub import StubScenario, apply_failure_scenario, build_summary

logger = logging.getLogger("ai-service")
router = APIRouter(tags=["ringkasan"])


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
    if not get_data_source().is_sample:
        # Bukan data contoh: jangan tampilkan angka contoh. Sampai L4 selesai, jawabannya "data belum tersedia".
        data = build_summary(kind, period, now_wib(), "no_data")
    else:
        data = build_summary(kind, period, now_wib(), scenario)
        if scenario is None:
            # Skenario uji (fallback, no_data) sengaja tidak memanggil LLM.
            data = await tulis_ringkasan(llm, data)
    logger.info("summary type=%s period=%s fallback=%s", kind, period, data.fallback)
    return SummaryResponse(data=data)
