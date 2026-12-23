"""Durchschnittslöhne je Land (ILOSTAT) für die Gehaltssortierung."""
from hss_job_finder import wages

CSV = """ref_area,source,indicator,sex,classif1,time,obs_value,obs_status,note_classif,note_indicator,note_source
DEU,BA:1,EAR_EMTA_SEX_CUR_NB,SEX_T,CUR_TYPE_USD,2021,4500,,,,
DEU,BA:1,EAR_EMTA_SEX_CUR_NB,SEX_T,CUR_TYPE_USD,2022,4646.541,,,,
DEU,BA:1,EAR_EMTA_SEX_CUR_NB,SEX_F,CUR_TYPE_USD,2023,4000,,,,
DEU,BA:1,EAR_EMTA_SEX_CUR_NB,SEX_T,CUR_TYPE_LCU,2023,4300,,,,
POL,BA:2,EAR_EMTA_SEX_CUR_NB,SEX_T,CUR_TYPE_USD,2025,2301.914,,,,
POL,BA:3,EAR_EMTA_SEX_CUR_NB,SEX_T,CUR_TYPE_USD,2025,2401.914,,,,
XYZ,BA:4,EAR_EMTA_SEX_CUR_NB,SEX_T,CUR_TYPE_USD,2025,999,,,,
"""


def test_parse_takes_latest_total_in_dollars_per_country():
    values = wages.parse(CSV)
    assert values == {"DE": {"usd": 4646.54, "year": 2022}, "PL": {"usd": 2351.91, "year": 2025}}


class FakeNet:
    def __init__(self, text=None): self.calls, self._text = 0, text
    def text(self, url, **kw):
        self.calls += 1
        if self._text is None:
            raise OSError("gesperrt")
        return self._text


def test_fetch_keeps_last_values_when_download_fails():
    state = {}
    assert wages.fetch(FakeNet(CSV), state, today="2026-12-16")["values"]["PL"]["usd"] == 2351.91
    net = FakeNet(CSV)
    wages.fetch(net, state, today="2026-12-20")
    assert net.calls == 0                                   # frisch genug, kein neuer Abruf
    assert wages.fetch(FakeNet(None), state, today="2027-03-01")["values"]["DE"]["year"] == 2022
