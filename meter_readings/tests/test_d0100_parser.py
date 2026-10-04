import pytest

from meter_readings.services.d0010_parser import (
    FIELD_LAYOUTS,
    SEPARATOR_CHAR,
    parse_record,
    try_float,
    parse_d0010_file,
)

# Simplified valid sample for basic tests
MINIMAL_VALID_FILE = "\n".join([
    "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|",
    "026|1200023305967|V|",
    "028|F75A 00802|D|",
    "030|S|20160222000000|56311.0|||T|N|",
    "ZPT|0000475656|4||1|20160302154650|",
])

# Full sample file content
FULL_SAMPLE_FILE = """ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|
026|1200023305967|V|
028|F75A 00802|D|
030|S|20160222000000|56311.0|||T|N|
026|1900001059816|V|
028|S95105287|C|
030|TO|20160224000000|81641.0|||T|N|
026|1200033197420|V|
028|L85A 28596|C|
030|S|20160226000000|68902.0|||T|N|
026|1200031039874|V|
028|S76A 13884|C|
030|S|20160226000000|17393.0|||T|N|
026|1591055549625|V|
028|D03L80840|C|
030|A1|20160301000000|50548.0|||T|N|
026|2200031930792|V|
028|S85D24767|C|
030|01|20160301000000|20231.0|||T|N|
030|02|20160301000000|64472.0|||T|N|
026|1200022664056|V|
028|D03A 09936|D|
030|S|20160221000000|77766.0|||T|N|
026|1900005260419|V|
028|D0248417|D|
030|TO|20160224000000|24802.0|||T|N|
026|1013044353630|V|
028|S82E042896|C|
030|01|20160228000000|88285.0|||T|N|
026|1900005281720|V|
028|36933604|D|
030|DY|20160222000000|80598.0|||T|N|
030|NT|20160222000000|15549.0|||T|N|
026|2000055433806|V|
028|D13C01717|C|
030|01|20160301000000|7242.0|||T|N|
ZPT|0000475656|35||11|20160302154650|"""

# File with multiple nested levels (027, 032, 033)
COMPLEX_NESTED_FILE = "\n".join([
    "ZHV|0000000001|D0010001|D|TEST|X|TARGET|20260101120000||||OPR|",
    "026|1234567890123|V|",
    "027|VC00|Visit OK|",
    "028|METER001|A|",
    "029|VC01|Meter visit|",
    "030|01|20260101000000|1000.0|20251201000000|1|R|A|",
    "032|OK|Valid|",
    "033|VC02|Final check|",
    "ZPT|0000000001|6||1|20260101123000|",
])


@pytest.fixture
def minimal_valid_file(tmp_path):
    """Minimal file with one MPAN, one meter, one reading."""
    p = tmp_path / "minimal.d0010"
    p.write_text(MINIMAL_VALID_FILE, encoding="utf-8")
    return p


@pytest.fixture
def full_sample_file(tmp_path):
    """Your complete sample file."""
    p = tmp_path / "sample.d0010"
    p.write_text(FULL_SAMPLE_FILE, encoding="utf-8")
    return p


@pytest.fixture
def complex_nested_file(tmp_path):
    """File demonstrating all nested record types."""
    p = tmp_path / "complex.d0010"
    p.write_text(COMPLEX_NESTED_FILE, encoding="utf-8")
    return p


def make_file(tmp_path, content, name="test.d0010"):
    """Helper to write test content to temp file."""
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return p


