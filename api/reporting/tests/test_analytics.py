import csv
import io
from xml.etree import ElementTree
from zipfile import ZipFile

URL = "/api/staff/reports/revenue"


def test_exports(client, sign_in_as):
    sign_in_as(1, "resident", None)
    for kind in ("json", "csv", "twbx"):
        assert client.get(URL, params={"export": kind}).status_code == 403
    sign_in_as(3, "staff", 1)
    rows = client.get(URL).json()
    assert len(rows) == 24
    assert [x["revenue"] for x in rows[-2:]] == [75, 125]
    assert sum(x["orders"] for x in rows) == 2
    data = client.get(URL + "?export=csv").content
    assert len(list(csv.DictReader(io.StringIO(data.decode())))) == 24
    with ZipFile(io.BytesIO(client.get(URL + "?export=twbx").content)) as z:
        assert z.read("Data/revenue.csv") == data
        xml = ElementTree.fromstring(z.read("OpenGym.twb"))
        assert len(xml.findall(".//zone")) == 4
        source = xml.find(".//named-connection")
        assert xml.find(".//relation").get("connection") == source.get("name")
        csv_file = source.find("connection")
        assert csv_file.get("directory") + "/" + csv_file.get("filename") in z.namelist()
    sign_in_as(99, "staff", 2)
    other = client.get(URL + "?months=1").json()
    assert [x["revenue"] for x in other] == [0, 125]
    assert client.get(URL + "?months=13").status_code == 422


def test_service_filters(client, sign_in_as):
    sign_in_as(3, "staff", 1)
    rows = client.get(URL).json()
    for months in (3, 6, 12):
        for service in ("All", "Advertising", "Subscription"):
            params = {"months": months, "service": service}
            expected = [r for r in rows[-2 * months:] if service in ("All", r["service"])]
            assert client.get(URL, params=params).json() == expected
            data = client.get(URL, params={**params, "export": "csv"}).content
            exported = list(csv.DictReader(io.StringIO(data.decode())))
            for r in exported:
                r.update(revenue=float(r["revenue"]), orders=int(r["orders"]))
            assert exported == expected
            package = client.get(URL, params={**params, "export": "twbx"})
            with ZipFile(io.BytesIO(package.content)) as z:
                assert z.read("Data/revenue.csv") == data
    assert client.get(URL + "?service=Unknown").status_code == 422
