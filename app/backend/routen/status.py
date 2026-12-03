from fastapi import APIRouter
from app.backend import config, zeit
from app.backend.datasource import drossel as _drossel
from app.backend.modelle import StatusAntwort, QuelleStatus

router = APIRouter()


@router.get("/status", response_model=StatusAntwort)
def get_status():
    journal_pfad = config.TRADER_DIR / "journal.json"
    quellen = {}
    for host in ("query2.finance.yahoo.com", "www.ls-tc.de", "api.boerse-frankfurt.de"):
        gb = _drossel.gesperrt_bis(host)
        quellen[host] = QuelleStatus(gesperrt_bis=gb)

    return StatusAntwort(
        version=config.VERSION,
        zeit=zeit.ts_jetzt(),
        ls_handelszeit=zeit.ls_handelszeit(),
        quellen=quellen,
        journal_gefunden=journal_pfad.exists(),
    )
