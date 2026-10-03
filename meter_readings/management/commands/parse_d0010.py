import logging

from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from meter_readings.models import *
from meter_readings.services.d0010_parser import parse_d0010_file

logger = logging.getLogger(__name__)

LOCAL_TZ = ZoneInfo("Australia/Melbourne")

class Command(BaseCommand):
    help = "Parse a pipe-delimited D0010 flow file and store its contents."

    def add_arguments(self, parser):
        parser.add_argument("filepath", type=str,
                            help="Path to the D0010 file")
        parser.add_argument("--dry-run", action="store_true",
                            help="Validate only, no DB saves")
        parser.add_argument("--fail-on-error", action="store_true",
                            help="Exit non-zero on validation failure")

    def handle(self, *args, **options):
        path = Path(options["filepath"])
        if not path.is_file():
            raise CommandError(f"Flow file not found: {path}")

        try:
            parsed = parse_d0010_file(path)
        except FileNotFoundError as e:
            raise CommandError(str(e))
        except Exception as exc:
            logger.exception("Failed to parse %s", path)
            raise CommandError(f"Parsing failed: {exc}")

        self._report(parsed)

        if not parsed["validation"]["ok"]:
            msg = f"Validation failed: {parsed['validation']['errors']}"
            if options["fail_on_error"]:
                raise CommandError(msg)
            self.stdout.write(self.style.WARNING(msg))

        if options["dry_run"]:
            self.stdout.write(self.style.SUCCESS("Dry run — nothing saved."))
            return

        with transaction.atomic():
            flow_file = self._persist(parsed, path)

        total_readings = MeterReading.objects.filter(
            meter_group__flow_file=flow_file
        ).count()

        self.stdout.write(self.style.SUCCESS(
            f"✓ Saved flow file #{flow_file.pk}: "
            f"{flow_file.groups.count()} groups, {total_readings} readings."
        ))

    def _report(self, parsed: dict) -> None:
        hdr = parsed["header"]
        self.stdout.write(f"Batch: {hdr.get('batch_id')} | {hdr.get('flow_ref')}")
        self.stdout.write(f"From: {hdr.get('sender')} → To: {hdr.get('recipient')}")
        self.stdout.write(f"Created: {hdr.get('timestamp')}")
        self.stdout.write(f"Groups (MPANs): {len(parsed['groups'])}")

        total_readings = 0

        for group in parsed.get("groups", []):
            for rtype in group.get("meter_reading_types", []):
                for register_reading in rtype.get('register_readings', []):
                    total_readings += len(register_reading)

        self.stdout.write(f"Total readings: {total_readings}")
        self.stdout.write("-" * 70)

        for warning in parsed["validation"]["warnings"]:
            self.stdout.write(self.style.WARNING(f"WARNING: {warning}"))

    def _to_datetime(self, raw: str) -> Optional[datetime]:
        if not raw or len(raw) != 14 or not raw.isdigit():
            return None

        try:
            dt = datetime.strptime(raw, "%Y%m%d%H%M%S")
        except ValueError:
            # Valid digits but impossible date/time, e.g. '20161332253151'
            # (month 13, day 32, hour 25...)
            return None

        return dt.replace(tzinfo=LOCAL_TZ)

    def _persist(self, parsed: dict, path: Path) -> FlowFile:
        header = parsed["header"]

        # Flow file
        flow_file = FlowFile.objects.create(
            file_name=path.name,
            batch_id=header.get("batch_id", ""),
            flow_ref=header.get("flow_ref", ""),
            sender=header.get("sender", ""),
            recipient=header.get("recipient", ""),
            timestamp=self._to_datetime(header.get("timestamp", "")),
            operator=header.get("operator", ""),
            validation_ok=parsed["validation"]["ok"],
            validation_errors=parsed["validation"]["errors"],
        )

        readings_to_create = []

        # Groups
        for group_data in parsed["groups"]:

            # Meter Group
            meter_group = MeterGroup.objects.create(
                flow_file=flow_file,
                mpan_core=group_data.get("mpan_core"),
                bsc_validation_status=group_data.get("bsc_validation_status"),
                source_line=group_data.get("source_line", 0),
            )

            # Meter Group Site Visit Information
            for site_visit_data in group_data.get("site_visit_information", []):
                meter_group_site_visit_information = MeterGroupSiteVisitInformation.objects.create(
                    meter_group=meter_group,
                    site_visit_check_code=site_visit_data.get("site_visit_check_code", ""),
                    additional_information=site_visit_data.get("additional_information", ""),
                )

                meter_group.site_visit_information.append(meter_group_site_visit_information)

            # Meter/Reading Types
            for meter_reading_type_data in group_data.get("meter_reading_types", []):
                meter_reading_type = MeterReadingType.objects.create(
                    meter_id=meter_reading_type_data.get("meter_id", ""),
                    reading_type=meter_reading_type_data.get("reading_type", ""),
                    source_line=meter_reading_type_data.get("source_line", 0),
                )

                # Meter/Reading Types Site Visit Information
                for site_visit_data in meter_reading_type_data.get("site_visit_information", []):
                    MeterReadingTypeSiteVisitInformation.objects.create(
                        meter_reading_type=meter_reading_type,
                        site_visit_check_code=site_visit_data.get("site_visit_check_code", ""),
                        additional_information=site_visit_data.get("additional_information", ""),
                    )

                register_readings = meter_reading_type_data.get("register_readings", [])

                # Meter Readings
                for register_reading_data in register_readings:
                    meter_reading = MeterReading.objects.create(
                        meter_group=meter_group,
                        meter_register_id=register_reading_data.get("meter_register_id", ""),
                        reading_date_time=self._to_datetime(register_reading_data.get("reading_date_time")),
                        register_reading=register_reading_data.get("register_reading"),
                        md_reset_date_time=self._to_datetime(register_reading_data.get("md_reset_date_time")),
                        number_of_md_resets=register_reading_data.get("number_of_md_resets"),
                        meter_reading_flag=register_reading_data.get("meter_reading_flag"),
                        reading_method=register_reading_data.get("reading_method"),
                        source_line=register_reading_data.get("source_line", 0),
                    )

                    # Meter Reading Validation Result
                    meter_reading_validation_result = register_reading_data.get("meter_reading_validation_result", {})

                    if meter_reading_validation_result:
                        MeterReadingValidationResult.objects.create(
                            meter_reading=meter_reading,
                            meter_reading_reason_code=meter_reading_validation_result.get("meter_reading_reason_code", ""),
                            meter_reading_status=meter_reading_validation_result.get("meter_reading_status"),
                        )

                    # Meter Reading Site Visit Information
                    for site_visit_data in meter_reading_type_data.get("site_visit_information", []):
                        MeterReadingSiteVisitInformation.objects.create(
                            meter_reading=meter_reading,
                            site_visit_check_code=site_visit_data.get("site_visit_check_code", ""),
                            additional_information=site_visit_data.get("additional_information", ""),
                        )

                    readings_to_create.append(meter_reading)

        MeterReading.objects.bulk_create(readings_to_create, ignore_conflicts=True)

        return flow_file