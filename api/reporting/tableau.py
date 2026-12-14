"""Build an offline Tableau packaged workbook containing only staff aggregates."""
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

FIELDS = """
<column datatype="string" name="[month]" role="dimension" type="nominal"/>
<column datatype="string" name="[service]" role="dimension" type="nominal"/>
<column datatype="integer" name="[orders]" role="measure" type="quantitative"/>
<column datatype="real" default-format="c&quot;$&quot;#,##0.00" name="[revenue]" role="measure" type="quantitative"/>
"""


def sheet(title, measure, monthly):
    month = "[contracts].[none:month:nk]" if monthly else ""
    service = "[contracts].[none:service:nk]"
    metric = f"[contracts].[sum:{measure}:qk]"
    return f"""
    <worksheet name="{title}">
      <table>
        <view>
          <datasources><datasource caption="OpenGym" name="contracts"/></datasources>
          <datasource-dependencies datasource="contracts">
            {FIELDS}
            <column-instance column="[month]" derivation="None" name="[none:month:nk]" pivot="key" type="nominal"/>
            <column-instance column="[service]" derivation="None" name="[none:service:nk]" pivot="key" type="nominal"/>
            <column-instance column="[{measure}]" derivation="Sum" name="[sum:{measure}:qk]" pivot="key" type="quantitative"/>
          </datasource-dependencies>
          <aggregation value="true"/>
        </view>
        <style/>
        <panes><pane selection-relaxation-option="selection-relaxation-allow">
          <view><breakdown value="auto"/></view>
          <mark class="Bar"/>
          <encodings><color column="{service}"/><text column="{metric}"/></encodings>
          <style><style-rule element="mark"><format attr="mark-labels-show" value="true"/></style-rule></style>
        </pane></panes>
        <rows>{metric if monthly else service}</rows>
        <cols>{month if monthly else metric}</cols>
      </table>
    </worksheet>"""


def workbook(data: bytes) -> bytes:
    sheets = [
        ("Estimated revenue by service (USD)", "revenue", False),
        ("New orders by service", "orders", False),
        ("Monthly contract value (USD)", "revenue", True),
        ("New orders by month", "orders", True),
    ]
    views = "".join(sheet(*item) for item in sheets)
    zones = "".join(
        f'<zone h="{height}" id="{i+1}" name="{title}" w="50000" x="{i%2*50000}" y="{y}"/>'
        for i, (title, _, _) in enumerate(sheets)
        for y, height in [(0, 34000) if i < 2 else (34000, 66000)]
    )
    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<workbook version="10.5" source-platform="mac" xmlns:user="http://www.tableausoftware.com/xml/user">
  <preferences/>
  <datasources>
    <datasource caption="OpenGym" inline="true" name="contracts" version="10.5">
      <connection class="federated">
        <named-connections>
          <named-connection caption="OpenGym revenue" name="textscan.opengym">
            <connection class="textscan" directory="Data" filename="revenue.csv" password="" server=""/>
          </named-connection>
        </named-connections>
        <relation connection="textscan.opengym" name="revenue.csv" table="[revenue#csv]" type="table">
          <columns character-set="UTF-8" header="yes" locale="en_US" separator=",">
            <column datatype="string" name="month" ordinal="0"/>
            <column datatype="string" name="service" ordinal="1"/>
            <column datatype="integer" name="orders" ordinal="2"/>
            <column datatype="real" name="revenue" ordinal="3"/>
          </columns>
        </relation>
      </connection>
      {FIELDS}
    </datasource>
  </datasources>
  <worksheets>{views}</worksheets>
  <dashboards><dashboard name="OpenGym revenue">
    <style/><size maxheight="760" maxwidth="1200" minheight="760" minwidth="1200"/>
    <zones>{zones}</zones>
  </dashboard></dashboards>
  <windows saved-dpi-scale-factor="1" source-height="760">
    <window class="dashboard" name="OpenGym revenue">
      <viewpoints>{''.join(f'<viewpoint name="{s[0]}"><zoom type="entire-view"/></viewpoint>' for s in sheets)}</viewpoints>
      <active id="1"/>
    </window>
  </windows>
</workbook>"""
    buffer = BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as package:
        package.writestr("OpenGym.twb", xml)
        package.writestr("Data/revenue.csv", data)
    return buffer.getvalue()
