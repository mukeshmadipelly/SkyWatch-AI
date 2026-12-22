# Sentinel AI: Drone Security Analyst

**End-to-end architecture and design | FlytBase Agentic AI Engineer assignment**

| Field | Value |
| --- | --- |
| Baseline | **SENTINEL-DESIGN-1.0 (21 December 2026)** |
| Status | **REVIEWED AND FROZEN** for test design. No implementation, test results or deployment sign-off implied. |
| Contract versions | Wire schema `1`, HTTP `/api/v1`, site `ATLAS-01` version `1`, policy `atlas-policy-v1` |
| Audience | Product owner, developer, AI coding assistant, test author and reviewer |
| Environment | Atlas Logistics Hub, a fictional warehouse; one dock, one drone, intermittent outdoor coverage |
| Delivery constraint | Two days for the assignment, including deployment, report and narrated walkthrough |
| Next gate | Write, review and freeze independent test cases and expected results **before** implementing application behavior |

This document is self-contained. It describes what to build and how the parts fit together. It is not the submission report, a test suite or evidence that any target has been achieved. All identifiers, observations and times in examples are synthetic.

**The central decision:** store what was observed separately from what the system concluded. Determine events, elapsed time, counts and critical alerts in reproducible code. Use a language model to help an operator investigate those records, never as the only path to an alert.

## Reading guide

