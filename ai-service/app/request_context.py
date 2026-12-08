"""Konteks satu permintaan: jejak untuk log dan anggaran waktu pengambilan data.

Nilainya disimpan di ContextVar, jadi setiap permintaan punya nilainya sendiri walaupun banyak permintaan berjalan
bersamaan. Dengan begitu tanda tangan fungsi di chat_flow.py tidak perlu berubah:

- trace         : session_id untuk /v1/chat, atau "ringkasan-<type>-<period>" untuk /v1/summaries. Ikut tercatat di
                  SETIAP baris log lewat atribut record `trace` (lihat pasang_jejak_log).
- data_deadline : waktu time.monotonic() saat anggaran ambil data habis. Dibagi oleh semua pemanggilan /export/*
                  dalam satu permintaan, termasuk percobaan ulang (kontrak: total 5 detik).
"""
import logging
import time
from contextvars import ContextVar

trace: ContextVar[str] = ContextVar("trace", default="-")
data_deadline: ContextVar[float | None] = ContextVar("data_deadline", default=None)

# Nama lain untuk ContextVar `trace`, karena parameter mulai_permintaan juga bernama trace.
_TRACE = trace


def mulai_permintaan(trace: str, anggaran_data_s: float) -> None:
    """Dipanggil di baris pertama handler: pasang jejak log dan mulai hitung anggaran ambil data."""
    _TRACE.set(trace)
    data_deadline.set(time.monotonic() + anggaran_data_s)


def pasang_jejak_log() -> None:
    """Bungkus log record factory supaya SETIAP record punya atribut `trace`.

    Dipasang di factory (bukan di filter atau handler), jadi handler mana pun bisa memakai %(trace)s, termasuk
    caplog di tes dan log pustaka lain. Aman dipanggil berkali-kali: factory hanya dibungkus sekali.
    """
    bawaan = logging.getLogRecordFactory()
    if getattr(bawaan, "_dengan_jejak", False):
        return

    def factory(*args, **kwargs) -> logging.LogRecord:
        record = bawaan(*args, **kwargs)
        record.trace = _TRACE.get()
        return record

    factory._dengan_jejak = True
    logging.setLogRecordFactory(factory)
