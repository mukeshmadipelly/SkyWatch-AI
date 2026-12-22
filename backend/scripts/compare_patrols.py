"""Run the report's synthetic comparisons. Use PYTHONPATH=backend from the repo root."""

import json
import tempfile
from pathlib import Path

from sentinel.coordinator import EventHub, RunCoordinator
from sentinel.query import QueryService
from sentinel.storage import Storage


CASES = [
    ("gate_wait", {"duration_s": 120}),
    ("gate_wait", {"duration_s": 120, "gap_start_s": 50, "gap_duration_s": 1}),
    ("service_visit", {"checked_in": True, "destination_zone": "Z07"}),
    ("service_visit", {"checked_in": False, "destination_zone": "Z07"}),
    ("vehicle_visits", {"entries": 3, "same_asset": True}),
    ("vehicle_visits", {"entries": 3, "same_asset": False}),
]


def compare():
    with tempfile.TemporaryDirectory() as root:
        store = Storage(Path(root) / "experiment.db")
        store.create_session("comparison", "local")
        engine = RunCoordinator(store, EventHub())
        query = QueryService(store)
        for template, params in CASES:
            run = engine.create_run(
                session_id="comparison", mode="simulation", template_id=template,
                start_at=None, seed=17, parameters=params,
            )
            engine.run_to_completion(run)
            incidents = query.list_incidents(run)["items"]
            summary = {
                "template": template, "parameters": params, "seed": 17,
                "frames": query.list_frames(run)["total"],
                "entries": query.list_events(run, kind="entry")["total"],
                "gaps": len(query.get_coverage(run)["gaps"]),
                "alerts": [{k: i[k] for k in ("rule_id", "first_triggered_at_local")} for i in incidents],
            }
            if template == "vehicle_visits":
                summary["truck_frames"] = query.list_frames(run, object_type="truck")["total"]
            if template == "gate_wait":
                # Comparator for this single stationary subject only. Count each
                # observed second at or beyond the threshold within a continuous span.
                with store.read_conn() as conn:
                    rows = conn.execute(
                        """SELECT f.at_ms FROM frames f JOIN detections d USING (run_id, frame_id)
                           WHERE f.run_id = ? AND d.motion = 'stationary' AND d.object_zone = 'Z01'
                           AND d.object_type = 'person' ORDER BY f.at_ms""", (run,)
                    )
                    previous = None
                    eligible = 0
                    for row in rows:
                        time = row["at_ms"]
                        if previous is None or time - previous != 1000:
                            start = time
                        eligible += int(time - start >= 90_000)
                        previous = time
                    summary["independent_frame_notifications"] = eligible
            yield summary


if __name__ == "__main__":
    print(json.dumps(list(compare()), indent=2))