class TestParseRecord:
    """Tests for individual record parsing."""

    def test_splits_header_into_named_fields(self):
        line = "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|"
        record_type, fields = parse_record(line)

        assert record_type == "ZHV"
        assert fields["batch_id"] == "0000475656"
        assert fields["flow_ref"] == "D0010002"
        assert fields["sender"] == "UDMS"
        assert fields["recipient"] == "MRCY"
        assert fields["timestamp"] == "20160302153151"
        assert fields["operator"] == "OPER"

    def test_splits_026_mpan_core(self):
        _, fields = parse_record("026|1234567890123|V|")
        assert fields["mpan_core"] == "1234567890123"
        assert fields["bsc_validation_status"] == "V"

    def test_splits_028_meter_id(self):
        _, fields = parse_record("028|F75A 00802|D|")
        assert fields["meter_id"] == "F75A 00802"
        assert fields["reading_type"] == "D"

    def test_splits_030_register_reading(self):
        _, fields = parse_record("030|S|20160222000000|56311.0|||T|N|")
        assert fields["meter_register_id"] == "S"
        assert fields["reading_date_time"] == "20160222000000"
        assert fields["register_reading"] == "56311.0"
        assert fields["meter_reading_flag"] == "T"
        assert fields["reading_method"] == "N"

    def test_splits_032_validation_result(self):
        _, fields = parse_record("032|OK|Valid|")
        assert fields["meter_reading_reason_code"] == "OK"
        assert fields["meter_reading_status"] == "Valid"

    def test_strips_whitespace_around_tokens(self):
        _, fields = parse_record("026|  1234567890123  |  V  |")
        assert fields["mpan_core"] == "1234567890123"

    def test_unknown_record_type_returns_none(self):
        assert parse_record("XXX|whatever|") is None
        assert parse_record("") is None
        assert parse_record("   ") is None

    def test_handles_trailing_pipe(self):
        """Trailing separator creates empty token that gets removed."""
        line = "026|1234567890123|V|"
        _, fields = parse_record(line)
        assert fields["mpan_core"] == "1234567890123"

    def test_empty_values_become_empty_strings(self):
        """Empty fields between pipes become empty strings."""
        _, fields = parse_record("ZHV|id|ref||sender||recv|ts||||oper|")
        assert fields["unknown_1"] == ""
        assert fields["unknown_2"] == ""
        assert fields["unknown_3"] == ""
        assert fields["unknown_4"] == ""
        assert fields["unknown_5"] == ""


class TestTryFloat:
    """Tests for floating-point conversion helper."""

    def test_parses_decimal_reading(self):
        assert try_float("56311.0") == 56311.0

    def test_parses_integer_string(self):
        assert try_float("123") == 123.0

    def test_parses_zero(self):
        assert try_float("0") == 0.0

    def test_parses_negative(self):
        assert try_float("-42.5") == -42.5

    def test_empty_returns_none(self):
        assert try_float("") is None
        assert try_float(None) is None

    def test_invalid_returns_none(self):
        assert try_float("not-a-number") is None
        assert try_float("1.2.3") is None


class TestParseD0010:

    def test_valid_sample_parses_without_errors(self, full_sample_file):
        result = parse_d0010_file(full_sample_file)
        assert result["validation"]["ok"] is True
        assert result["validation"]["errors"] == []
        assert len(result["validation"]["warnings"]) == 0

    def test_header_fields_populated(self, full_sample_file):
        result = parse_d0010_file(full_sample_file)
        header = result["header"]

        assert header["batch_id"] == "0000475656"
        assert header["flow_ref"] == "D0010002"
        assert header["sender"] == "UDMS"
        assert header["recipient"] == "MRCY"
        assert header["timestamp"] == "20160302153151"
        assert header["operator"] == "OPER"

    def test_trailer_fields_populated(self, full_sample_file):
        result = parse_d0010_file(full_sample_file)
        trl = result["trailer"]

        assert trl["batch_id"] == "0000475656"
        assert trl["record_count"] == "35"
        assert trl["group_count"] == "11"
        assert trl["timestamp"] == "20160302154650"

    def test_counts_all_groups(self, full_sample_file):
        """Verify all 11 MPANs are parsed."""
        result = parse_d0010_file(full_sample_file)
        assert len(result["groups"]) == 11

    def test_first_group_structure(self, full_sample_file):
        result = parse_d0010_file(full_sample_file)
        first = result["groups"][0]

        assert first["mpan_core"] == "1200023305967"
        assert first["bsc_validation_status"] == "V"
        assert len(first["site_visit_information"]) == 0
        assert len(first["meter_reading_types"]) == 1

    def test_meter_reading_type_present(self, full_sample_file):
        result = parse_d0010_file(full_sample_file)
        mt = result["groups"][0]["meter_reading_types"][0]

        assert mt["meter_id"] == "F75A 00802"
        assert mt["reading_type"] == "D"
        assert len(mt["register_readings"]) == 1

    def test_reading_value_is_float(self, full_sample_file):
        result = parse_d0010_file(full_sample_file)
        reading = result["groups"][0]["meter_reading_types"][0]["register_readings"][0]

        assert isinstance(reading["register_reading"], float)
        assert reading["register_reading"] == 56311.0

    def test_multiple_readings_under_same_meter(self, full_sample_file):
        """MPAN ...930792 has two 030 records (01 and 02 registers)."""
        result = parse_d0010_file(full_sample_file)
        # Find the group with MPAN ending in 930792
        target = [g for g in result["groups"] if g["mpan_core"] == "2200031930792"][0]

        assert len(target["meter_reading_types"]) == 1
        readings = target["meter_reading_types"][0]["register_readings"]
        assert len(readings) == 2
        assert {r["meter_register_id"] for r in readings} == {"01", "02"}

    def test_reading_with_two_registers_has_multiple_readings(self, full_sample_file):
        """MPAN ...281720 has DY and NT registers."""
        result = parse_d0010_file(full_sample_file)
        target = [g for g in result["groups"] if g["mpan_core"] == "1900005281720"][0]

        readings = target["meter_reading_types"][0]["register_readings"]
        assert len(readings) == 2
        registers = {r["meter_register_id"] for r in readings}
        assert registers == {"DY", "NT"}

    def test_source_line_tracking(self, full_sample_file):
        result = parse_d0010_file(full_sample_file)

        assert result["groups"][0]["source_line"] == 2   # First 026 row
        assert result["groups"][0]["meter_reading_types"][0]["source_line"] == 3
        assert result["groups"][0]["meter_reading_types"][0]["register_readings"][0]["source_line"] == 4


