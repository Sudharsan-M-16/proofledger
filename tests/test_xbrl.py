from dataclasses import replace

from proofledger.evidence import APPLE
from proofledger.study import digest
from proofledger.xbrl import check


def test_xbrl_filters_period_entity_dimensions_and_units(tmp_path):
    raw = b"""
    <html><body>
    <xbrli:context id="annual"><xbrli:identifier>0000320193</xbrli:identifier>
      <xbrli:startDate>2024-01-01</xbrli:startDate><xbrli:endDate>2024-12-31</xbrli:endDate></xbrli:context>
    <xbrli:context id="quarter"><xbrli:identifier>0000320193</xbrli:identifier>
      <xbrli:startDate>2024-10-01</xbrli:startDate><xbrli:endDate>2024-12-31</xbrli:endDate></xbrli:context>
    <xbrli:context id="segment"><xbrli:identifier>0000320193</xbrli:identifier><xbrli:segment/>
      <xbrli:startDate>2024-01-01</xbrli:startDate><xbrli:endDate>2024-12-31</xbrli:endDate></xbrli:context>
    <xbrli:context id="other"><xbrli:identifier>0000000001</xbrli:identifier>
      <xbrli:startDate>2024-01-01</xbrli:startDate><xbrli:endDate>2024-12-31</xbrli:endDate></xbrli:context>
    <xbrli:unit id="usd"><xbrli:measure>iso4217:USD</xbrli:measure></xbrli:unit>
    <ix:nonFraction id="f1" name="us-gaap:NetIncomeLoss" contextRef="annual" unitRef="usd" scale="6" sign="-">12</ix:nonFraction>
    <ix:nonFraction id="f2" name="us-gaap:NetIncomeLoss" contextRef="quarter" unitRef="usd" scale="6">13</ix:nonFraction>
    <ix:nonFraction id="f3" name="us-gaap:NetIncomeLoss" contextRef="segment" unitRef="usd" scale="6">14</ix:nonFraction>
    <ix:nonFraction id="f4" name="us-gaap:NetIncomeLoss" contextRef="other" unitRef="usd" scale="6">15</ix:nonFraction>
    </body></html>
    """
    path = tmp_path / "xbrl.html"
    path.write_bytes(raw)
    source = replace(APPLE, file=str(path), sha256=digest(raw))
    args = (source, "us-gaap:NetIncomeLoss", "2024-01-01", "2024-12-31")
    result = check(*args, "USD", "-12000000")
    assert result["status"] == "matched"
    assert [fact["id"] for fact in result["facts"]] == ["f1"]
    assert check(*args, "USD", "12000000")["status"] == "mismatch"
    assert check(*args, "EUR")["status"] == "missing"
