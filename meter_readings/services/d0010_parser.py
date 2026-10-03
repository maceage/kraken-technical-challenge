from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

SEPERATOR = "|"

FIELD_LAYOUTS = {
    "ZHV": [                            # File header
        "record_type",                  # ZHV
        "batch_id",                     # e.g. 0000475656
        "flow_ref",                     # e.g. D0010002
        "unknown_1",                    # e.g. D
        "sender",                       # e.g. UDMS
        "unknown_2",                    # e.g. X
        "recipient",                    # e.g. MRCY
        "timestamp",                    # YYYYMMDDHHmmss
        "unknown_3",                    # empty
        "unknown_4",                    # empty
        "unknown_5",                    # empty
        "operator",                     # e.g. OPER
    ],
    "026": [                            # MPAN Cores
        "record_type",                  # 026
        "mpan_core",                    # Full MPAN string
        "bsc_validation_status"         # BSC Validation Status
    ],
    "027": [                            # Site Visit Information
        "record_type",                  # 027
        "site_visit_check_code",        # Site Visit Check Code
        "additional_information"        # Additional Information
    ],
    "028": [                            # Meter/Reading Types
        "record_type",                  # 028
        "meter_id",                     # Meter ID
        "reading_type"                  # Reading type
    ],
    "029": [                            # Site Visit Information
        "record_type",                  # 027
        "site_visit_check_code",        # Site Visit Check Code
        "additional_information"        # Additional Information
    ],
    "030": [                            # Register Readings
        "record_type",                  # 030
        "meter_register_id",            # Meter Register ID
        "reading_date_time",            # Reading Date & Time
        "register_reading",             # Register Reading
        "md_reset_date_time",           # MD Reset Date & Time
        "number_of_md_resets",          # Number of MD Resets
        "meter_reading_flag",           # Meter Reading Flag
        "reading_method"                # Reading Method
    ],
    "032": [                            # Meter Reading Validation Result
        "meter_reading_reason_code",    # Meter Reading Reason Code
        "meter_reading_status"          # Meter Reading Status
    ],
    "033": [                            # Site Visit Information
        "record_type",                  # 033
        "site_visit_check_code",        # Site Visit Check Code
        "additional_information"        # Additional Information
    ],
    "ZPT": [                            # File trailer
        "record_type",                  # ZPT
        "batch_id",                     # Should match ZHV batch_id
        "record_count",                 # Total reading records
        "unknown_1",                    # Empty
        "group_count",                  # Number of MPAN groups
        "timestamp",                    # YYYYMMDDHHmmss
    ],
}

@dataclass
class ValidationResult:
    ok: bool
    errors: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

def parse_record(line):
    """Split pipe-delimited line into named fields"""
    parts = [part.strip() for part in line.split(SEPERATOR)]

    # Remove trailing empty from final pipe
    if parts and parts[-1] == "":
        parts.pop()

    record_type = parts[0] if parts else ""

    if record_type not in FIELD_LAYOUTS:
        return None

    layout = FIELD_LAYOUTS[record_type]

    parsed = dict(zip(layout, parts))
    return record_type, parsed

def try_float(value: str) -> Optional[float]:
    """Try to convert to float (readings can have decimals like 56311.0)."""
    try:
        return float(value) if value else None
    except (TypeError, ValueError):
        return None