class TestParseD0010ValidationFailures:

    def test_missing_file_raises_file_not_found(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            parse_d0010_file(tmp_path / "nonexistent.d0010")

    def test_missing_header(self, tmp_path):
        content = FULL_SAMPLE_FILE.split("\n", 1)[1]  # Remove first line
        result = parse_d0010_file(make_file(tmp_path, content))

        assert result["validation"]["ok"] is False
        assert any("Missing file header" in e for e in result["validation"]["errors"])

    def test_missing_trailer(self, tmp_path):
        lines = FULL_SAMPLE_FILE.split("\n")
        content = "\n".join(lines[:-1])  # Remove last line
        result = parse_d0010_file(make_file(tmp_path, content))

        assert result["validation"]["ok"] is False
        assert any("Missing file trailer" in e for e in result["validation"]["errors"])

    def test_duplicate_zhv_header(self, tmp_path):
        lines = FULL_SAMPLE_FILE.split("\n")
        content = "\n".join([lines[0], lines[0]] + lines[1:])
        result = parse_d0010_file(make_file(tmp_path, content))

        assert any("duplicate file header" in e for e in result["validation"]["errors"])

    def test_duplicate_trailer(self, tmp_path):
        content = FULL_SAMPLE_FILE.strip() + "\n" + FULL_SAMPLE_FILE.split("\n")[-1]
        result = parse_d0010_file(make_file(tmp_path, content))

        assert any("duplicate file trailer" in e for e in result["validation"]["errors"])

    def test_header_not_first_record(self, tmp_path):
        lines = FULL_SAMPLE_FILE.split("\n")
        content = "\n".join([lines[1], lines[0]] + lines[2:])
        result = parse_d0010_file(make_file(tmp_path, content))

        assert any("ZHV should be first record" in e for e in result["validation"]["errors"])

    def test_batch_id_mismatch(self, tmp_path):
        lines = FULL_SAMPLE_FILE.split("\n")
        lines[-1] = "ZPT|9999999999|35||11|20160302154650|"
        result = parse_d0010_file(make_file(tmp_path, "\n".join(lines)))

        assert any("Batch ID mismatch" in e for e in result["validation"]["errors"])

    def test_orphan_026_before_header(self, tmp_path):
        content = "\n".join(["026|123|V|"] + FULL_SAMPLE_FILE.split("\n")[1:])
        result = parse_d0010_file(make_file(tmp_path, content))

        assert any("before ZHV header" in e for e in result["validation"]["errors"])

    def test_orphan_028_without_026(self, tmp_path):
        lines = FULL_SAMPLE_FILE.split("\n")
        lines.insert(1, "028|NO-MPAN|METER|")
        result = parse_d0010_file(make_file(tmp_path, "\n".join(lines)))

        assert any("without preceding 026 MPAN" in e for e in result["validation"]["errors"])

    def test_orphan_030_without_028(self, tmp_path):
        content = "\n".join([
            "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|",
            "026|1200023305967|V|",
            "030|S|20160222000000|56311.0|||T|N|",  # No 028 before it
            "ZPT|0000475656|1||1|20160302154650|",
        ])
        result = parse_d0010_file(make_file(tmp_path, content))

        assert any("detail record with no preceding group header" in e for e in result["validation"]["errors"])

    def test_wrong_field_count_flagged(self, tmp_path):
        content = "\n".join([
            "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|",
            "026|1234567890123",  # Missing bsc_validation_status
            "ZPT|0000475656|0||0|20160302154650|",
        ])
        result = parse_d0010_file(make_file(tmp_path, content))

        assert any("has 2 fields, expected 3" in e for e in result["validation"]["errors"])

    def test_unknown_record_type_warns_but_continues(self, tmp_path):
        content = FULL_SAMPLE_FILE.replace("ZPT|", "QQQ|", 1)
        result = parse_d0010_file(make_file(tmp_path, content))

        warnings = result["validation"]["warnings"]
        assert any("unknown record type" in w for w in warnings)
        assert result["validation"]["ok"] is False  # Missing ZPT trailer


class TestComplexNestedRecords:

    def test_parse_027_site_visit(self, complex_nested_file):
        result = parse_d0010_file(complex_nested_file)
        group = result["groups"][0]

        assert len(group["site_visit_information"]) == 1
        site_info = group["site_visit_information"][0]
        assert site_info["site_visit_check_code"] == "VC00"
        assert site_info["additional_information"] == "Visit OK"

    def test_parse_032_validation_result(self, complex_nested_file):
        result = parse_d0010_file(complex_nested_file)
        reading = result["groups"][0]["meter_reading_types"][0]["register_readings"][0]

        assert "meter_reading_validation_result" in reading
        val = reading["meter_reading_validation_result"]
        assert val["meter_reading_reason_code"] == "OK"
        assert val["meter_reading_status"] == "Valid"

    def test_parse_033_site_visit_for_reading(self, complex_nested_file):
        result = parse_d0010_file(complex_nested_file)
        reading = result["groups"][0]["meter_reading_types"][0]["register_readings"][0]

        assert len(reading["site_visit_information"]) == 1
        site_info = reading["site_visit_information"][0]
        assert site_info["site_visit_check_code"] == "VC02"

    def test_meter_reading_type_can_have_its_own_site_visits(self, complex_nested_file):
        result = parse_d0010_file(complex_nested_file)
        meter_type = result["groups"][0]["meter_reading_types"][0]

        assert len(meter_type["site_visit_information"]) == 1
        assert meter_type["site_visit_information"][0]["additional_information"] == "Meter visit"


class TestRecordCountValidation:

    def test_correct_count_passes(self, complex_nested_file):
        result = parse_d0010_file(complex_nested_file)
        assert result["validation"]["ok"] is True

    def test_wrong_record_count_fails(self, tmp_path):
        """Trailer claims 100 records but only 10 present."""
        lines = COMPLEX_NESTED_FILE.split("\n")
        lines[-1] = "ZPT|0000000001|100||1|20260101123000|"
        result = parse_d0010_file(make_file(tmp_path, "\n".join(lines)))

        assert result["validation"]["ok"] is False
        assert any("Reading count mismatch" in e for e in result["validation"]["errors"])

    def test_wrong_group_count_fails(self, tmp_path):
        """Trailer claims 50 groups but only 1 present."""
        lines = FULL_SAMPLE_FILE.split("\n")
        lines[-1] = "ZPT|0000475656|35||50|20160302154650|"
        result = parse_d0010_file(make_file(tmp_path, "\n".join(lines)))

        assert result["validation"]["ok"] is False
        assert any("Group count mismatch" in e for e in result["validation"]["errors"])


class TestRobustnessEdgeCases:

    def test_empty_file(self, tmp_path):
        result = parse_d0010_file(make_file(tmp_path, ""))
        assert result["validation"]["ok"] is False
        assert result["groups"] == []

    def test_only_header_no_trailer(self, tmp_path):
        content = "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|"
        result = parse_d0010_file(make_file(tmp_path, content))

        assert result["validation"]["ok"] is False
        assert any("Missing file trailer" in e for e in result["validation"]["errors"])

    def test_blank_lines_are_ignored(self, full_sample_file):
        content = FULL_SAMPLE_FILE.replace("028|F75A 00802|D|", "028|F75A 00802|D|\n\n")
        result = parse_d0010_file(make_file(full_sample_file.parent, content))
        assert result["validation"]["ok"] is True

    def test_windows_line_endings(self, tmp_path):
        content = FULL_SAMPLE_FILE.replace("\n", "\r\n")
        result = parse_d0010_file(make_file(tmp_path, content))
        assert result["validation"]["ok"] is True

    def test_mac_carriage_returns(self, tmp_path):
        content = FULL_SAMPLE_FILE.replace("\n", "\r")
        result = parse_d0010_file(make_file(tmp_path, content))
        assert result["validation"]["ok"] is True

    def test_utf8_encoding(self, tmp_path):
        """Ensure UTF-8 content doesn't break parsing."""
        content = "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|\n"
        content += "026|1234567890123|V|\n"
        content += "ZPT|0000475656|1||1|20160302154650|\n"
        result = parse_d0010_file(make_file(tmp_path, content))
        assert result["validation"]["ok"] is True

    def test_leading_whitespace_in_file(self, tmp_path):
        content = "\n\n" + FULL_SAMPLE_FILE
        result = parse_d0010_file(make_file(tmp_path, content))
        assert result["validation"]["ok"] is True

    def test_trailing_newlines(self, tmp_path):
        content = FULL_SAMPLE_FILE + "\n\n\n"
        result = parse_d0010_file(make_file(tmp_path, content))
        assert result["validation"]["ok"] is True

    def test_partial_lines_at_eof(self, tmp_path):
        """Incomplete line at end of file should be flagged as wrong field count."""
        content = FULL_SAMPLE_FILE.rstrip() + "\n026|partial"
        result = parse_d0010_file(make_file(tmp_path, content))
        assert any("has 2 fields, expected 3" in e for e in result["validation"]["errors"])

    def test_special_characters_in_fields(self, tmp_path):
        content = "\n".join([
            "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|",
            "026|1234567890123|V|",
            "028|METER @#$%^&*()|D|",  # Special chars in meter_id
            "030|REG|20160222000000|100.0|||T|N|",
            "ZPT|0000475656|3||1|20160302154650|",
        ])
        result = parse_d0010_file(make_file(tmp_path, content))
        assert result["validation"]["ok"] is True
        assert result["groups"][0]["meter_reading_types"][0]["meter_id"] == "METER @#$%^&*()"


class TestLayoutCoverage:

    def test_all_record_types_have_layouts(self):
        """Guards against accidentally deleting layout entries."""
        assert set(FIELD_LAYOUTS.keys()) >= {"ZHV", "026", "027", "028", "029", "030", "032", "033", "ZPT"}

    def test_each_layout_has_record_type_field(self):
        for rtype, layout in FIELD_LAYOUTS.items():
            assert "record_type" in layout, f"{rtype} missing record_type field"

    def test_layout_lengths_are_reasonable(self):
        """Each layout should have at least two fields."""
        for rtype, layout in FIELD_LAYOUTS.items():
            assert len(layout) >= 2, f"{rtype} layout suspiciously short with {len(layout)} fields"

    def test_known_field_names_exist(self):
        """Sanity check that expected fields are in layouts."""
        assert "mpan_core" in FIELD_LAYOUTS["026"]
        assert "meter_id" in FIELD_LAYOUTS["028"]
        assert "register_reading" in FIELD_LAYOUTS["030"]
        assert "batch_id" in FIELD_LAYOUTS["ZHV"]


class TestRegression:

    def test_spelling_mistake_in_constant(self):
        assert SEPARATOR_CHAR == "|"

    def test_record_029_definition_duplicate_issue(self):
        layout_027 = FIELD_LAYOUTS["027"]
        layout_029 = FIELD_LAYOUTS["029"]
        layout_033 = FIELD_LAYOUTS["033"]

        assert layout_027 == layout_029
        assert layout_027 == layout_033
        assert layout_029 == layout_033

    def test_full_sample_has_expected_structure(self, full_sample_file):
        """Regression test ensuring full sample still parses correctly after updates."""
        result = parse_d0010_file(full_sample_file)
        assert result["validation"]["ok"] is True
        assert len(result["groups"]) == 11

    def test_meter_2200031930792_has_two_readings(self, full_sample_file):
        """Regression: specific MPAN with two 030 records."""
        result = parse_d0010_file(full_sample_file)
        mpan_220 = [g for g in result["groups"] if g["mpan_core"] == "2200031930792"][0]

        readings = mpan_220["meter_reading_types"][0]["register_readings"]
        assert len(readings) == 2
        assert readings[0]["meter_register_id"] == "01"
        assert readings[1]["meter_register_id"] == "02"


@pytest.fixture(autouse=True)
def skip_if_parser_not_loaded():
    """Skip all tests if parser import fails."""
    pytest.importorskip("meter_readings.services.d0010_parser")