import pytest
from custom_components.abc_council_bin_collection.coordinator import BinCollectionDataUpdateCoordinator


def test_parse_html_single_and_multiple_dates():
    coord = BinCollectionDataUpdateCoordinator.__new__(BinCollectionDataUpdateCoordinator)
    html = '''
    <div class="heading bg-black">Domestic</div><hr></div>
    <div class="col-sm-12 col-md-9">
      <h4><i class="fa fa-calendar"></i> 01/01/2025 </h4>
      <h4><i class="fa fa-calendar"></i> 15/01/2025 </h4>
    </div><div class="col-sm-12 col-md-3">
    '''

    result = BinCollectionDataUpdateCoordinator._parse_html(coord, html)
    assert "Domestic Collections" in result
    assert result["Domestic Collections"][0] == "2025-01-01"
    assert result["Domestic Collections"][1] == "2025-01-15"


def test_parse_html_malformed_html(caplog):
    coord = BinCollectionDataUpdateCoordinator.__new__(BinCollectionDataUpdateCoordinator)
    html = '<div>no relevant markers here</div>'
    result = BinCollectionDataUpdateCoordinator._parse_html(coord, html)
    # Should still include keys but with default "No collection scheduled"
    assert result["Domestic Collections"] == ["No collection scheduled"]
    assert result["Recycling Collections"] == ["No collection scheduled"]
    assert result["Garden/Food Collections"] == ["No collection scheduled"]
    assert "No recognised bin collection sections" in caplog.text


def test_parse_html_uk_date_format():
    coord = BinCollectionDataUpdateCoordinator.__new__(BinCollectionDataUpdateCoordinator)
    # Test an ambiguous date like 04/11/2026 (Nov 4th). If parsed as US, it becomes April 11th.
    html = '''
    <div class="heading bg-green">Recycling</div><hr></div>
    <div class="col-sm-12 col-md-9">
      <h4><i class="fa fa-calendar"></i> 04/11/2026 </h4>
    </div><div class="col-sm-12 col-md-3">
    '''
    result = BinCollectionDataUpdateCoordinator._parse_html(coord, html)
    assert "Recycling Collections" in result
    # We expect 2026-11-04 (Nov 4th). If the bug existed, it would return 2026-04-11.
    assert result["Recycling Collections"][0] == "2026-11-04"


@pytest.mark.parametrize("divider", [
    '<div class="col-sm-12 col-md-3 extra"></div>',
    '<div class=" col-sm-12  \n col-md-3 "></div>',
    '',
])
def test_adjacent_bins_keep_their_own_dates(divider):
    coord = BinCollectionDataUpdateCoordinator.__new__(BinCollectionDataUpdateCoordinator)
    html = f'''
    <div class="heading bg-black">Domestic</div><hr></div>
    <div class="col-sm-12 col-md-9">
        <div><h4><i class="fa fa-calendar"></i> <span>2025-11-04</span> </h4></div>
    </div>{divider}
    <h4><i class="fa fa-calendar"></i> 02/01/2025 </h4>
    <div class="heading bg-green">Recycling</div><hr></div>
    <div class="col-sm-12 col-md-9">
        <h4><i class="fa fa-calendar"></i> 3 November 2025 </h4>
    </div><div class="col-sm-12 col-md-3">
    '''
    result = coord._parse_html(html)
    assert result["Domestic Collections"] == ["2025-11-04"]
    assert result["Recycling Collections"] == ["2025-11-03"]
    assert result["Garden/Food Collections"] == ["No collection scheduled"]


@pytest.mark.parametrize("column", [
    '<div class="changed"><h4><i class="fa fa-calendar"></i> <span>2025-11-04</span> </h4></div>',
    '<div class="col-sm-12 col-md-9"><h4><i class="fa fa-calendar"></i> <span>2025-11-04</span> </h4>',
])
def test_incomplete_date_column_does_not_consume_the_next_bin(column, caplog):
    coord = BinCollectionDataUpdateCoordinator.__new__(BinCollectionDataUpdateCoordinator)
    html = f'''
    <div class="heading bg-black">Domestic</div><hr></div>
    {column}
    <div class="heading bg-brown">Garden</div><hr></div>
    <div class="col-sm-12 col-md-9">
        <h4><i class="fa fa-calendar"></i> 05/01/2025 </h4>
    </div><div class="col-sm-12 col-md-3">
    '''
    result = coord._parse_html(html)
    assert result["Domestic Collections"] == ["No collection scheduled"]
    assert result["Garden/Food Collections"] == ["2025-01-05"]
    assert "Domestic Collections" in caplog.text
