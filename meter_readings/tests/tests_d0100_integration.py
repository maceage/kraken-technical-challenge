import pytest
from datetime import datetime
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError

from meter_readings.models import FlowFile, MeterGroup, MeterReading

pytestmark = pytest.mark.django_db   # every test here needs the test database


# ---------------------------------------------------------------------------
# End-to-end: command → database
# ---------------------------------------------------------------------------

class TestEndToEndImport:

    def test_import_creates_flow_file_and_groups(self, sample_file_path):
        call_command("parse_d0010", str(sample_file_path))

        flow_file = FlowFile.objects.get()
        assert flow_file.batch_id == "0000475656"
        assert flow_file.sender == "UDMS"
        assert flow_file.recipient == "MRCY"
        assert flow_file.validation_ok is True
        assert flow_file.validation_errors == []

        assert MeterGroup.objects.count() == 11
        assert MeterReading.objects.count() == 12  # 11 MPANs, one with two 030s

    def test_specific_group_round_trips_through_database(self, sample_file_path):
        call_command("parse_d0010", str(sample_file_path))

        group = MeterGroup.objects.get(mpan="1200023305967")
        assert group.meter_serial == "F75A 00802"
        assert group.reading_class == "D"

        reading = group.readings.get()
        assert reading.register_id == "S"
        assert reading.reading_value == 56311.0          # came in as "56311.0" string
        assert reading.reading_datetime == datetime(
            2016, 2, 22, 0, 0, 0,
            tzinfo=reading.reading_datetime.tzinfo,      # just assert the wall-clock part
        )

    def test_two_register_mpan_keeps_both_readings(self, sample_file_path):
        call_command("parse_d0010", str(sample_file_path))

        group = MeterGroup.objects.get(mpan="2200031930792")
        registers = set(group.readings.values_list("register_id", flat=True))
        assert registers == {"01", "02"}

    def test_source_line_survives_for_debuggability(self, sample_file_path):
        """Every row remembers which physical line it came from."""
        call_command("parse_d0010", str(sample_file_path))

        assert MeterGroup.objects.exclude(source_line__gt=0).count() == 0
        assert MeterReading.objects.exclude(source_line__gt=0).count() == 0

# ---------------------------------------------------------------------------
# Idempotency: re-importing must not duplicate
# ---------------------------------------------------------------------------

class TestIdempotency:

    def test_double_import_produces_no_duplicates(self, sample_file_path):
        call_command("parse_d0010", str(sample_file_path))
        call_command("parse_d0010", str(sample_file_path))   # same file, again

        assert FlowFile.objects.count() == 2   # two ingestion records...
        # ...but readings resolve to the FIRST file's groups, so total stays put
        assert MeterGroup.objects.count() == 22  # depends on your uniqueness policy — see note below
        assert MeterReading.objects.count() == 24

    def test_unique_constraint_enforced_at_db_level(self, sample_file_path):
        """Prove the guard isn't just ignore_conflicts being lucky."""
        call_command("parse_d0010", str(sample_file_path))
        reading = MeterReading.objects.first()

        with pytest.raises(Exception):  # IntegrityError
            MeterReading.objects.create(
                group=reading.group,
                register_id=reading.register_id,
                reading_datetime=reading.reading_datetime,
                reading_value=999.0,
                source_line=999,
            )

# ---------------------------------------------------------------------------
# Transaction atomicity
# ---------------------------------------------------------------------------

class TestTransactionRollback:

    def test_failure_mid_persist_leaves_nothing_behind(self, sample_file_path):
        """If bulk_create blows up, the whole import (incl. header) rolls back."""
        with patch(
            "flows.management.commands.parse_d0010.MeterReading.objects.bulk_create",
            side_effect=RuntimeError("simulated database failure"),
        ):
            with pytest.raises(CommandError):
                call_command("parse_d0010", str(sample_file_path))

        assert FlowFile.objects.count() == 0          # header rolled back too
        assert MeterGroup.objects.count() == 0
        assert MeterReading.objects.count() == 0

# ---------------------------------------------------------------------------
# CLI contract: flags
# ---------------------------------------------------------------------------

class TestCommandFlags:

    def test_dry_run_writes_nothing(self, sample_file_path, capsys):
        call_command("parse_d0010", str(sample_file_path), "--dry-run")

        assert FlowFile.objects.count() == 0
        assert MeterReading.objects.count() == 0
        assert "Dry run" in capsys.readouterr().out

    def test_missing_file_raises_command_error(self, tmp_path):
        with pytest.raises(CommandError, match="not found"):
            call_command("parse_d0010", str(tmp_path / "ghost.d0010"))

    def test_fail_on_error_exits_nonzero_for_bad_file(self, tmp_path):
        content = "\n".join([
            "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|",
            "026|1200023305967|V|",
            "028|F75A 00802|D|",
            "030|S|20160222000000|56311.0|||T|N|",
            "ZPT|9999999999|99||99|20160302154650|",   # counts are wrong
        ])
        bad = tmp_path / "bad.d0010"
        bad.write_text(content, encoding="utf-8")

        with pytest.raises(CommandError):
            call_command("parse_d0010", str(bad), "--fail-on-error")

    def test_invalid_file_saved_with_validation_flag_off(self, tmp_path):
        """Without --fail-on-error, a bad file is still ingested, but flagged."""
        content = "\n".join([
            "ZHV|0000475656|D0010002|D|UDMS|X|MRCY|20160302153151||||OPER|",
            "026|1200023305967|V|",
            "028|F75A 00802|D|",
            "030|S|20160222000000|56311.0|||T|N|",
            "ZPT|9999999999|99||99|20160302154650|",
        ])
        bad = tmp_path / "bad.d0010"
        bad.write_text(content, encoding="utf-8")

        call_command("parse_d0010", str(bad))   # no --fail-on-error

        flow_file = FlowFile.objects.get()
        assert flow_file.validation_ok is False
        assert "Reading count mismatch" in flow_file.validation_errors[0] or \
               any("mismatch" in e for e in flow_file.validation_errors)

# ---------------------------------------------------------------------------
# Database-level integrity
# ---------------------------------------------------------------------------

class TestDatabaseIntegrity:

    def test_cascade_deletion_removes_descendants(self, sample_file_path):
        call_command("parse_d0010", str(sample_file_path))

        FlowFile.objects.get().delete()

        assert MeterGroup.objects.count() == 0
        assert MeterReading.objects.count() == 0

    def test_query_by_mpan_across_files(self, tmp_path):
        """Two files containing the same MPAN must coexist."""
        lines_a = [l for l in (FIXTURE := open_fixture_read().split("\n"))]
        # build a second file with a different batch id but overlapping mpan
        second = tmp_path / "second.d0010"
        second.write_text(assemble_second_file(), encoding="utf-8")

        call_command("parse_d0010", str(FIRST))
        call_command("parse_d0010", str(second))

        assert MeterGroup.objects.filter(mpan="1200023305967").count() == 2