def parse_d0010_file(file_path: str | Path) -> dict:
    """Parse a pipe-delimited D0010 flow file."""
    filepath = Path(file_path)

    if not filepath.is_file():
        raise FileNotFoundError(f"File not found: {filepath}")

    text = filepath.read_text(encoding="utf-8")
    lines = [ln.rstrip("\r\n") for ln in text.splitlines() if ln.strip()]

    result = {
        "file_name": filepath.name,
        "header": {},
        "trailer": {},
        "groups": [],
        "validation": None
    }

    seen_header = False
    seen_trailer = False
    current_mpan = None
    current_meter_reading_type = None
    current_reading = None
    data_lines_counted = 0
    validation = ValidationResult(ok=True)

    # Iterate through and parse the file lines
    for line_number, line in enumerate(lines, start=1):
        record = parse_record(line)

        if record is None:
            validation.warnings.append(
                f"Line {line_number}: unknown record type '{line[:10]}' skipped"
            )
            continue

        record_type, fields = record
        expected = len(FIELD_LAYOUTS[record_type])
        actual = len(fields)

        if actual != expected:
            validation.errors.append(
                f"Line {line_number}: '{record_type}' has {actual} fields, expected {expected}"
            )
            continue

        data_lines_counted += 1

        # File header line
        if record_type == "ZHV":
            if seen_header:
                validation.errors.append(f"Line {line_number}: duplicate file header (ZHV)")
            if line_number != 1:
                validation.errors.append(f"Line {line_number}: ZHV should be first record")
            seen_header = True
            result["header"] = fields

        # MPAN Cores line
        elif record_type == "026":
            if not seen_header:
                validation.errors.append(f"Line {line_number}: 026 before ZHV header")
            if seen_trailer:
                validation.errors.append(f"Line {line_number}: 026 after ZPT trailer")

            current_mpan = {
                "mpan_core": fields["mpan_core"],
                "bsc_validation_status": fields["bsc_validation_status"],
                "site_visit_information": [],
                "meter_reading_types": [],
                "source_line": line_number,
            }

            result["groups"].append(current_mpan)

        # MPAN Cores Site Visit Information line
        elif record_type == "027":
            current_site_info = {
                **fields,
                "source_line": line_number,
            }

            current_mpan["site_visit_information"].append(current_site_info)

        # Meter/Reading Type line
        elif record_type == "028":
            if current_mpan is None:
                validation.errors.append(
                    f"Line {line_number}: 028 without preceding 026 MPAN"
                )
                continue

            current_meter_reading_type = {
                "meter_id": fields["meter_id"],
                "reading_type": fields["reading_type"],
                "site_visit_information": [],
                "register_readings": [],
                "source_line": line_number,
            }

            current_mpan["meter_reading_types"].append(current_meter_reading_type)

        # Meter/Reading Type Site Visit Information line
        elif record_type == "027":
            current_site_info = {
                **fields,
                "source_line": line_number,
            }

            current_meter_reading_type["site_visit_information"].append(current_site_info)

        # Register Reading line
        elif record_type == "030":
            if current_mpan is None:
                validation.errors.append(
                    f"Line {line_number}: detail record with no preceding group header"
                )
                continue

            current_reading = {
                "register_reading": try_float(fields.pop("register_reading")),
                **fields,
                "meter_reading_validation_result": {},
                "site_visit_information": [],
                "source_line": line_number,
            }

            current_meter_reading_type["register_readings"].append(current_reading)

        # Meter Reading Validation Result line
        elif record_type == "032":
            if current_reading is None:
                validation.errors.append(
                    f"Line {line_number}: 032 without preceding 028 Meter/Reading Type"
                )
                continue

            current_meter_reading_validation = {
                **fields,
                "source_line": line_number,
            }

            current_reading["meter_reading_validation_result"] = current_meter_reading_validation

        # Meter Reading Site Visit Information line
        elif record_type == "033":
            current_site_info = {
                **fields,
                "source_line": line_number,
            }

            current_reading["site_visit_information"].append(current_site_info)

        # File trailer line
        elif record_type == "ZPT":
            if seen_trailer:
                validation.errors.append(f"Line {line_number}: duplicate file trailer (ZPT)")
            if line_number != len(lines):
                validation.errors.append(f"Line {line_number}: ZPT should be last record")
            seen_trailer = True
            result["trailer"] = fields

    # Post-parse validation
    if not seen_header:
        validation.errors.append("Missing file header (ZHV)")
    if not seen_trailer:
        validation.errors.append("Missing file trailer (ZPT)")

    # Verify batch IDs match
    zhv_batch = result["header"].get("batch_id")
    zpt_batch = result["trailer"].get("batch_id")

    if zhv_batch and zpt_batch and zhv_batch != zpt_batch:
        validation.errors.append(
            f"Batch ID mismatch: ZHV={zhv_batch}, ZPT={zpt_batch}"
        )

    # Validate trailer record count
    expected_record_count = try_float(result["trailer"].get("record_count"))
    actual_record_count = 0

    for group in result.get("groups", []):
        actual_record_count += 1
        actual_record_count += len(group.get("site_visit_information", []))

        for rtype in group.get("meter_reading_types", []):
            actual_record_count += 1
            actual_record_count += len(rtype.get("site_visit_information", []))

            for reading in rtype.get('register_readings', []):
                actual_record_count += 1
                if rtype.get("meter_reading_validation_result"):
                    actual_record_count += 1
                actual_record_count += len(reading.get("site_visit_information", []))

    if expected_record_count is not None and int(expected_record_count) != actual_record_count:
        validation.errors.append(
            f"Reading count mismatch: ZPT says {expected_record_count}, "
            f"found {actual_record_count}"
        )

    # Validate trailer group count
    expected_groups = try_float(result["trailer"].get("group_count"))

    if expected_groups is not None and int(expected_groups) != len(result["groups"]):
        validation.errors.append(
            f"Group count mismatch: ZPT says {expected_groups}, "
            f"found {len(result['groups'])}"
        )

    validation.ok = not validation.errors

    result["validation"] = {
        "ok": validation.ok,
        "errors": validation.errors,
        "warnings": validation.warnings,
    }

    return result

if __name__ == "__main__":
    input_file = Path(__file__).parent / "../../D0010_sample.txt"

    parse_result = parse_d0010_file(input_file)

    print(parse_result)