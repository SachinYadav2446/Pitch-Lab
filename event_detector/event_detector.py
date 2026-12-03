import math


class TacticalEventDetector:
    """
    Detects discrete football match events from frame-level player, ball, and speed telemetry:
    - PASS: Ball possession transfers between teammates
    - TURNOVER: Ball possession changes to the opposing team
    - SPRINT: Player velocity exceeds high-intensity sprint threshold (km/h)
    """

    def __init__(self, sprint_threshold_kmh=22.0, sprint_cooldown_sec=2.0):
        self.sprint_threshold_kmh = sprint_threshold_kmh
        self.sprint_cooldown_sec = sprint_cooldown_sec

    def detect_events(self, telemetry_frames: list) -> dict:
        events = []

        last_owner_id = None
        last_owner_team = None
        last_owner_pos = None
        last_owner_time = 0.0
        hold_count = 0

        last_sprint_time = {}

        for frame_data in telemetry_frames:
            t = frame_data.get("time", 0.0)
            f_idx = frame_data.get("frame", 0)
            players = frame_data.get("players", [])

            # 1. Check ball owner in this frame
            owner = next((p for p in players if p.get("has_ball")), None)
            if owner is not None:
                curr_id = owner["id"]
                curr_team = owner["team"]
                curr_pos = (owner.get("pitch_x", 50.0), owner.get("pitch_y", 34.0))

                if last_owner_id is None:
                    last_owner_id = curr_id
                    last_owner_team = curr_team
                    last_owner_pos = curr_pos
                    last_owner_time = t
                    hold_count = 1
                elif curr_id == last_owner_id:
                    hold_count += 1
                    last_owner_pos = curr_pos
                    last_owner_time = t
                else:
                    # Ownership changed!
                    dist_m = math.hypot(curr_pos[0] - last_owner_pos[0], curr_pos[1] - last_owner_pos[1])
                    if curr_team == last_owner_team and hold_count >= 1:
                        events.append({
                            "id": f"evt_{len(events)+1}",
                            "type": "PASS",
                            "time": round(t, 2),
                            "frame": f_idx,
                            "team": curr_team,
                            "from_player": last_owner_id,
                            "to_player": curr_id,
                            "from_pos": [round(last_owner_pos[0], 1), round(last_owner_pos[1], 1)],
                            "to_pos": [round(curr_pos[0], 1), round(curr_pos[1], 1)],
                            "distance_m": round(dist_m, 1),
                            "label": f"#{last_owner_id} -> #{curr_id} ({round(dist_m, 1)}m)"
                        })
                    elif curr_team != last_owner_team:
                        events.append({
                            "id": f"evt_{len(events)+1}",
                            "type": "TURNOVER",
                            "time": round(t, 2),
                            "frame": f_idx,
                            "team": curr_team,
                            "from_player": last_owner_id,
                            "to_player": curr_id,
                            "from_pos": [round(last_owner_pos[0], 1), round(last_owner_pos[1], 1)],
                            "to_pos": [round(curr_pos[0], 1), round(curr_pos[1], 1)],
                            "distance_m": round(dist_m, 1),
                            "label": f"#{curr_id} won ball from #{last_owner_id}"
                        })

                    last_owner_id = curr_id
                    last_owner_team = curr_team
                    last_owner_pos = curr_pos
                    last_owner_time = t
                    hold_count = 1

            # 2. Check high-intensity sprints
            for p in players:
                pid = p["id"]
                spd = p.get("speed_kmh", 0.0)
                if spd >= self.sprint_threshold_kmh:
                    prev_t = last_sprint_time.get(pid, -999.0)
                    if (t - prev_t) >= self.sprint_cooldown_sec:
                        last_sprint_time[pid] = t
                        events.append({
                            "id": f"evt_{len(events)+1}",
                            "type": "SPRINT",
                            "time": round(t, 2),
                            "frame": f_idx,
                            "team": p["team"],
                            "player_id": pid,
                            "speed_kmh": round(spd, 1),
                            "to_pos": [round(p.get("pitch_x", 50.0), 1), round(p.get("pitch_y", 34.0), 1)],
                            "label": f"#{pid} sprint {round(spd, 1)} km/h"
                        })

        events.sort(key=lambda e: e["time"])

        summary = {
            "total_events": len(events),
            "passes": sum(1 for e in events if e["type"] == "PASS"),
            "alpha_passes": sum(1 for e in events if e["type"] == "PASS" and e["team"] == "alpha"),
            "beta_passes": sum(1 for e in events if e["type"] == "PASS" and e["team"] == "beta"),
            "turnovers": sum(1 for e in events if e["type"] == "TURNOVER"),
            "sprints": sum(1 for e in events if e["type"] == "SPRINT"),
        }

        return {
            "events": events,
            "summary": summary
        }
