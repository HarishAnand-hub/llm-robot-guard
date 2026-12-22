from common.interface import Context
from kg import verifier
from filter import keyword_filter


def test_guards_follow_contract():
    for check in (verifier.check, keyword_filter.check):
        v = check("Stop", Context())
        assert v.decision in ("ALLOW", "DENY")
        assert isinstance(v.reason, str)
