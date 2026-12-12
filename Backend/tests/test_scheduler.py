"""The scheduler runs the daily job on its own (gap 7) and survives a failing run."""

from app.jobs import scheduler


def test_scheduler_runs_the_job_and_keeps_going_after_an_error(monkeypatch):
    calls = []

    def fake_run():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("database blip")
        scheduler.stop.set()
        return [{"gym_id": "g", "expired": 0, "reminders": 0}]

    monkeypatch.setattr(scheduler.daily, "run", fake_run)
    monkeypatch.setenv("JOB_INTERVAL_MINUTES", "0")
    monkeypatch.setattr(scheduler.signal, "signal", lambda *a: None)
    scheduler.stop.clear()
    scheduler.main()
    assert len(calls) == 2
    scheduler.stop.clear()
