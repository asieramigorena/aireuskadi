from datetime import UTC, datetime, timedelta

from ingestion_worker.scheduler import Job, RunHistory, is_due, run_due_jobs

NOW = datetime(2026, 11, 2, 15, 0, tzinfo=UTC)


def job(source="measurements", every=timedelta(hours=1), **options):
    return Job(source=source, every=every, run=lambda: None, **options)


def test_a_job_that_has_never_run_is_due():
    assert is_due(job(), {}, NOW)


def test_a_job_that_succeeded_less_than_its_interval_ago_is_not_due():
    done = RunHistory(
        last_success=NOW - timedelta(minutes=59), last_attempt=NOW - timedelta(minutes=59)
    )

    assert not is_due(job(every=timedelta(hours=1)), {"measurements": done}, NOW)


def test_a_job_that_succeeded_longer_ago_than_its_interval_is_due():
    done = RunHistory(
        last_success=NOW - timedelta(minutes=61), last_attempt=NOW - timedelta(minutes=61)
    )

    assert is_due(job(every=timedelta(hours=1)), {"measurements": done}, NOW)


def failed_since(minutes):
    """It succeeded two hours ago and the attempt that followed failed `minutes` ago."""
    return {
        "measurements": RunHistory(
            last_success=NOW - timedelta(hours=2), last_attempt=NOW - timedelta(minutes=minutes)
        )
    }


def test_a_job_that_has_just_failed_waits_ten_minutes_before_trying_again():
    assert not is_due(job(), failed_since(3), NOW)


def test_a_job_that_failed_longer_ago_than_the_wait_is_tried_again_without_waiting_for_its_interval():
    assert is_due(job(), failed_since(11), NOW)


def test_a_job_waits_until_the_sources_it_needs_have_succeeded_once():
    needs_boundaries = job(requires=("boundaries",))
    only_failed = {
        "boundaries": RunHistory(last_success=None, last_attempt=NOW - timedelta(hours=1))
    }
    succeeded = {"boundaries": RunHistory(last_success=NOW - timedelta(days=3), last_attempt=NOW)}

    assert not is_due(needs_boundaries, {}, NOW)
    assert not is_due(needs_boundaries, only_failed, NOW)
    assert is_due(needs_boundaries, succeeded, NOW)


def test_a_job_that_fails_is_logged_and_the_next_ones_still_run(caplog):
    calls = []

    def boom():
        calls.append("boundaries")
        raise RuntimeError("the server is down")

    jobs = [
        Job("boundaries", timedelta(days=30), boom),
        Job("eprtr_air", timedelta(days=30), lambda: calls.append("eprtr_air")),
        Job("measurements", timedelta(hours=1), lambda: calls.append("measurements")),
    ]
    recent = RunHistory(
        last_success=NOW - timedelta(minutes=5), last_attempt=NOW - timedelta(minutes=5)
    )

    with caplog.at_level("ERROR", logger="ingestion_worker.scheduler"):
        run_due_jobs(jobs, {"measurements": recent}, NOW)  # measurements ran 5 minutes ago

    assert calls == ["boundaries", "eprtr_air"]  # in order; the failure did not stop the next one
    (record,) = caplog.records
    assert (record.getMessage(), record.source) == ("job failed", "boundaries")
    assert "the server is down" in record.error


def test_a_job_that_succeeded_and_is_due_again_is_not_held_back_by_the_wait_after_a_failure():
    # Every 5 minutes, with a wait of 10 after a failure. It succeeded 6 minutes ago: its last
    # attempt is that success, not a failure, so the wait does not apply.
    done = RunHistory(
        last_success=NOW - timedelta(minutes=5, seconds=30), last_attempt=NOW - timedelta(minutes=6)
    )
    short = job(every=timedelta(minutes=5))

    assert is_due(short, {"measurements": done}, NOW)
