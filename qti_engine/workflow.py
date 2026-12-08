"""Paper-only orchestration boundary: intent -> Shield -> paper simulator -> Journal."""
from dataclasses import asdict
from .models import TradeIntent, InstrumentSpec
from .shield import Shield
from .paper import PaperEngine
from .journal import Journal

class PaperWorkflow:
    def __init__(self, shield=None, paper_engine=None, journal=None, notifier=None):
        self.shield=shield or Shield()
        self.paper_engine=paper_engine or PaperEngine()
        self.journal=journal or Journal()
        self.notifier=notifier

    def _notify(self,text):
        if self.notifier is None: return
        try:
            self.notifier.send(text)
        except Exception as exc:
            self.journal.record("notification_error", {"error":type(exc).__name__})

    def process(self, intent: TradeIntent, spec: InstrumentSpec, open_risk_usdt=0.0,
                daily_realized_pnl_usdt=0.0):
        self.journal.record("signal_received", {"intent":intent.to_dict(),
                                                "instrument_spec":asdict(spec)})
        approval=self.shield.approve(intent,spec,open_risk_usdt,daily_realized_pnl_usdt)
        self.journal.record("shield_decision", {"signal_id":intent.signal_id,
                                                "approval":asdict(approval)})
        if not approval.approved:
            self.journal.record("paper_rejected", {"signal_id":intent.signal_id,
                                                   "reason":approval.reason})
            self._notify(f"QTI PAPER: сигнал {intent.symbol} отклонён Shield: {approval.reason}")
            return {"status":"rejected","reason":approval.reason,"approval":approval}
        try:
            position=self.paper_engine.open_position(intent,spec,approval)
        except Exception as exc:
            self.journal.record("paper_engine_error", {"signal_id":intent.signal_id,
                                                       "error":type(exc).__name__})
            raise
        self.journal.record("paper_position_opened", {"position":asdict(position)})
        self._notify(f"QTI PAPER: открыта виртуальная позиция {position.side} {position.symbol}, qty={position.quantity}, entry={position.entry_fill}, SL={position.stop}, TP={position.target}. Реальные ордера отключены.")
        return {"status":"paper_opened","approval":approval,"position":position}
