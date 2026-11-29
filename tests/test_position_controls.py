from types import SimpleNamespace as NS
import pytest
from test_execution_lifecycle import rig
from dashboard.backend.main import PositionCommand
from src import position_controls as controls
from src.config_loader import config
from src.database_manager import PartialExitIntent


@pytest.fixture
def management(rig,monkeypatch):
    """Inert position snapshot; the SQLite intent journal is real."""
    p=dict(identifier=22,ticket=11,symbol="GOLD",magic=config.trading.magic_number,type="BUY",volume=.2,sl=95,tp=110)
    state=dict(remaining_volume=.2)
    monkeypatch.setattr(controls,"db_manager",rig.db)
    monkeypatch.setattr(controls,"mt5_connector",NS(_safety_precheck=lambda **kw:None,get_fresh_tick=lambda:dict(bid=105,ask=106),
                     _normalize_volume=lambda v,s:v,_get_raw_symbol_info=lambda s:NS(trade_tick_size=.1)))
    manager=NS(_get_mt5_position=lambda _:p.copy(),get_position_state=lambda _:state,_get_database_position=lambda _:True,_persist_state=lambda _:True)
    monkeypatch.setattr(controls,"trade_manager",manager)
    return p,manager


@pytest.mark.parametrize("action",["partial","sl","tp","break_even","trailing"])
def test_guarded_ticket_management_observes_broker_change(rig,management,action):
    p,m=management
    def apply(a):
        if a=="partial":
            p["volume"]=.1
        else:
            p["tp" if a=="tp" else "sl"]=115 if a=="tp" else 100
        return NS(uncertain=False,success=True,new_value=.1 if a=="partial" else 100)
    m._partial_close=lambda *_:apply("partial")
    m._modify_sl=lambda *_:apply("sl")
    m.check_break_even=lambda *_:apply("break_even")
    m.check_trailing_stop=lambda *_:apply("trailing")
    controls.mt5_connector.modify_position=lambda *a,**kw:apply("tp")
    body=PositionCommand(identifier=22,volume=.2,sl=95,tp=110,action=action,value={"partial":.1,"sl":100,"tp":115}.get(action))
    assert controls.manage(11,body)["success"]
    with pytest.raises(ValueError,match="changed"):
        controls.manage(11,body)


def test_uncertain_partial_survives_restart_and_foreign_magic_is_denied(rig,management):
    p,m=management
    cmd=PositionCommand(identifier=22,volume=.2,sl=95,tp=110,action="partial",value=.1)
    p["magic"]=0
    with pytest.raises(ValueError,match="changed"):
        controls.manage(11,cmd)
    p["magic"]=config.trading.magic_number
    m._partial_close=lambda *_:NS(success=False,uncertain=True)
    assert controls.manage(11,cmd)["status"]=="unresolved"
    assert rig.reopen().query(PartialExitIntent)[0].status=="pending"
    with pytest.raises(ValueError,match="unresolved"):
        controls.manage(11,cmd)
