export interface ZoneInfo {
  zone_id: string;
  name: string;
  normal_use: string;
  baseline_policy: string;
  restricted: boolean;
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface PolicyRule {
  rule_id: string;
  family: string;
  title: string;
  condition: string;
  category: string;
  severity: "low" | "medium" | "high" | "critical";
  recommendation_code: string;
  recommendation: string;
  threshold_value: number | null;
  threshold_unit: string | null;
}

export interface TemplateParam {
  name: string;
  label: string;
  type: "date" | "int" | "select" | "bool";
  min?: number;
  max?: number;
  options?: string[];
  default: string | number | boolean;
}

export interface ScenarioTemplate {
  template_id: string;
  name: string;
  summary: string;
  default_start_at: string;
  mode?: "simulation" | "recorded";
  parameters: TemplateParam[];
}

export interface Catalog {
  schema_version: number;
  site: { site_id: string; name: string; drone_id: string; timezone: string };
  policy_version: string;
  zones: ZoneInfo[];
  policies: PolicyRule[];
  templates: ScenarioTemplate[];
  features: {
    analyst_mode: string;
    analyst_provider?: string;
    analyst_model?: string;
    recorded_video: boolean;
  };
}

export interface Detection {
  detection_id: string;
  track_id: string | null;
  subject_ref?: string | null;
  source_phrase: string;
  object_type: string;
  color: string | null;
  motion: string;
  object_zone: string | null;
  gate_side: string;
  feature: string | null;
  access_status: string | null;
  visit_id?: string | null;
  access_reason?: string | null;
  bbox?: number[] | null;
  score?: number | null;
}

export interface TelemetryData {
  telemetry_id: string | null;
  at?: string | null;
  at_local?: string | null;
  quality: "valid" | "stale" | "missing";
  age_ms: number | null;
  battery_pct?: number;
  altitude_m?: number;
  speed_mps?: number;
  heading_deg?: number;
  signal_pct?: number;
  flight_state?: string;
}

export interface FrameSummary {
  frame_id: string;
  segment_id: string;
  frame_no: number;
  at: string;
  at_local: string;
  camera_zone: string | null;
  camera_zone_name?: string | null;
  description: string;
  analysis_status: string;
  telemetry_id: string | null;
  telemetry_quality: "valid" | "stale" | "missing";
  telemetry_age_ms: number | null;
  media_ref?: string | null;
  media_offset_ms?: number | null;
  detection_count?: number;
  detections: Detection[];
  tags?: string[];
}

export interface FrameDetail extends FrameSummary {
  patrol_id: string;
  covered_features: string[];
  telemetry: TelemetryData;
  flags: Record<string, string>;
  linked_events: { event_id: string; kind: string; role: string; summary: string; at_local: string }[];
}

export interface SegmentInfo {
  segment_id: string;
  patrol_id: string;
  label: string;
  start_at: string;
  end_at: string;
  start_local: string;
  end_local: string;
}

export interface RunSnapshot {
  run_id: string;
  site_id: string;
  drone_id: string;
  mode: string;
  template_id: string;
  demo_date: string;
  local_date: string;
  policy_version: string;
  parameters: Record<string, unknown>;
  status: "ready" | "running" | "paused" | "completed" | "failed";
  speed: 1 | 10 | 30;
  revision: number;
  cursor: number;
  total_batches: number;
  committed_at: string | null;
  committed_at_local: string | null;
  active_segment_id: string | null;
  counts: {
    indexed_frames: number;
    unique_tracks: number;
    total_events: number;
    total_entries: number;
    active_incidents: number;
    unobserved_incidents: number;
    new_reviews: number;
    open_gaps: number;
  };
  latest_frame: FrameSummary | null;
  latest_telemetry: TelemetryData | null;
  segments: SegmentInfo[];
}

export interface RunListItem {
  run_id: string;
  template_id: string;
  mode: string;
  demo_date: string;
  status: string;
  speed: number;
  cursor: number;
  total_batches: number;
  revision: number;
  parameters: Record<string, unknown>;
}

export interface IncidentItem {
  incident_id: string;
  event_id: string;
  rule_id: string;
  family: string;
  category: string;
  zone: string | null;
  zone_name: string | null;
  track_id: string | null;
  subject_ref: string | null;
  started_at_local: string;
  first_triggered_at_local: string;
  last_supported_at_local: string;
  ended_at_local: string | null;
  current_severity: "low" | "medium" | "high" | "critical";
  peak_severity: "low" | "medium" | "high" | "critical";
  observation_state: "active" | "ended" | "unobserved";
  review_state: "new" | "acknowledged";
  latest_change_id: string;
  latest_alert_change_id: string;
  title: string;
  reason: string;
  recommendation: string;
  measured_value: number | null;
  threshold_value: number | null;
  unit: string | null;
}

export interface IncidentBundle {
  incident: IncidentItem & { policy_version: string; rule_condition: string };
  evidence: {
    role: string;
    target_type: string;
    target_id: string;
    detection_id: string | null;
    at: string;
    at_local: string;
    detail: Record<string, unknown>;
  }[];
  changes: {
    change_id: string;
    revision: number;
    change_kind: string;
    severity: string;
    reason: string;
    actor: string;
    at_local: string;
  }[];
}

export interface EventItem {
  event_id: string;
  kind: string;
  zone: string | null;
  track_id: string | null;
  subject_ref: string | null;
  object_type: string | null;
  color: string | null;
  access_status: string | null;
  triggered_at_local: string;
  summary: string;
  tags: string[];
  frame_ids: string[];
}

export interface VisitItem {
  visit_id: string;
  purpose: string;
  subject_kind: string;
  default_subject_ref: string;
  start_local: string;
  end_local: string;
  grace_end_local: string;
  approved_zones: string[];
  status: string;
  facts: { fact_id: string; kind: string; subject_ref: string | null; at_local: string }[];
}

export interface CoverageInfo {
  scheduled_segments: { segment_id: string; patrol_id: string; label: string; start_local: string; end_local: string }[];
  gaps: { gap_id: string; segment_id: string; feed: string; cause: string; start_local: string; end_local: string | null; open: boolean }[];
  telemetry_samples: number;
  indexed_frames: number;
  frames_with_stale_telemetry: number;
  frames_with_missing_telemetry: number;
}

export interface Citation {
  type: "frame" | "incident";
  id: string;
  label: string;
  image_url?: string;
}

export interface AnalystAnswer {
  answer_id: string;
  question?: string;
  mode: "ai" | "template" | "unavailable";
  as_of: string | null;
  answer?: string;
  summary?: string;
  is_partial?: boolean;
  citations: Citation[];
  frames?: { frame_id: string; at_local: string; image_url: string }[];
  coverage_note: string;
  limitations: string;
  can_followup?: boolean;
  blocked?: boolean;
}

export interface NotificationItem {
  id: number;
  incident_id: string;
  change_id: string;
  channel: "dashboard_toast" | "simulated_email" | "simulated_sms" | string;
  severity: string;
  title: string;
  message: string;
  read_flag: number;
}

export interface ReportDay {
  date: string;
  frame_count: number;
  event_count: number;
  entry_count: number;
  incident_count: number;
  gap_count: number;
  vehicles_seen: { description: string; frame_id: string; attributes: Record<string, string> }[];
  usual_events: { event_id: string; kind: string; at_local: string; summary: string }[];
  unusual_incidents: {
    incident_id: string;
    rule_id: string;
    category: string;
    severity: string;
    title: string;
    reason: string;
    recommendation: string;
    zone_name: string;
    at_local: string;
    frame_ids: string[];
  }[];
}

export interface RunReport {
  scope: "day" | "week";
  date_filter: string | null;
  total_days: number;
  total_frames: number;
  total_entries: number;
  total_incidents: number;
  total_gaps: number;
  days: ReportDay[];
}
