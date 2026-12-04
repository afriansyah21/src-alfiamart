"""GET /v1/summaries: kartu ringkasan di dasbor, muncul tanpa owner bertanya (sesi 3).

Angka masih dari data contoh (stub). Teksnya ditulis LLM bila aktif dan lolos penjaga; kalau tidak, template.
"""
import logging
from typing import Literal

from fastapi import APIRouter, Depends, Header, Query

from ..config import settings
from ..llm_client import LLMClient, get_llm
from ..periods import PeriodName, now_wib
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
    scenario = x_stub_scenario if settings.stub_scenarios else None
    await apply_failure_scenario(scenario)
    data = build_summary(kind, period, now_wib(), scenario)
    if scenario is None:
        # Skenario uji (fallback, no_data) sengaja tidak memanggil LLM.
        data = await tulis_ringkasan(llm, data)
    logger.info("summary type=%s period=%s fallback=%s", kind, period, data.fallback)
    return SummaryResponse(data=data)