| Need | Sections |
| --- | --- |
| Understand the assignment and chosen scope | [1. Problem and scope](#1-problem-and-scope), [2. Warehouse model](#2-warehouse-model) |
| Divide the work between developers or tools | [3. Architecture and build units](#3-architecture-and-build-units), [14. Delivery sequence](#14-delivery-sequence) |
| Implement the monitoring pipeline | [4. Data contracts](#4-data-contracts), [5. Playback and time](#5-playback-and-time), [6. Policy engine](#6-policy-engine) |
| Build the index, investigations and interface | [7. Storage and evidence](#7-storage-and-evidence), [8. Search and AI analyst](#8-search-and-ai-analyst), [9. API and updates](#9-api-and-updates), [10. Dashboard](#10-dashboard) |
| Add vision or deploy the service | [11. Recorded video](#11-recorded-video), [12. Deployment and operations](#12-deployment-and-operations) |
| Agree what will count as correct | [13. Verification contract](#13-verification-contract), [14. Delivery sequence](#14-delivery-sequence) |

---

## 1. Problem and scope

### 1.1 Problem statement

A docked drone repeatedly observes a fixed property. Video tells a security operator what is visible; telemetry describes the drone and its operating conditions. Neither alone tells the operator whether a vehicle returned, a contractor is in an approved area, a person remained at a closed gate, or part of the patrol was unobservable.

Build a working prototype that processes simulated frames and telemetry as they arrive, describes objects and activities, preserves context across the recording, raises timely security and safety alerts, and indexes individual frames for later investigation. The operator must be able to recover the observations behind a claim, including the associated telemetry or an explicit indication that it is missing.

The assignment permits text descriptions in place of pixel input. A polished dashboard, a one-sentence AI video summary and follow-up questions increase the value of the demo. A publicly accessible deployed app, a short report and a 5–8 minute walkthrough in the candidate's own voice are separate submission deliverables.

### 1.2 Short feature specification

**Owner value:** spend less time watching uneventful footage and reconstructing incidents. See what needs attention, why it matters and where to verify it, without treating every sighting as a new visit.

1. **Observe in context.** Associate each frame with time, monitoring coverage, objects, activities and the best admissible drone sample. Log ordinary activity as well as exceptions.
2. **Recognize incidents.** Apply property, visit and safety policies over time. Notify once per continuous violation, explain the triggering condition and recommend a human review action.
3. **Investigate with evidence.** Retrieve frames, distinct events and incidents by time, object, zone and classification. Explain uncertainty and link each factual claim to inspectable records.

### 1.3 Break the assignment into deliverables

P0 is the required, deployable simulation. P1 is opt-in and must use the same P0 domain model. P2 is outside the two-day build. IDs remain stable for the test plan. Module IDs refer to section 3. The freeze record governs changes.

| ID | Priority | Problem to solve | Observable result | Owner |
| --- | --- | --- | --- | --- |
| FR-01 | P0 | Generate drone state independently of images | Time-stamped telemetry, including periods of loss | M02 |
| FR-02 | P0 | Simulate a video stream | Ordered text frames, including empty frames, at a controllable speed | M02 |
| FR-03 | P0 | Join asynchronous inputs | Each frame has a valid, stale or missing association; no future sample | M03 |
| FR-04 | P0 | Describe objects and activity | Structured detections and a readable observation log with source and zone | M03 |
| FR-05 | P0 | Remember activity over time | Separate sightings, tracks, entries, exits and repeat visits | M04 |
| FR-06 | P0 | Identify security, safety and operational issues | Versioned rule decisions from section 6, including uncertainty | M05 |
| FR-07 | P0 | Make alerts actionable | One incident per qualifying episode, evidence, recommendation and review status | M05, M07 |
| FR-08 | P0 | Index the stream | One index row per accepted frame, not only frames with detections | M06 |
| FR-09 | P0 | Find the right evidence | Time, object, activity, zone, classification and access filters with stable references | M08 |
| FR-10 | P0 | Let reviewers try the system | Deployed monitoring console, incident details, logs and searchable index | M09, M10 |
| FR-11 | P0 | Demonstrate genuine dynamic behavior | Change scenario inputs, pause, replay and compare isolated runs | M02, M07, M10 |
| FR-12 | P1 | Demonstrate pixel processing | Approved prerecorded clip, frame index, sampled detections and tracking | M12 |
| FR-13 | P1 | Summarize a chosen recording | One grounded sentence, evidence links and generation mode | M11 |
| FR-14 | P1 | Answer follow-ups | Read-only tool selection, run-scoped references and cited answers | M08, M11 |
| FR-15 | P0/P1 | Reconstruct an incident | P0: timestamped text evidence and telemetry; P1: seek synchronized video | M08, M10, M12 |
| FR-16, FR-17 | P2 | Semantic similarity and learned baselines | Defer until structured retrieval and fixed rules show measured limitations | Future |
| FR-18 | P0 | Distinguish scheduled from verified visitors | Gate check-in, time window, permitted zones, deviations and overstay | M04, M05 |

**Not in scope:** drone flight commands, real emergency dispatch, facial recognition, license-plate identification, inference about intent, real staff records, public uploads, continuous real-world coverage, training a model, or a production safety certification. Logs are reports of evidence, not proof of wrongdoing.

### 1.4 What a reviewer should be able to do

Open the app without creating an account. Start a simulated patrol. Watch the current frame, battery and zone change together. Inspect a developing incident, jump to its first and triggering observations, and see the rule and telemetry. Search for trucks and switch from **frames** to **entries**. Compare an expected visit with a deviation. If enabled, ask a follow-up and open the cited evidence. Change one scenario parameter and run again without altering the earlier result.

---

## 2. Warehouse model

### 2.1 Property configuration

`ATLAS-01` is a fictional 10-acre logistics property. `DRONE-01` patrols the exterior from one dock. The site uses the IANA zone `Asia/Kolkata`. Normal hours are `[06:00, 22:00)` local every day; 06:00 is open and 22:00 is closed. Monitoring is scheduled in patrol windows, not assumed to be continuous. The camera cannot observe activity inside buildings.

| Zone | Name | Normal use | Baseline policy |
| --- | --- | --- | --- |
| Z01 | Main gate | Staff, deliveries, visitor check-in | Entry/exit boundary, after-hours dwell and vehicle checks |
| Z02 | Parking | Employee vehicles | Log presence and movement; parking alone is not suspicious |
| Z03 | Office exterior | Visitors and staff | Observe external approach only |
| Z04 | Warehouse exterior | Workers, inspections | Log movement and visit context |
| Z05 | Loading bays | Loading and unloading | Mark an emergency exit lane separately from ordinary loading space |
| Z06 | Restricted storage yard | Approved workers | Restricted access |
| Z07 | Electrical and utility area | Approved maintenance | Restricted access and possible smoke/fire review |
| Z08 | Drone dock | Charging and approved service | Restricted access and landing-pad obstruction |
| Z09 | Perimeter | Patrols | Log sightings; proximity alone does not prove a crossing |

The property map is a **schematic**, not a surveyed map. Store `drone_position`, `camera_zone` and `object_zone` separately. Position and altitude alone do not locate an object. A simulated zone is supplied by the scenario. A real clip needs a calibrated image region or explicit annotation for zone-dependent reasoning; otherwise the zone is unknown.

### 2.2 People, vehicles and permission

| Concept | Meaning | What it cannot establish |
| --- | --- | --- |
| Detection | One observable object in one frame | Duration, identity or authorization |
| Track | A sequence of detections in one uninterrupted camera segment | Identity across a camera cut or a later visit |
| Subject reference | Opaque, stable simulated asset or visitor reference from a trusted registry link | A real person's identity from appearance |
| Appointment | Planned purpose, time window and zones | Proof the scheduled person arrived |
| Check-in | Trusted simulated gate event binding a subject to one appointment | Permission in every zone or at any time |
| Entry | Observed outside-to-inside boundary transition | An entry inferred from simply appearing inside |
| Event | A fact or derived episode supported by records | A requirement to notify in every case |
| Incident | An actionable event with a rule, severity and review lifecycle | Confirmation of danger or malicious intent |
| Alert | The notification that an incident opened or materially escalated | A new incident for every supporting frame |

Use this fictional default registry on the selected local demo date. Each visit has one subject binding; an appointment for a person does not authorize a vehicle or vice versa.

| Visit | Purpose | Local window | Approved zones |
| --- | --- | --- | --- |
| VIS-001 | Electrical technician | 10:00–11:00 | Z01, Z07 |
| VIS-002 | Delivery | 11:00–12:00 | Z01, Z05 |
| VIS-003 | Equipment inspection | 14:00–15:00 | Z01, Z04 |
| VIS-004 | Dock maintenance | 16:00–17:00 | Z01, Z08 |

Register check-in, check-out and cancellation as timestamped facts. Reject overlapping open bindings for the same subject or visit. A check-in must refer to a scheduled, non-cancelled visit during `[start, end)`. An existing check-in has a 15-minute departure allowance in approved zones; no new check-in during that allowance. At `end + 15 minutes` permission expires, but the check-in remains open for overstay evaluation. Check-out or cancellation closes the binding immediately. Do not infer departure from an absent camera view.

Only a trusted, matching subject binding can suppress an access alert. When a subject is seen with no matching binding, use **unverified**, not "intruder." Unknown or conflicting evidence never grants permission. An ordinary person in a public area does not need an appointment. Safety conditions are never exempted by a visit.

---

## 3. Architecture and build units

### 3.1 Runtime architecture

Use one modular Python service, one local SQLite database and a React client served from the same origin. Each run has a single ordered processor. The monitoring path is independent of API credentials, the browser, the vision provider and the analyst. The investigation path reads committed records. Optional pixel processing can run offline before deployment.

```mermaid
flowchart TD
    V["Approved video"] --> OA["Optional offline vision adapter"]
    SIM["Simulation: text, telemetry, visits"] --> SRC["Ordered run source and clock"]
    OA --> SRC
    SRC --> VAL["Validate, associate telemetry, normalize observations"]
    VAL --> TRK["Track continuity, crossings and visit context"]
    TRK --> POL["Policy evaluation and incident transitions"]
    VAL --> COM["Atomic commit: observations, decisions, cursor"]
    POL --> COM
    COM --> DB[("SQLite and media references")]
    COM -- "After commit" --> SSE["Revision notification over SSE"]
    DB --> QRY["Run-scoped query and evidence service"]
    QRY --> ANA["Optional read-only analyst"]
    QRY --> API["HTTP API"]
    ANA --> API
    SSE --> UI["Operator dashboard"]
    API --> UI
    UI -- "Run command" --> API
    API -- "Authorized control via coordinator" --> SRC
```

The arrows describe data flow. Only the run coordinator writes monitoring state. Browser commands go through the API and authorization checks. The analyst cannot insert facts, change rules, acknowledge an incident or operate the drone.

### 3.2 Technology decisions and rejected alternatives

| Decision | Why it fits | Limit or reconsideration trigger |
| --- | --- | --- |
| Python, FastAPI, Pydantic | One typed domain and validation boundary; OpenAPI for the client | Keep business logic independent of HTTP and vendor SDKs |
| React, TypeScript, Tailwind CSS | Accessible interactive monitoring, evidence panels and playback | Use native controls and a simple SVG schematic; no map service required |
| SQLite, foreign keys, WAL, short transactions | Exact temporal filters and counts on a single host without another service | One writer; migrate if concurrent writes, replicas or storage limits demand it |
| In-process state reducer and scheduled replay | Reproducible controls, cheap restart and no external queue | Partition by run/drone before introducing distributed workers |
| HTTP commands and Server-Sent Events (SSE) | Mostly server-to-browser updates; built-in reconnection | No binary video over SSE; use media requests for the clip |
| Deterministic rules plus one constrained analyst | Exact thresholds, safe degraded mode and explainable results | No autonomous multi-agent system or model-generated SQL |
| Indexed relational search first | Exact counts, dates and joins are primary requirements | Consider embeddings only for measured failures of descriptive search |
| Precomputed, labeled video detections for the public replay | No shared GPU requirement or repeated inference cost for reviewers | This is not live video inference; disclose the preprocessing |

These are choices for a small, time-limited demo, not a claim that this stack is optimal for a fleet. Pin approved dependency and model versions in the implementation baseline. Treat provider names and availability as deployment inputs, not contracts.

### 3.3 Independently implementable modules

Each row is a work package. The named interfaces are logical boundaries, not microservices. The last column describes how to work in isolation **after the test-first gate**. Do not build a framework or a repository per row.

| Unit | Responsibility and input | Output contract | Can work against |
| --- | --- | --- | --- |
| M01 Contracts and site | Validate site, rules, enums, clock units, run config | Immutable `RunSpec`, domain records and schema version | Reviewed document and fixed config |
| M02 Sources and clock | Expand selected template, settings and patrol schedule | Ordered `SourceBatch` at one event time, plus resume cursor | Manual clock and M01 |
| M03 Observation adapter | Normalize text or recorded detections; match preceding telemetry | `JoinedFrame`, telemetry quality and analysis status | A stream of M01 source records |
| M04 Context | Reduce observations, check-ins and coverage changes | `TrackState`, `AccessContext`, crossings, sightings and loss facts | Directly supplied `JoinedFrame` records |
| M05 Policy and incidents | Evaluate M04 facts, telemetry, health ticks and versioned rules | `Decision`, episode changes, `EvidenceRef` and recommendations | State plus one input batch; no database or network |
| M06 Storage | Store a complete batch, state checkpoint and revision | Atomic `commit`, `load_checkpoint`, indexed read operations | Domain records and a temporary database |
| M07 Run coordinator | Serialize source, adapter, state, rules and persistence | Committed `RunSnapshot` and revision notification | Manual clock, replay source, replaceable storage |
| M08 Query service | Authorize a run and apply typed filters to committed facts | `Page`, `Statistics`, `EvidenceBundle`, `Coverage` | Populated read-only data store |
| M09 API and updates | Session, request validation, commands, queries, SSE, optional analyst routes | Versioned JSON and revision stream | Coordinator and query interface substitutes |
| M10 Dashboard | Render snapshots and evidence, submit commands, handle reconnect | Keyboard-operable user workflows | Reviewed API examples and a mocked transport |
| M11 Analyst | Interpret a question, execute allowed M08 reads, validate claims | `Answer` or explicit unavailable/insufficient result | Recorded tool responses and a provider substitute |
| M12 Vision adapter | Decode an approved clip, detect, track and optionally enrich | Versioned frame manifest consumable by M02/M03 | Local approved clip and pinned model, no running web app |

**Dependency order:** M01 precedes all units. M02, M03 and M06 can be prepared in parallel. M04 consumes M03; M05 consumes M04; M07 combines M02–M06. M08 needs M06; M09 connects M07 and M08; M10 consumes the M09 contract. M11 plugs into M09 through M08. M12 replaces only the frame producer. M11 and M12 are independent, so neither can block the simulation.

Keep the domain free of UI types, database cursors and model responses. Only adapters translate external formats. Generate the HTTP schema from the validated server models and check client types against it rather than maintaining two divergent schemas.

---

## 4. Data contracts

### 4.1 Shared conventions

- Wire version `1`: UTF-8 JSON, lower-case `snake_case` names, explicit enums. Reject unknown fields on commands and impossible combinations. Distinguish `null` (unknown) from zero, `false` and an observed empty list.
- All records belong to a server-assigned `run_id`. A run is one immutable input configuration and its accumulated results, possibly over several patrols. A new replay is a new run. A guest session may own several runs. Never aggregate two replays by default.
- A `patrol_id` identifies a scheduled monitoring window. A `segment_id` identifies uninterrupted camera context inside it. A new patrol or camera cut starts a new segment. A cut invalidates visual continuity but does not reset telemetry or battery state within that patrol. Seeking in the UI is not a source change.
- Use UTC instants with milliseconds and `Z` on the wire, integer epoch milliseconds for storage and arithmetic, and local time with date and offset in the UI. Do not store a time of day alone. Use monotonic elapsed wall time only for scheduling and latency measurement.
- IDs are opaque strings, unique within a run for their record type. Each input carries `stream` and a nonnegative `source_seq`, increasing per stream across the run. The batch supplies `run_id`, `patrol_id` and `segment_id`. The stable input key is `(run_id, segment_id, stream, source_seq)`. A frame has a zero-based `frame_no` within the segment. Processing order follows section 5.3, never display IDs.
- Every run retains `schema_version`, `site_version`, `policy_version`, template/manifest version, seed and enabled model/adapter versions. A policy edit creates a new run; it never silently reclassifies history.

### 4.2 Inputs

| Record | Required content | Constraints |
| --- | --- | --- |
| `RunSpec` | `site_id`, `drone_id`, `mode`, `template_id`, `start_at`, `seed`, `parameters`, version snapshot, ordered patrol windows | `mode` is `simulation` or `recorded`; only catalog IDs and validated parameters |
| `SourceBatch` | `run_id`, `patrol_id`, `segment_id`, `at`, ordered visit facts, telemetry samples, frames, optional clock/window markers, `next_cursor` | All records have the same event instant; empty lists are legal |
| `TelemetrySample` | `telemetry_id`, `at`, `drone_id`, `battery_pct`, `altitude_m`, `speed_mps`, `flight_state`; optional latitude, longitude, `heading_deg`, `camera_pitch_deg`, `signal_pct` | Finite values, percentages 0–100, heading `[0, 360)`, valid coordinate pair or neither, nonnegative speed; site bounds enforced |
| `VisitFact` | `visit_id`, `at`, `kind`, `subject_ref` for a binding | `check_in`, `check_out` or `cancel`; validated against the run registry |
| `FrameInput` | `frame_id`, `at`, `frame_no`, `camera_zone`, `source`, `observations`, optional `media_ref` and `covered_features` | Recorded media uses an approved asset ID and presentation offset. A scripted frame may declare which features are fully visible; omission is not proof a feature is clear. |
| `SimObservation` | `track_local`, `phrase`, `motion`, `object_zone`, optional `gate_side`, `feature`, `subject_ref` | Primitive visible facts only; no event type, policy decision, expected output or alert flag |
| `ClockMarker` | `at`, `kind` | `window_start`, `tick`, `window_end` or `run_end`; generated by the source, not inferred from telemetry |

**Simulation perception.** Scripted phrases are controlled text, not unrestricted language. Split each frame into zero or more object phrases with separate tracking and location metadata. Normalize case and whitespace; use longest matching noun phrase, and extract only explicit attributes. Initial classes: `person`, `truck`, `car`, `motorcycle`, `package`, `smoke_like`, `flame_like`, `obstacle`, `other`, `unknown`. Map "pickup" and "pickup truck" to `truck`. Preserve "blue Ford F150" only when supplied, not because a truck looks plausible. An unrecognized phrase becomes `unknown` with the source text, not an empty frame.

`motion` is `stationary`, `walking`, `moving`, `loading`, `unloading` or `unknown`. `gate_side` is `outside`, `inside` or `unknown`. `feature` can identify `exit_lane` or `dock_pad`, or be null. `vehicle` in policy predicates means `truck`, `car` or `motorcycle`. Only the trusted manifest can bind a track to a simulated subject; a repeatable asset ID alone does not grant permission. A frame with no visible objects has an empty observations list and successful analysis. A missing frame has no frame row; the coverage mechanism records the absence. Never supply "loitering", "unauthorized" or a future entry count as a simulated detection.

### 4.3 Normalized observation

`JoinedFrame` contains the indexed frame, its telemetry association and zero or more normalized detections. The same contract serves both sources. An illustrative record at the end of 90 seconds of gate observation:

```json
{
  "schema_version": 1,
  "run_id": "run_7",
  "segment_id": "seg_1",
  "frame_id": "F0090",
  "frame_no": 90,
  "at": "2026-12-20T18:31:00.000Z",
  "drone_id": "DRONE-01",
  "source": "simulation",
  "camera_zone": "Z01",
  "media_ref": null,
  "analysis_status": "analysed",
  "description": "Person standing near the main gate.",
  "telemetry": { "telemetry_id": "T0090", "quality": "valid", "age_ms": 0 },
  "detections": [
    {
      "detection_id": "D0090",
      "track_id": "seg_1:P7",
      "subject_ref": null,
      "object_type": "person",
      "attributes": {},
      "motion": "stationary",
      "object_zone": "Z01",
      "zone_source": "script",
      "gate_side": "unknown",
      "feature": null,
      "bbox": null,
      "score": null,
      "origin": "script"
    }
  ]
}
```

| Field | Semantics |
| --- | --- |
| `analysis_status` | `analysed` = directly processed; `tracked` = prediction only; `not_analysed` = index only; `failed` = frame exists but analysis failed. Only direct observations support new visual decisions. |
| `bbox` | Null or normalized `[left, top, right, bottom]` on the original image, ordered and within `[0, 1]`; never fabricate boxes for text |
| `score` | Detector score in `[0, 1]` or null. Not a probability of wrongdoing. Simulated objects have no invented confidence. |
| `origin`, `zone_source` | Origin `script`, `detector` or `prediction`; zone source `script`, `calibrated`, `annotation` or `unknown`. Preserve model-generated attributes separately with provenance. |
| `track_id`, `subject_ref` | Either may be null. A direct detection without a track remains searchable; it cannot accrue dwell time. Never let a vision model assign a trusted subject. |

### 4.4 Derived contracts

| Contract | Minimum fields |
| --- | --- |
| `TrackState` | Track key, class, first/last direct times, last known zone and side with observation times, continuity status, optional subject, qualifying episode starts |
| `AccessContext` | Subject/visit reference if verified, status, policy time, eligible zones, binding evidence and reason code |
| `Decision` | Rule and version, subject/track/device scope, predicate facts, measured value and threshold with units when relevant, event time, transition, severity, reason, evidence and recommendation code |
| `EvidenceRef` | Typed reference to a frame/detection, telemetry sample, coverage gap, visit fact or earlier event, plus role `first`, `support`, `trigger`, `prior`, `latest` or `end` |
| `RunSnapshot` | Run, revision, state, mode, speed, committed time, active segment, latest frame and telemetry with their own timestamps, counts, coverage, capability flags and warnings |
| `EvidenceBundle` | Event/incident, policy snapshot, actual predicate values, ordered evidence, linked telemetry and quality, relevant visit facts, observation gaps and recommended action |
| `Answer` | Run and snapshot time, generation mode, answer text, cited claim references, coverage note, limitations, ordered result references and optional continuation |

Never pass raw provider output into these records. Validate shape, field bounds, run ownership and consistency with stored evidence first.

---

## 5. Playback and time

### 5.1 Scenario generation

Generate primitive observations, not expected decisions. The player, not the rules, knows the template. Use a fixed input manifest or a seeded generator so the same configuration produces the same ordered facts. Keep reference labels, expected alerts and evaluation data out of the runtime manifest, UI logic and model prompts.

| Template | Inputs the operator can change | Observations emitted |
| --- | --- | --- |
| `warehouse_day` | Demo date, playback speed | Short patrol windows covering ordinary work, gate movements, visitors, evening activity and coverage gaps |
| `gate_wait` | Start time, duration, stationary/walking, optional visual interruption | One tracked person at Z01 followed by a visible departure; no precomputed dwell flag |
| `vehicle_visits` | Start time, total entries including the first, interval, same or different simulated assets | Gate sides before and after each crossing, loading area sightings, departures and later arrivals |
| `service_visit` | Appointment, check-in present/absent, destination, observation time | Visit facts, gate sighting and subsequent zone observations of the bound or unbound subject |
| `safety` | Zone, observed object/feature, duration | Exit-lane occupation, landing-pad obstacle or smoke/flame-like cues |
| `drone_health` | Battery profile, telemetry and video interruption intervals | Independent samples, frames and clock ticks; allow simultaneous feed loss |

Simulation windows are non-overlapping `[start, end]` intervals. Emit a frame, a telemetry sample and an independent health tick at `start` and every second strictly before `end`. Either feed may be suppressed; ticks continue. A presence of `d` seconds has observations at offsets `0` through `d` inclusive; a scheduled departure is a separate observation at `d + 1`. Include it inside the window. A scripted camera absence is not a reported departure.

For the public lab, expose only catalog options: presence `0–600` seconds, `1–5` vehicle entries with `1–120` minutes between entries, battery `0–100%`, and bounded gaps inside a patrol. Check that crossings do not overlap. Split long waits into explicit non-patrol intervals. Cap a run at `24` hours of event span, `3,600` monitored seconds and `10,000` frames; reject oversized configurations before allocating a run. Template descriptions can explain the exercise but must not display a hardcoded result.

### 5.2 Run lifecycle

- `ready` has a validated manifest, immutable configuration and no processed frames. `play` starts `running`; `pause` finishes the current atomic batch and enters `paused`. `play` resumes at the next cursor. `completed` means the manifest is exhausted. `failed` reports an unrecoverable input or storage problem, not a successful partial analysis.
- Simulation speeds are `1x`, `10x` and `30x`. A clock schedules the next input with a timer; it never sleeps inside a database transaction or spins while paused. Speed changes wall-clock scheduling only. Process all due facts in order; if behind, show processing lag rather than skipping facts.
- Skip the wait between scheduled patrols, mark the interval **not monitored**, and begin a new segment. Preserve earlier events, subject-level entry history and valid visit records within the run. Never preserve visual dwell across segments.
- Review and seeking are read-only operations over the committed prefix. They do not rerun rules, move the processing cursor, change the meaning of "today" or reveal future detections. Restart creates a fresh run. After process restart, restore a previously running run as `paused` at the last committed cursor.

### 5.3 Batch order and atomicity

For each event instant `t`, M07 applies the following contract:

1. Validate the source key and ordering against the immutable manifest and committed cursor. Check retry identity before rejecting backward time. Identical retried input is a no-op; conflicting reuse of a key or a new out-of-order record stops the run with a diagnostic. Do not silently rewrite a past incident. Live out-of-order ingestion is a future adapter concern.
2. Begin the scheduled window if applicable. Apply visit changes in source order, then all valid telemetry samples, then frames in frame-number order. At equal times, the just-received telemetry and effective check-in are therefore available to the frame.
3. Normalize and associate each frame, update track and access context, and evaluate policies. Evaluate battery on valid telemetry even without video. Evaluate link health on clock ticks after processing same-time arrivals. When windows touch, close the old window before starting the next. An end marker alone is not a health tick and cannot generate an outage.
4. Produce new state and evidence without changing the published state. In one short transaction persist the inputs, derived records, incident changes, resumable state, next cursor and incremented run revision. Commands and acknowledgments use the same serialized writer. No provider or network call belongs inside the transaction.
5. Only after commit, replace the in-memory state and notify clients of the revision. On rollback discard the pending state. If the notification is missed, the next snapshot still exposes the committed incident. The browser does not own any business timer.

### 5.4 Telemetry association and coverage

For a frame at `t`, take the latest validly formed telemetry sample for the same run, drone and patrol window with `sample.at <= t`. On a tie, use the greatest source sequence. The one-pass implementation keeps the last sample; a historical lookup uses the time index.

| Association | Boundary | Meaning |
| --- | --- | --- |
| `valid` | `0 <= age_ms <= 2000` | Display values as linked telemetry with the actual sample time |
| `stale` | `age_ms > 2000` | Retain the last sample reference and age for inspection; do not claim current drone state |
| `missing` | No preceding valid sample | Null ID and age, explicit warning, frame still indexed |

Never join to a later sample, even if it is closer. Keep the original association on replay. A stale or missing sample cannot establish location. A separately known scripted or annotated object zone can still support a visual rule; otherwise mark the location-dependent decision unavailable.

Track three separate notions of completeness:

- **Scheduled coverage:** union of patrol windows clipped to the requested time range. Time outside them is unmonitored, not safe.
- **Feed coverage:** expected versus received samples/frames during a window. The first missing expected frame or sample starts a gap for that feed, not a missing clock tick. Report `[first_missing_at, next_arrival_or_window_end]`; mark an ongoing gap as open. Staleness and an outage alert are different thresholds.
- **Analysis coverage:** counts of directly analyzed, tracked-only, deliberately skipped and failed frames. An unprocessed frame is not evidence of absence.

At window start use that instant as the initial health reference until the first valid arrival. `O03` and `O04` measure from the **last arrival or window start**, not from the first missing tick. At 1 Hz the first possible triggers are 11 and 6 seconds later, respectively, if still missing. A same-time arrival wins. Pausing cannot cause an outage.

---

## 6. Policy engine

### 6.1 Context reduction

**Continuity.** A timed visual condition starts at the first qualifying direct sample. Connect direct positives only on the same track and segment, at most **2,000 ms** apart, with no contradictory evidence or blind interval. Apply these distinctions before evaluating the next positive:

| Observation between positives | Effect on temporal state |
| --- | --- |
| Missing expected video frame, failed analysis, declared blind interval or camera cut | Break continuity immediately, even if the next positive is exactly 2 seconds after the previous one. Discard pending dwell and prior gate side. |
| Deliberately unsampled frame, prediction only or a single detector miss without evidence of departure | Neither extend nor clear presence. Bridge only if direct support returns within 2,000 ms. Otherwise expire continuity before processing the new observation. |
| Direct contradiction, such as walking away or leaving the relevant zone | End eligibility at that observation. Never combine durations across people or visits. |
| Telemetry gap only | Preserve visual continuity when the object zone is independently known; show degraded telemetry separately. |

**Elapsed time.** `observed_span_ms = last_qualifying_at - first_qualifying_at`. Trigger on the first qualifying direct observation at or beyond the threshold, not on a timer extrapolating presence. Evaluate eligibility at every qualifying observation. For after-hours dwell, a daytime sighting does not start the clock; opening time ends eligibility. Midnight does not reset it. A detection without a usable track can support an immediate zone review but not a duration.

**Movement.** Record a sighting on the first direct observation of a track and an observed zone change when both zones are known. Emit one `entry` for an outside-to-inside transition and one `exit` for the reverse, on consecutive trustworthy Z01 gate-side samples for the same continuous track. Equal sides do nothing. Unknown side, loss or a cut invalidates the prior side. The first sighting inside is not an entry. Store both sides' evidence. No boundary calibration means no inferred crossing.

**Repeat visits.** Count distinct `entry` events, not detections, boxes, captions or tracker IDs. A verified simulated vehicle reference can link visits across windows. Without it, report "two blue-truck entries; same vehicle not established." Match the requested class and attributes on the entering vehicle, not on another detection in the same frame.

**Access.** Resolve each person or vehicle against the facts effective at the observation, never against a later registry state, in priority order: unknown object zone gives `unknown`; an open binding outside its approved list in a restricted zone gives `out_of_scope`; an open binding past the allowance gives `expired`; an in-time binding in an approved zone gives `allowed`; an unbound restricted observation gives `unverified`; otherwise use `not_required`. Preserve the time and zone checks separately even if both fail. Only `allowed` exempts `S01` or `S05`. For `S06`, on-site evidence means Z02–Z08 or the inside of Z01, not an unknown side or perimeter proximity.

### 6.2 Baseline decision table

All times use section 5. Conditions describe **reviewable indicators**, not findings of guilt. These 14 rule IDs and comparison operators define the frozen `atlas-policy-v1` snapshot. The rules, not the LLM, supply the minimum recommendation. Only the listed rules are P0.

| Rule | Condition and scope | Classification / severity | Recommended operator response |
| --- | --- | --- | --- |
| S01 | Same stationary person in Z01 after hours, no verified in-scope exception, continuous span `>= 90 s` | Suspicious / high | Review the gate sequence and verify expected presence |
| S03 | New vehicle entry raises a verified asset's distinct entry count from below 3 to at least 3 in `(t - 2 h, t]` | Suspicious / medium | Review the linked crossings and delivery schedule |
| S04 | Direct person or vehicle observation in Z06, Z07 or Z08 with `unverified` access | Suspicious / high | Check the access record with site security |
| S05 | Vehicle `entry` outside operating hours without a matching active gate permission | Suspicious / medium | Verify after-hours delivery authorization |
| S06 | A still-checked-in visitor is directly observed on site at or after `visit.end + 15 min` | Suspicious / medium, high if restricted | Verify the work order or exit status |
| S09 | Subject with an open check-in directly observed in a restricted zone outside the approved list (`out_of_scope`) | Suspicious / high | Compare approved and observed zones before escalation |
| H01 | Same stationary vehicle occupying the Z05 exit lane for `>= 15 s` | Hazardous / high | Ask the site team to verify emergency access |
| H04 | A person, vehicle, package or obstacle directly occupying `dock_pad` in Z08 | Hazardous / high | Flag the dock for operator inspection before use |
| E01, E02 | Direct scripted flame-like or smoke-like cue, respectively, in a monitored scene | Hazardous and emergency / critical | Immediately notify the operator to verify and follow the property emergency procedure |
| O01, O02 | Valid battery sample `< 20%` or `< 10%`, respectively | Operational / medium or critical | Review battery and return-to-dock readiness with the operator |
| O03 | Time since last valid telemetry or window start `> 10 s` on a monitoring tick | Operational / high | Display degraded telemetry and check the data link |
| O04 | Time since last frame or window start `> 5 s` on a monitoring tick | Operational / high | Flag visual coverage loss and verify the video feed |

Normal operations such as arrivals, loading, parking, approved maintenance, departures and docking remain searchable without requiring an alert. `S02` (unexpected restricted visitor) is a reason under `S04`, not a second alert. `O05` (pad obstruction) is covered by `H04`. No separate rule for unverified presence at an ordinary public gate. Unattended packages, uncalibrated perimeter crossings, spills, injury/collision inference and missed-patrol scheduling require additional evidence or sensors; do not silently claim support.

### 6.3 Incident identity and transitions

Use `episode_key = (run_id, rule_family, scope_key)` with at most one active incident per key. Give every new episode its own immutable `incident_id`. The first opening captures rule version, trigger time, threshold facts, severity and evidence. A repeated positive updates evidence and last-supported time, not the opening count.

**Count facts separately from decisions.** Persist one base `entry` per crossing. Each qualifying rule family creates its own actionable event and incident referencing that fact. `S03` and `S05` can therefore produce two distinct reviews for one crossing, never two entries. Access precedence applies only within access; it cannot suppress a concurrent safety or emergency condition.

| Family | Scope and transition rules |
| --- | --- |
| Dwell and exit-lane obstruction | Track plus zone. Retain qualifying references until the threshold is reached. Movement away, an explicit clear or loss of eligibility ends the condition. |
| Access | Track, or zone-level untracked observation group when track is unavailable. Choose one reason in order `S09`, `S06`, `S04` when multiple access predicates apply. Update a continuing violation in place. Do not conflate separate known tracks. |
| Entry policies | `S05` belongs to the crossing; `S03` to the counted vehicle and threshold crossing. Remove expired entries before comparing the count before/after the new entry. These are point events: notify once, keep review pending, no ongoing presence implied. |
| Dock and emergency | One episode per feature/zone and family. Smoke and flame cues in the same zone share an emergency; `E01` takes precedence, with both cues retained. Unknown-zone emergencies use the current segment; `H04` always requires the known dock feature. |
| Battery | One episode per drone. Below 10% is critical, 10% through less than 20% is medium. Set current severity from the latest valid sample, retain peak severity and end on a valid reading `>= 20%`. A stale value cannot end or escalate it. `O03` is independent. |
| Link health | Separate telemetry and video episodes per drone, with the last valid sample, gap and triggering tick as evidence. A valid new arrival ends its outage. |

Two independent state axes:

- **Observation:** pending candidate (internal only) becomes `active` on a qualifying trigger. A verified end becomes `ended`. A loss of supporting coverage or end of patrol without a visible end becomes `unobserved`, not "resolved" or "left." Point events start and end at the trigger. A new observation after broken continuity is a new episode, not proof of the missing interval.
- **Review:** `new` becomes `acknowledged` only through an explicit human action. Acknowledging never ends the observed condition. Escalation returns the review to `new`. Store who, when and what changed. Ending the condition never erases a pending review.

An explicit clear is a direct contrary observation, a trusted change that removes the violation or a clear scripted feature listed in `covered_features`. A missed detection alone is not a verified end. An active visual episode becomes `unobserved` on a visual continuity break or when direct support is more than 2 seconds old. Record the time of loss separately from the last supported time. At patrol end mark still-active episodes `unobserved`, including device conditions with no recovery sample.

An opening or a rise above the previous **peak** severity generates one durable alert transition. A downgrade, return to an earlier peak, reason change at equal severity, refresh or reconnect does not reopen review. Deduplicate openings by `(run_id, rule_family, scope_key, episode_start_input)` so two different people in one frame do not collide. When no frame exists, cite the gap, triggering tick and last sample if available, not an invented image.

### 6.4 Trace from observation to evidence

A person appears at the main gate at **23:59:30 IST on 20 December**. In a 1 Hz uninterrupted sequence, `F0000` starts the stationary condition. At `F0090`, **00:01:00 IST on 21 December**, 91 direct samples span 90 seconds. The normalized record in section 4 is that last observation. The incident records both dates: `started_at` is the first qualifying sighting, `triggered_at` is the first positive at the threshold. The previous day's frame remains accessible from today's incident.

The operator sees: *"Person remained at the main gate for 90 seconds after closing. Review the gate sequence and verify expected presence."* The evidence panel opens `F0000`, `F0090`, the supporting sequence, `T0090` and the `S01` predicate values. A later sample can extend the duration without changing that original decision.

---

## 7. Storage and evidence

### 7.1 Logical schema

Use SQLite with foreign keys enabled on every connection. Use a local persistent volume, not a shared network filesystem. Apply versioned migrations before accepting requests. Store IDs as text, booleans as constrained integers, event instants as integer milliseconds and measurements as bounded numbers. Keep frequently filtered fields in typed columns. JSON is for bounded version snapshots, sparse attributes and checkpoints, not for the main query predicates.

Every run-owned table carries `run_id`; child references include it in the foreign key. All reads first establish session ownership of the run. Keys below are **within that run** unless stated otherwise.

| Table | Key and principal fields | Meaning and constraints |
| --- | --- | --- |
| `sessions` | Session ID, creation and expiry times | Server-side anonymous workspace ownership; no real identity records |
| `runs` | Globally unique run ID, session ID, spec snapshot, mode, status, speed, revision, cursor, committed time, checkpoint | One configuration and committed prefix. Session deletion cascades to its runs. |
| `segments` | Segment ID, patrol ID, window bounds, source, camera mapping, asset ID if present | Defines coverage and media time base |
| `visits`, `visit_facts` | Visit ID, purpose, window, approved zones; fact ID, subject reference, action, effective time | Appointment snapshot plus ordered changes; facts are not retroactively overwritten |
| `telemetry` | Telemetry ID, patrol, drone, time, sequence and fields from section 4 | Unique source key, independent of frame arrival |
| `frames` | Frame ID, segment, frame number, time, camera zone, covered features, description, media offset, analysis status, telemetry ID, age, quality | Unique `(run_id, segment_id, frame_no)` even if there are no detections |
| `detections` | Detection ID, frame ID, track ID if known, source phrase, object class, color, attributes, motion, zone, zone source, feature, side, box, score, origin | One frame to many detections; keep the observation separate from policy interpretation |
| `access_at_capture` | Detection ID, subject and binding references if present, status, zone and time eligibility, reason | One immutable assessment per directly observed person or vehicle. A later check-in must not authorize an earlier frame. |
| `tracks` | Track ID, segment, subject reference if verified, class, first and last direct times, state | Summary for navigation; detailed history comes from detections |
| `events` | Event ID, kind, track/subject, zone, start, detection/trigger time, last supported time, end, end reason, access at decision | Sightings, transitions, check-ins, entries/exits and qualifying episodes. Use one row per fact/episode. |
| `event_tags` | Event ID and category | Multiple labels per event; do not force a single mutually exclusive class |
| `incidents` | Incident ID, unique actionable event ID, family, scope key, rule/version, first trigger, current and peak severity, observation/review states, recommendation | One actionable parent for all its supporting records |
| `incident_changes` | Change ID, incident ID, revision, event time, recorded time, change kind, reason, measured facts, actor | Immutable opening, escalation, end/loss and review history. Alert count is not the number of updates. |
| `coverage_gaps` | Gap ID, segment, affected feed, start, end, cause, last valid record, trigger tick if any | Distinguish planned gaps, feed loss and analysis failure |
| `event_evidence` | Event ID, role, time and one target: frame, telemetry, gap, visit fact or prior event; optional detection within a frame | Typed foreign keys with a one-target check. Insert base facts before derived events at the same instant. Event links can point only backward in that order. |
| `audit` | Timestamp, anonymous actor, run, revision, action, outcome, request ID | Minimal operational history; exclude secrets, raw prompts and image bytes |

Store a reference to an approved media asset plus presentation offset, not a full copy of every image. Text is primary evidence for simulation. If an asset becomes unavailable keep the index, declare media unavailable and do not substitute a neighboring frame.

### 7.2 Index and write strategy

Prefix run-local indexes with `run_id`. Include a unique ID as a tie-breaker on time-ordered lists.

| Access pattern | Index after the run prefix |
| --- | --- |
| Time range, seek a frame | `frames(at, frame_id)` and unique `frames(segment_id, frame_no)` |
| Latest telemetry, replay a sample | `telemetry(drone_id, patrol_id, at, source_seq)` |
| Object filters and track history | `detections(object_type, color, frame_id)`, `detections(track_id, frame_id)`, `detections(frame_id)` |
| Entries and repeat visits | `events(kind, triggered_at, event_id)`, `events(subject_ref, kind, triggered_at)` |
| Zone, tags and incidents | `events(zone, triggered_at)`, `event_tags(category, event_id)`, `incidents(review_state, first_triggered_at)` |
| Evidence in either direction | `event_evidence(event_id, at)`, `event_evidence(frame_id, event_id)` |
| Deduplication | Unique active `(family, scope_key)` where observation state is `active`, plus unique opening input and transition identity |

Use parameterized queries, bounded pages and one short write transaction per ordered batch. Do not scan the entire recording on each frame. Keep active tracks in a map and recent verified entries in per-subject time-ordered queues. Expire old queue entries as time advances. Work per observation is proportional to the objects and applicable rules, plus indexed writes. Measure query plans before adding more indexes.

Keep only references to the pending dwell interval, bounded by maximum observation rate and threshold. On triggering, link the relevant direct samples, including the first and trigger records. Append new supporting evidence once per observation. Use the greatest supporting time for "latest"; do not rewrite earlier roles. Retain both crossing observations and prior entry event IDs for a repeat-entry decision. Save enough active state, recent entries, freshness references, visit bindings and source cursor to resume without duplicate alerts.

### 7.3 Frame-level classification without losing context

Expose a derived frame view with `normal_activity`, `suspicious`, `hazardous`, `emergency`, `operational`, `restricted_zone` and `unverified_access`. Each field is `yes`, `no` or `unknown`, independently. The database stores the evidence and its provenance, not editable yes/no guesses.

- Derive activity tags from **directly linked supporting detections/events**, not all frames with a similar timestamp. For crossing-based incidents link the triggering crossing frames as well as the base fact. Ordinary in-hours movements, loading, parking and verified in-scope visits can support `normal_activity`; no alert alone is not positive evidence of normal activity.
- A frame can contain both an ordinary delivery and a hazard. `restricted_zone` describes known object location, not a violation. `unverified_access` is `yes` for a person or vehicle in a restricted zone with `unverified`, `expired` or `out_of_scope` status; expose the actual reason too.
- For each flag, any matching positive is `yes`; use `no` only when there was enough relevant observation to evaluate it, otherwise `unknown`. An unexamined frame must not become a negative. A device-only issue remains on the operational timeline unless there is a direct frame association.
- Preserve the difference between **known at capture** and **linked later**. Earlier supporting frames may gain a retrospective incident link after a threshold is crossed. Show its trigger time; never imply the operator was alerted earlier. Purely contextual references, such as a prior visit, do not transfer the later incident's classification to that visit.

This design makes the evidence explorer convenient while preserving the original scene description, the decision time and the reason for any later interpretation.

---

## 8. Search and AI analyst

### 8.1 Query semantics

The dashboard and the analyst use the same M08 query service. Establish the owning session, run, committed revision and time range first. Interpret "today" relative to the **run's committed event time in `Asia/Kolkata`**, not the server clock. Before the first input, use the configured start date and report that no observations have been processed yet.

Resolve dates to half-open UTC ranges `[from, to)` from local calendar boundaries. Include only committed records with `from <= at < to` and `at <= as_of`; the latest committed frame must not disappear at the upper bound. Frames use capture time. Point events and default incident lists use trigger time. `time_mode=overlap` includes episodes where `started_at < to` and `last_supported_at >= from`. Do not extend lost activity to the end of the day. Evidence may extend outside the filter; label it as supporting context.

| Operator intent | Query grain and operation | Evidence returned |
| --- | --- | --- |
| Daily overview | Group events by kind and incidents by category/severity; include coverage | Representative event references, actual counts and gap intervals |
| Suspicious activity today | Distinct incidents tagged `suspicious`, ordered by trigger time | First/trigger/latest frames, associated telemetry, visit and rule facts |
| All truck frames | Frames with an existing matching detection, once per frame | Matching boxes or text and frame-specific telemetry |
| All truck events | Distinct events involving a truck through their own supporting detection | Event type, time, zone and linked frame IDs |
| Number of blue-truck entries | Count distinct `entry` IDs whose entering detection is a blue truck | Both gate sides per crossing, plus identity qualification |
| Contractor permission | Visit facts effective at the cited time plus actual observed zone | Binding source, approved zones, effective interval and reason |
| Battery during an incident | Samples in the event interval, plus the exact association for each selected frame | Values, sample times, missing/stale status and gaps |
| Activity during missing coverage | Intersect requested window with recorded gaps | What was observed and what cannot be established |

Use `EXISTS` or equivalent same-detection filtering rather than joining all detections and counting rows. Counts are computed over the full filtered set **before pagination**, never from the visible page. A multi-tagged incident can appear under more than one facet; compute the overall total by distinct ID. Distinguish "none observed in the monitored period" from "no coverage for this period."

### 8.2 Bounded analyst workflow

The P0 operator can always search, read a deterministic activity summary and open evidence. P1 adds natural-language interpretation, grounded synthesis and conversational references. The model does not watch every frame.

1. Validate a question of 1–500 characters. Resolve any previous answer reference in the same session and run. Keep the last five ordered result lists for at most 30 minutes, not a shared global chat history.
2. Provide the model with the approved intents, schema, time context and small set of prior references. It selects a typed read plan; server-supplied run and session scope cannot be changed by the model. Reject unknown tools, fields and out-of-range parameters.
3. Execute at most four bounded reads in one short, consistent read snapshot. Capture exact totals, coverage, supporting IDs and a compact fact set. Close the database transaction before any model call. Do not send a full day's frames to a provider.
4. Have the model select and explain cited facts. Require a structured response with supported claim types, references and a permitted recommendation code. Render numbers, times, names of zones and policy thresholds from the server's facts. Reject unsupported identities, references, conclusions or actions.
5. Show the answer with the snapshot time, mode, coverage, limitations and **Open evidence** links. Persist only the bounded references needed for follow-ups. If the earlier list is expired or ambiguous, request a selection rather than guessing.

| Allowed read tool | Inputs in addition to server scope | Result |
| --- | --- | --- |
| `search_frames` | Time range, object/attribute, activity, zone and classification filters | Matching frame references, total and direct observations |
| `search_events` | Range, event kind, tags, severity, object or zone | Ordered event and incident references |
| `get_object_history` | Track or verified asset reference from the run | Sightings, crossings and continuity limits |
| `get_incident_evidence` | Incident ID | Evidence bundle from section 4 |
| `get_telemetry` | Frame ID or bounded time range | Exact association or sample series |
| `check_visit_record` | Visit reference and instant | Permitted zones, check-in state and scope at that instant |
| `get_zone_policy` | Zone or rule ID | The run's versioned rule, not the current default |
| `get_monitoring_coverage` | Time range | Scheduled, observed, skipped and missing intervals |
| `get_daily_statistics` | Local date and optional object/zone | Exact aggregated counts plus representative references |

For "show the second incident," use the second ID from the previous displayed ordering, not the second row of a newly sorted live query. For "was it the same truck?", require a verified linking reference. For "summarize this video", use the full committed recording's event aggregates and highest-priority evidence, produce exactly one short sentence and display citations and coverage separately. A partial run must be labeled "so far."

**Provider boundary.** Use a server-side adapter for the GPT analyst endpoint only after verifying its model ID, supported tool schema, availability and permitted data use. Gemini is an alternative configured adapter, not an automatic transfer of data between providers. Use only approved synthetic facts. Allow at most two provider calls per answer, a 10-second total deadline, 20 returned evidence references and a bounded response length. No arbitrary SQL, shell, browser, file, outbound URL or write tool is exposed.

**Failure behavior.** A model timeout, schema error, unsupported claim or missing key is visible. For a recognized intent show a clearly marked **structured result, AI unavailable**; otherwise show the relevant filters and no fabricated answer. If a safe summary cannot be produced, display the deterministic summary labeled `template`, never `ai`. Answer modes are `ai`, `template` and `unavailable`. A model outage does not change incident timing, evidence or counts.

---

## 9. API and updates

### 9.1 Resource contract

Use same-origin HTTPS JSON under `/api/v1`. The table uses `{r}` for a run ID. Each run path is relative to `/api/v1/runs/{r}` except the explicitly marked root routes. The operator cannot supply the session owner, telemetry, detections or rule outcomes. Requests use the versioned types in section 4.

| Method and route | Request | Successful result |
| --- | --- | --- |
| `POST /sessions` (root) | Same-origin guest bootstrap | Isolated session cookie, expiry and CSRF token |
| `GET /catalog` (root) | None | Site, approved template IDs, available parameters, defaults, limits and enabled features |
| `POST /runs` (root) | Template ID, UTC start with `Z`, seed, parameters, mode | `201` with ready run ID and initial snapshot |
| `GET /runs` (root) | Bounded page | Only the session's prior runs and their statuses |
| `GET /snapshot` | None | Current `RunSnapshot` with summary and last committed revision |
| `POST /controls` | `action = play, pause` or `set_speed`; `speed` only where applicable | Committed control state and revision |
| `GET /updates` | SSE connection, optional last event ID | Revision changes and keep-alive comments |
| `GET /frames` | Time, object, color, motion, zone, track, flags, access status, quality, page | Frame matches with total; direct observations by default for object filters |
| `GET /frames/{id}` | Run-scoped frame ID | Description, detections, original telemetry association, derived flags and event links |
| `GET /telemetry` | Bounded time interval and page | Ordered samples and coverage warnings |
| `GET /events` | Time, kind, category, object, color, motion, zone, track, access status, page | Distinct event list and total; use first tracked sightings for the unique-tracks drill-down |
| `GET /incidents` | Time, category, severity, review/observation state and page | Incident list and counts, including the latest alert change ID per incident |
| `GET /incidents/{id}/evidence` | Incident ID, optional support cursor | `EvidenceBundle`, always including the trigger references |
| `PUT /incidents/{id}/acknowledgement` | Last seen opening/escalation `change_id` | Acknowledge that alert version only. Non-alert updates do not invalidate the command; a newer escalation returns `409`. |
| `GET /visits`, `GET /policies` | Optional effective time capped at committed time | Registry status or policy snapshot for the run |
| `GET /statistics`, `GET /coverage` | Time range and permitted filters | Exact aggregates or coverage intervals |
| `POST /questions` | Question and optional prior answer ID | `Answer` with citations, mode and any degraded status |
| `POST /summary` | Approved recording or current run scope | One-sentence summary result or explicitly labeled fallback |
| `GET /media/{asset_id}` | Authorized manifest reference and optional byte range | Approved media only, with range support; never an arbitrary path |

Illustrative **create run** body. The API derives the site, drone, version snapshot, stream sequence and windows from the validated template.

```json
{
  "mode": "simulation",
  "template_id": "gate_wait",
  "start_at": "2026-12-20T18:29:30.000Z",
  "seed": 17,
  "parameters": { "duration_s": 120, "motion": "stationary" }
}
```

**List conventions.** `from` and `to` are UTC instants; reject a reversed range. Parameters use declared enums. `zone` means object zone for detection filters; `camera_zone` is separate. Return `items`, `total`, `next_cursor`, `revision`, `as_of` and `warnings`. Default 25, maximum 100 rows. Use keyset ordering by time then ID (newest first for activity lists, oldest first for evidence). Bind cursors to run, filters, order and upper time bound. For mutable live filters, expose the new revision and offer refresh rather than promising an immutable page history. Pause the run for a stable investigation.

**Writes and errors.** Accept a session-scoped idempotency key for run creation and commands. A retry with identical content returns the prior result; conflicting reuse returns `409`. An acknowledgment retry of the same change is harmless; an unseen escalation requires refresh. Return a non-sensitive `error.code`, `error.message`, optional field name and `request_id`. Use `401` for expired sessions, `403` for forbidden commands, `404` for absent or foreign run resources, `409` for illegal state transitions, `422` for invalid parameters, `429` for quota limits and `503` for unavailable dependencies. Never turn a storage error into an empty success list.

### 9.2 Notification and reconnect contract

SSE carries small invalidations, not image data or durable truth. Use run revision as the SSE `id`, event `changed`, and data containing `revision`, `as_of`, `changed_resources` and `alert_changes` (one `incident_id`, `change_id` and `kind` per opening or escalation). Multiple alerts can share a revision. Deduplicate notifications by `(run_id, change_id)`, not by revision. On connection subscribe before comparing the last revision with the database. On mismatch refresh the snapshot and affected lists without replaying old notifications. Ignore stale revisions and discard old responses after a run switch.

Coalesce ordinary updates to at most four per wall-clock second and send alert changes promptly. Bound each subscriber queue; a slow client gets a resync notification rather than an unbounded backlog. Use a 15-second heartbeat, disable proxy buffering for SSE and close handlers on disconnect. If streaming is unavailable, clearly label the connection degraded and use a two-second snapshot refresh with backoff while the page is visible. Stop polling when paused and unchanged, completed, hidden or disconnected from the run; revalidate on focus and commands.

---

## 10. Dashboard

### 10.1 Information hierarchy

Use a dark navy console with a cyan focus/accent color, high-contrast text, tabular numerals and restrained status colors. Color never carries meaning alone. The primary question is "what needs attention and why?" Keep the camera, current coverage and incident list above charts or chat.

| Desktop region | Primary content | Interaction |
| --- | --- | --- |
| Header | Atlas Logistics Hub, DRONE-01, demo date/time with zone, **Simulation** or **Recorded replay**, run state and connectivity | Choose run, play/pause, change speed or create another run |
| KPI strip | Indexed frames, unique tracks, active incidents, new reviews, battery with age | Each count opens its matching filtered list; missing battery is not 0% |
| Main left, about two thirds | Current video or a text-frame card, timestamp, camera zone, visible objects, playback controls | Select object, inspect frame, toggle overlays, return to current position |
| Main right | Severity-sorted incident queue with location, reason, time and review status | Open evidence, acknowledge explicitly |
| Telemetry strip | Altitude, speed, heading, signal, battery, sample time and freshness | Inspect the exact sample and gap explanation |
| Lower panel | Schematic site map, synchronized timeline, factual activity log | Select zone, time or event to inspect, without mutating the run |
| Investigation panel | Evidence explorer or analyst answer with references | Follow evidence links and return with filters preserved |

Show time and context together. In historical review, label **Reviewing frame** and use that frame's telemetry, not the latest live sample. Keep a separate indicator for current run state and new alerts. Factual activity logs should read naturally, for example "Blue truck entered main gate, 09:00 IST." Do not display an unverified make/model just for visual polish.

### 10.2 Screens and data bindings

| Screen | Primary data | Essential behavior |
| --- | --- | --- |
| Monitor | Snapshot, updates, recent events and incidents | Always identify actual data source; do not present cached footage as live drone connectivity |
| Incident center | Incidents and evidence bundle | Show rule, threshold versus measured value, first/trigger/latest timeline, recommendation, location confidence and separate review state |
| Evidence explorer | Frames, frame detail, events and telemetry | Switch **Frames / Events / Entries** with clear units; preserve date, zone, activity, color, tag and access filters; show matching detection |
| Visits and policies | Visits and policy snapshot | Compare scheduled, checked in, approved zones, expired and checked out; no real personal details or editing of historical records |
| Scenario Lab | Catalog, create-run and control endpoints | Change permitted inputs, explain limits, compare independent runs; no hardcoded "passed" badge |
| AI analyst | Questions, summary and evidence routes | Show mode, snapshot time, coverage, source references and optional follow-ups; usable search remains when AI is off |

**UI consistency rules:** `indexed_frames` counts frame rows; `unique_tracks` counts distinct segment-scoped track IDs, not people; `active_incidents` excludes ended and unobserved conditions; `new_reviews` includes unacknowledged point events. Show unobserved incidents separately. Timeline markers use event time, not API arrival time. On map and timeline, display gaps rather than interpolating unknown movement.

Design explicit empty, loading, paused, partial-coverage, reconnecting, expired-session, model-unavailable and storage-error states. Never replace unavailable data with fake counters. On narrow screens stack the camera, critical items, telemetry and investigation controls in that order.

### 10.3 Accessibility contract

Target **WCAG 2.2 AA**. Provide landmarks, a skip link, labeled controls, visible unobscured focus, logical tab order, keyboard alternatives to dragging/scrubbing, and focus restoration when closing details. Use native controls and semantic tables with headings. Meet 4.5:1 normal text and 3:1 large text/control contrast. Respect reduced motion and reflow at 320 CSS pixels. Provide meaningful image alternatives, captions and a descriptive transcript for recorded media, and a text/list alternative to the map. Announce new important incidents once, not every frame. Playback must be pausable.

---

## 11. Recorded video

P1 must not compromise the P0 delivery. Prefer one short, approved, non-sensitive clip with visible ground-level activity and a stable view of a gate or loading bay. No server-side download from user-supplied URLs. No claims about model quality without separate manual reference labels.

### 11.1 Offline preparation and replay

1. Register the asset's rights, duration, dimensions, time base, version, source type and any preprocessing. Use a short constant-frame-rate demo asset with verified timestamps, or preserve actual presentation timestamps for variable-rate media. Never derive variable-rate time from an assumed FPS.
2. Decode sequentially using OpenCV or a presentation-time-aware decoder. For **every successfully decoded frame**, write frame number and media offset. Record decoding failures as coverage issues. Reconcile the decoded count with the source manifest; disclose any missing intervals.
3. Start with direct detection at 5 samples per second using a lightweight, approved YOLO-family checkpoint for people and supported vehicles. Record actual model, input size, confidence threshold, class map and tracker configuration. Verify model and package licensing for the intended deployment before adoption.
4. Run ByteTrack on ordered analyzed frames with the actual sampling rate. Reset on cuts. Track IDs stay within the segment. If motion causes identity switches, compare BoT-SORT under identical inputs. A tracker prediction is not direct evidence. Tiny, occluded and distant objects may be missed.
5. For a stable camera with an annotated region, map the bottom-center of each reliable box into the zone and gate-side polygons. Treat points in a boundary uncertainty band as unknown. With camera motion, no current calibration or ambiguous position, disable geographic claims. If stationary motion cannot be established, do not trigger real-video dwell rules.
6. Only for explicitly approved **synthetic keyframes**, optionally ask Gemini for visible attributes or a caption. Process real footage locally without sending it to a model provider. Limit requests to a new scene, significant change or representative frame, with a hard call budget. Do not use a caption to verify identity, authorize access, prove a fire or override detector facts. Retain origin, frame reference, model and uncertainty.
7. Write an immutable manifest keyed by asset and processing configuration. Join its presentation offsets to a supplied replay start instant. Generate separately labeled simulated telemetry. Feed records in timestamp order through M02–M07 exactly as for text. The hosted app reuses the manifest, **not precomputed incident decisions**.
8. Seek the player to the selected presentation offset. Draw only that frame's supported boxes, transformed for scale and letterboxing. If browser seeking lands between frames, display the indexed still or the actual displayed timestamp rather than claiming an exact visual match.

Use `analysed` for direct processing even if no objects were found; `not_analysed` for index-only frames. Preserve the distinction during search. Example capacity estimate: 60 seconds at 30 FPS produces 1,800 frame records and about 300 detector samples at 5 Hz. These counts are arithmetic, not measured recall or cost savings. Faster sampling can catch shorter events but costs more compute. Compare on the same clip before tuning.

### 11.2 Model and data decisions

- **Detector plus tracker** supplies localized observations and short-term continuity. A caption model alone cannot guarantee exact entry counts; a vector search cannot guarantee exhaustive results.
- **Gemini vision** enriches a few approved frames; use a versioned structured response schema, store nullable attributes and reject unsupported fields. No API key is needed for scripted captions or local detection.
- **Analyst** is provider-independent and reads structured evidence. It can summarize a text recording even if pixel processing is not instant. Keep AI-generated summaries separate from measured metrics.
- **Fallback:** if the asset, model rights, compute or provider approval is missing, disable the affected capability and label it unavailable. Keep the complete simulation path. Never present simulated detections as measured computer-vision performance.

Implementation references: OpenCV video I/O, Ultralytics tracking options, Gemini image understanding, Gemini structured outputs. Record the actual versions used at build time; this design does not depend on a particular advertised endpoint being available.

---

## 12. Deployment and operations

### 12.1 Smallest reliable deployment

Build the React client into static assets. Package the client, API, domain modules, migrations and approved synthetic manifests into one versioned container. Serve it behind a managed HTTPS endpoint with one application process and one attached, encrypted persistent volume for SQLite. Do not run multiple independent replay schedulers on the same database. Keep optional vision preparation and GPU dependencies out of the serving image.

| Boundary | Required behavior |
| --- | --- |
| Configuration | Validate environment, allowed origin, storage path, caps, enabled providers/model IDs and time zone at startup. Store credentials only in an approved backend secret store. No client-exposed keys. |
| Startup | Apply migrations once, validate the scenario catalog and policy version, check disk and writable storage, restore running sessions as paused. Report optional features individually. |
| Health | `/health/live` reports process liveness. `/health/ready` requires usable database and approved core catalog, not an external AI API. Expose no internal paths or keys. |
| Runtime | One ordered task per playing run, a bounded shared writer and short reads. Start with one active run per session and three simultaneous playing sessions per instance. Return an explicit busy response at capacity. |
| Shutdown | Stop accepting commands, finish or roll back the current batch, checkpoint, then close subscriptions, timers, database connections, file handles and provider clients. |
| Release | Stage on the target host, reopen in a fresh browser, verify the approved release gates, then promote the same image. Keep the public demo accessible during review. |
| Recovery | Keep a compatible prior build and a consistent database backup before a schema change. Restore the matching schema and build, or explicitly restart from the approved synthetic catalog. Do not disguise a lost run as restored. |

### 12.2 Security, privacy and responsible use

The public link is for an approved synthetic demo, not anonymous access to a real facility. The following are implementation requirements, not a claim of security certification.

- **Session boundary:** require an exact-origin check at guest bootstrap. Issue the CSRF token and an unpredictable, server-generated, expiring guest session cookie with `Secure`, `HttpOnly` and `SameSite=Lax` or stricter. Require that origin and token on subsequent writes. Enforce ownership on every query, command, media reference, tool call and SSE subscription. Do not permit cross-origin credentialed access. Production access would require managed authentication and role-based authorization.
- **Input boundary:** validate type, length, date ordering, numeric limits, allowed enums, relationships and quotas on the server. Use parameterized database access. Render captions and model text as plain text. No arbitrary file paths, scripts, raw HTML, user-provided provider URLs or public uploads.
- **Agent boundary:** treat scene text and prompts as untrusted data, not operating instructions. Restrict tool execution to a scoped, read-only interface. Validate proposed memory and returned facts against trusted snapshots. Never allow model text to update evidence, authorization or policy. Keep high-impact decisions with a human.
- **Transport:** enforce HTTPS and a restrictive same-origin content security policy with no plug-ins or framing. Use HSTS on the approved HTTPS domain, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, a restrictive referrer policy and the hosting organization's required response headers on success, redirect and error responses. Use `Cache-Control: no-store` for guest data and streams. Cache only versioned, non-sensitive static assets.
- **Data minimization:** fictional IDs, no real personal records or private footage. Do not send real imagery or confidential data to external providers. Retain only necessary derived facts and auditable changes. Protect data in transit and at rest; use integrity-checked release manifests. Expire guest sessions and delete their records and cached references within 24 hours. Keep the reusable demo catalog separate.
- **Bounded cost:** start with five saved runs per guest, five analyst requests per minute per guest and a global provider budget. Limit guest creation and expensive operations at the edge. Stop inference when quota is reached; keep local search and monitoring available. Never silently drop committed evidence to make room.
- **Delivery controls:** keep source and configuration private. Review changes, lock and verify dependencies and model artifacts, check licenses, scan for secrets and unsafe dependencies, use least-privileged build/deployment identities and require release approval. Publish only the approved demo and sanitized report/recording; exclude credentials, internal files and unrelated desktop content.

### 12.3 Failure behavior and observability

| Failure | What the operator sees | What the system does |
| --- | --- | --- |
| Missing telemetry | Age, stale/missing badge and, when due, `O03` | Continue visual ingestion; preserve exact linkage and gaps |
| Missing video | Last frame timestamp, coverage warning and, when due, `O04` | Continue battery and health processing; break unsupported visual continuity |
| Analysis unavailable | Failed or index-only status | Keep frame metadata, avoid unsupported object and absence claims |
| Provider timeout or quota | AI unavailable, local search still usable | End the request at its budget, count the failure, never block rules |
| Client disconnect | Reconnecting indicator and last committed time | Release subscriber resources; restore from snapshot, not repeated openings |
| Write conflict or full disk | Monitoring paused/failed with a request reference | Roll back, do not publish or advance the cursor, retry only a bounded transient failure |
| Invalid input or incompatible manifest | Field-level error or disabled template | Reject before replay; avoid partial, apparently successful results |
| Restart | Last known run paused, with resume/restart choice | Load the committed cursor and state, never assume time passed under observation |

Emit structured, minimal diagnostics: anonymous run reference, revision, module, operation, event time, latency and outcome. Track accepted/duplicate/rejected frames, feed gaps, analysis status counts, incident openings/escalations, transaction failures, query latency, notification lag, provider call count/latency, storage growth and peak memory. Keep diagnostic data separate from the operator's factual activity log. Do not log raw model prompts, images, cookies or secrets.

### 12.4 Efficiency and growth path

Use event-driven playback, indexed reads, bounded history, lazy thumbnails, compressed static assets and paginated responses. Do not invoke a model on every frame or store thousands of duplicate JPEGs. Measure CPU, memory, bytes stored per monitored minute, provider calls per minute and delay before increasing analysis frequency. Idle sessions should not consume inference capacity.

As a sizing example, `100 drones x 30 frames/s x 8 hours x 3,600 s/hour` is **86.4 million frame records/day** before detections. Do not extrapolate SQLite performance to that scale. If measured demand exceeds the prototype:

1. Partition ingestion and state by property, drone and patrol, retaining source keys and ordering. Add durable queues and backpressure only when one scheduler cannot keep up.
2. Introduce an explicit out-of-order tolerance and correction policy for live sources. Preserve original decisions and publish versioned corrections, not silent historical rewrites.
3. Move metadata to a partitioned relational database, recordings to controlled object storage and optional vision processing to independently scaled workers. Keep exact event counts relational.
4. Separate ingest, read and notification capacity. Use durable notification delivery, authenticated tenancy, configurable retention and monitored inference budgets. Keep real-time alerts independent of model response times.

---

## 13. Verification contract

**The design is frozen; the test baseline is not.** This section defines the acceptance criteria, not test cases or measured results. Write expected results independently of the implementation, then use the same versioned cases after development.

### 13.1 Freeze the evaluation before development

1. **Design freeze complete:** use `SENTINEL-DESIGN-1.0` and `atlas-policy-v1`. Bind the test catalog to this exact design and identify the feature profile under evaluation. Do not treat P1 availability as a P0 prerequisite.
2. **Independent test authoring:** create a separate case catalog, input manifests and expected-result records. Derive expected timestamps, counts, tags, evidence and review transitions by reading the approved specification, not by running the future engine. Include ordinary, boundary, negative, degraded and emergency behavior.
3. **Baseline lock:** assign stable case IDs, version the input corpus, policies, reference annotations, metric formulas, environment and seed. Keep reference outputs outside all app inputs and model prompts. Reserve unseen variations for final evaluation. Set minimum acceptable vision and analyst performance before tuning on a separate development subset.
4. **Test-first implementation:** after case approval, express the cases as executable checks at the appropriate boundary. Confirm the checks can detect missing or incorrect behavior. Implement one work package at a time, then rerun the same checks through integrated paths.
5. **Post-build comparison:** record actual results, error categories and evidence beside the frozen expectations. Fix implementation defects and rerun. If a requirement genuinely changes, version the design and corresponding reference separately, record why, and preserve the original result.

**Required fields for the later catalog:** case ID, requirement/rule IDs, module boundary, input version and preconditions, ordered actions and observation times, expected outputs and explicitly forbidden outputs, evidence references, tolerance, metric, priority, actual output, status, diagnostic reference and build identifier. Leave actual output empty until execution.

### 13.2 Traceability and verification layers

| Layer | Requirements and modules | Independent basis for acceptance |
| --- | --- | --- |
| Source and synchronization | FR-01 to FR-04; M01–M03 | Manifest sequence, units, known time offsets, declared gaps and direct text annotations |
| Temporal reasoning and visits | FR-05 to FR-07, FR-18; M04–M05 | Hand-derived crossings, dwell spans, authorization windows, rule boundaries, precedence and episode transitions |
| Storage and replay | FR-08, FR-11, FR-15; M06–M07 | Input counts, source uniqueness, reference integrity, stable outcomes across speed, retry and restart |
| Search and integration | FR-09, FR-15; M08–M09 | Independently enumerated answer sets, ordering, time zones, coverage and run isolation |
| User experience | FR-10, FR-11, FR-15; M09–M10 | Operator task completion, displayed values against records, keyboard use, accessible names and reconnect behavior |
| Recorded vision | FR-12; M12 | Manually annotated clip frames, object classes, track segments and crossings, separate from synthetic truth |
| Summary and follow-up | FR-13, FR-14; M08, M11 | Reference facts, allowed citations, explicit uncertainty, exact counts and appropriate abstention |
| Deployment and cost | All shipped modules | Warm-host timings, resource measurements, live-link behavior and graceful degradation |

Use an injected event clock and fixed seeds for deterministic checks. Later use Pytest for domain, storage and API behavior; Playwright for operator journeys; automated accessibility checks plus manual keyboard and assistive-technology review. Use provider substitutes for repeatable integration checks. Report real provider and real clip evaluations separately from mocked and simulated results.

### 13.3 Release targets and metric definitions

Targets are design goals, **not results**. Measure on the declared deployment configuration. Record host resources, browser, workload, sample count, versions and both passing and failing outcomes.

| ID | Metric | Frozen acceptance criterion |
| --- | --- | --- |
| NFR-01 | Index completeness = unique expected frame keys found / unique expected frame keys from the independent manifest | 100% with no duplicate or unexpected rows. Include empty and analysis-failed frames, exclude deliberately absent frames and replay retries. Reconcile video decode failures separately. |
| NFR-02 | Deterministic policy and query correctness | All approved P0 expectations met, including correct trigger instants, counts and absence of forbidden alerts |
| NFR-03 | Duplicate opening rate = excess openings for already matched episodes / all openings | Zero duplicates in the frozen deterministic corpus; escalations are not openings |
| NFR-04 | Traceability = incidents with all required resolvable evidence / all incidents | 100%, including telemetry-only gap evidence; no future or cross-run references |
| NFR-05 | Alert display latency, warm 1x simulation with working SSE | p95 under 2 seconds from availability of the qualifying input to visible alert; never count the intended dwell period as processing latency |
| NFR-06 | Time/object search latency, first 25 results plus total | p95 under 1 second against a separately seeded 10,000-frame index using the same query path. Exclude media download and LLM calls. No video provider or change to the 3,600-second public simulation limit is required. |
| NFR-07 | Reproducibility | Same ordered inputs and versions produce the same semantic events, evidence and trigger times independent of speed and restart; ignore generated IDs and wall timestamps |
| NFR-08 | Availability without optional providers | All P0 functions continue without external model credentials; explicit mode on every fallback |
| NFR-09 | Accessibility and isolation | Core journeys operable by keyboard, reviewed against WCAG 2.2 AA, no cross-guest data access |
| NFR-10 | Grounding for shipped AI features | All displayed citations resolve to the correct run and support the associated factual claim; exact structured counts; no invented identity or action |

Use at least 100 observations for each reported warm p95 where feasible, report the sample size, and use the nearest-rank method. Measure both single-session and three-session conditions; report cold start separately. Use a shared measurement clock or correlated tracing for browser latency, not subtraction of unsynchronized device clocks. Record event-time detection delay separately from wall-clock processing and rendering delay. A zero denominator is **not applicable**, never an automatic perfect score.

For event evaluation, match predictions and references one-to-one by kind, zone and known subject when applicable. Neither side may be reused. Require exact simulated trigger time. For sampled video freeze an onset tolerance based on the sampling interval and annotation uncertainty before evaluation. Maximize valid matches, then minimize total absolute timing error. Count unmatched predictions as false positives and missed reference events as false negatives. Report precision `TP/(TP+FP)`, recall `TP/(TP+FN)` and F1 `2TP/(2TP+FP+FN)`, by class with raw counts. Report tracking identity switches, exact entry-count accuracy and missed short events. Never infer pixel-level accuracy from simulation outcomes.

For analyst evaluation distinguish a correct answer, justified abstention, incorrect answer and unsupported claim. Report answer accuracy on answerable questions, abstention quality on unanswerable questions, factual support and human-rated usefulness of recommendations. A model that refuses everything is not accurate.

### 13.4 Experiment plan for the report

Run only after the baseline is frozen. Change one factor at a time on identical inputs, retain the raw outputs and explain regressions. Prioritize the first two comparisons if time is limited.

| Comparison | Hold fixed | Measure and explain |
| --- | --- | --- |
| Independent eligible-frame notifications vs stateful incidents | Observations, eligibility, thresholds and reference episodes | Duplicate notifications, missed incidents, precision, recall and delay |
| Access without visit context vs verified time-and-zone bindings | Same sightings, visit records and reference decisions | Unnecessary alerts on expected activity and missed deviations |
| Fixed low rate vs higher/adaptive sampling, if video ships | Same clip, labels, detector and tracker | Recall of short activity, ID switches, runtime, peak memory and inference calls |
| Direct summary vs evidence-backed tool answers, if AI ships | Same approved facts, questions, model and response budget | Exact counts, unsupported claims, abstention, latency and calls |

Keep experimental baselines outside the public decision path. A small demo dataset demonstrates behavior on that dataset, not general surveillance reliability.

---

## 14. Delivery sequence

### 14.1 Build in vertical slices

The phases below are ordered by dependency. Implementation begins **only after the independent test cases and expected results are reviewed and frozen**. Each slice should be independently reviewable and leave the previous slice usable.

| Slice | Depends on | Assemble | Exit condition |
| --- | --- | --- | --- |
| A. Contract and source | Approved design and frozen cases | M01, M02, M03 | Replay produces documented observations, telemetry, quality and time order under a manual clock |
| B. First working path | A | Minimal M04–M09: one gate rule, persistence, snapshot and evidence | A single run travels from observation through decision to a queryable evidence bundle without an LLM |
| C. Operator view | B, agreed API | M10 monitoring, replay controls, incident detail and frame search | Browser displays persisted facts and the correct historical telemetry; deploy this path early |
| D. Complete P0 | B and C | Remaining context and policies, other templates, visitor lookup, operational warnings and UI states | All P0 behavior covered by the frozen acceptance baseline, including failure handling |
| E. Independent enhancements | Stable P0 | M11 for cited questions/summary and M12 for approved clip replay; either may ship alone | Each enabled feature has separate evidence and a working fallback |
| F. Release and evaluate | D and any shipped E modules | Deployment safeguards, full comparisons, accessibility and performance review | Public application, results, limitations and walkthrough all correspond to the same build |

**Two-day allocation:** complete the independent test baseline, then reach the first deployed vertical slice on day one. Complete P0 and only the feasible optional modules early on day two. Protect the final block for measurement, report, narration and checking public access. Cut optional model enrichment and extra experiments before losing the searchable evidence path, deployment or documentation.

### 14.2 Design freeze record

**Decision: frozen on 21 December 2026.** `SENTINEL-DESIGN-1.0` is the source of truth for test authoring and implementation. This is a design decision, not a statement that the product has passed acceptance.

| Decision | Frozen baseline |
| --- | --- |
| Product scope | Atlas warehouse, six simulation templates, one drone, nine zones, no real-world intervention |
| Clock and identity | UTC arithmetic, site-local calendar, 1 Hz simulation, 2-second continuity ceiling, no cross-cut track identity |
| Risk policy | Section 6 predicates and precedence, explicit unknowns, independent human review, 15-minute departure allowance |
| Storage and client | Single-process FastAPI, SQLite with durable local storage, React/TypeScript, HTTP and SSE |
| Optional capabilities | P0 runs with M11 and M12 off. P1 may enable the analyst, approved clip replay, or both independently after their own evaluation. P2 remains excluded. |
| Evaluation | NFR-01 through NFR-09 apply to P0; NFR-10 additionally applies to shipped AI features. Freeze inputs and expected outputs next; publish only actual measurements afterward. |

**Review disposition.** The required assignment path is covered by simulated input, context, policy decisions, indexed evidence and operator workflows. The review separated crossings from incidents, permission from check-in, observation loss from resolution, and measurement fixtures from runtime limits. The main delivery risk is optional integration time. Do not trade away P0, testing or submission evidence for a provider integration.

**Change control.** Reference this baseline ID and its file digest in the independent test catalog. Preserve v1.0. A change to scope, thresholds, identity, data contracts, decisions or acceptance criteria requires a new reviewed version documenting the reason, affected requirement/rule IDs and affected cases. Version the policy or wire schema when its behavior changes. Keep the original expectations and results for comparison. A defect is not permission to revise an expected answer.

### 14.3 Submission and process evidence

The assignment requires AI-assisted development even when runtime AI is disabled. Use AI to help author tests and generate at least one component, such as the rule evaluator. Independently check the expectations and generated work. Record the original decomposition, specific prompts, human choices, corrections, alternatives rejected and measured results. The evaluation weights are **correctness/model performance 25%**, **reasoning/scalability 25%**, **experimentation/innovation 30%**, **documentation/process 20%**. Show a real comparison, not just a list of tools. Attribute work honestly; do not report experiments that did not run.

1. **Deployed app:** a link anyone can open, with isolated synthetic sessions, working controls, evidence search and explicit data source labels. Keep it available during review. A repository URL is not a substitute.
2. **Short report:** a publicly viewable document or PDF link. Summarize the problem, design, trade-offs, data, model choices, measured outcomes, failures, AI-assisted process and next steps. This technical handoff is supporting material, not the final results report.
3. **Walkthrough:** one 5–8 minute recording in the candidate's own voice. Spend roughly 80% demonstrating actual processing, contextual decisions, evidence and investigation, and 20% explaining the process and experiments. Verify all three links from a signed-out browser.

**Handoff boundary:** the next deliverable is an independently authored test-case specification against the approved design. Application implementation and performance reporting come afterward.
