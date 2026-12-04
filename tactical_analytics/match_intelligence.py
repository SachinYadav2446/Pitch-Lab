import math
import numpy as np


# Standard 8x12 Expected Threat (xT) surface (rows=Y [0..68m], cols=X [0..105m])
# Symmetric base grid from Karun Singh's xT model (attacking left -> right)
XT_GRID = np.array([
    [0.006, 0.007, 0.009, 0.011, 0.014, 0.018, 0.024, 0.031, 0.042, 0.056, 0.072, 0.088],
    [0.007, 0.008, 0.010, 0.013, 0.017, 0.022, 0.030, 0.041, 0.058, 0.082, 0.115, 0.145],
    [0.008, 0.010, 0.012, 0.016, 0.021, 0.028, 0.039, 0.055, 0.082, 0.128, 0.210, 0.290],
    [0.009, 0.011, 0.013, 0.017, 0.023, 0.032, 0.045, 0.066, 0.105, 0.175, 0.310, 0.460],
    [0.009, 0.011, 0.013, 0.017, 0.023, 0.032, 0.045, 0.066, 0.105, 0.175, 0.310, 0.460],
    [0.008, 0.010, 0.012, 0.016, 0.021, 0.028, 0.039, 0.055, 0.082, 0.128, 0.210, 0.290],
    [0.007, 0.008, 0.010, 0.013, 0.017, 0.022, 0.030, 0.041, 0.058, 0.082, 0.115, 0.145],
    [0.006, 0.007, 0.009, 0.011, 0.014, 0.018, 0.024, 0.031, 0.042, 0.056, 0.072, 0.088],
], dtype=np.float32)


class MatchIntelligenceAnalyzer:
    """
    Computes advanced tactical & physical analytics from frame-level telemetry & events:
    1. Defensive Line Height, Team Width & Compactness
    2. Pressing Intensity (3-nearest defenders to ball) & High-Press Alert
    3. Expected Threat (xT) 12x8 Grid & Progressive Passes
    4. FIFA Physical Workload Zones (Walk / Jog / High-Speed Run / Sprint)
    5. Pass Accuracy & Possession Chains
    """

    def _get_xt(self, pitch_x: float, pitch_y: float, team: str) -> float:
        # Team Alpha attacks left->right (0->105m), Team Beta attacks right->left (105->0m)
        x_norm = pitch_x / 105.0 if team == "alpha" else (105.0 - pitch_x) / 105.0
        y_norm = pitch_y / 68.0
        col = int(np.clip(x_norm * 12, 0, 11))
        row = int(np.clip(y_norm * 8, 0, 7))
        return float(XT_GRID[row, col])

    def analyze(self, telemetry_frames: list, events: list) -> dict:
        alpha_widths, beta_widths = [], []
        alpha_lines, beta_lines = [], []
        press_dists = []
        high_press_count = 0

        # FIFA workload zone counters
        zones = {"walk": 0, "jog": 0, "run": 0, "sprint": 0}
        total_player_samples = 0

        for frame_data in telemetry_frames:
            players = frame_data.get("players", [])
            ball = frame_data.get("ball")

            alphas = [p for p in players if p.get("team") == "alpha"]
            betas = [p for p in players if p.get("team") == "beta"]

            # 1. Line Height & Team Width
            a_width = round(max(p["pitch_y"] for p in alphas) - min(p["pitch_y"] for p in alphas), 1) if len(alphas) > 1 else 0.0
            b_width = round(max(p["pitch_y"] for p in betas) - min(p["pitch_y"] for p in betas), 1) if len(betas) > 1 else 0.0

            a_xs_sorted = sorted(p["pitch_x"] for p in alphas)
            b_xs_sorted = sorted((105.0 - p["pitch_x"]) for p in betas)
            a_line = round(float(np.mean(a_xs_sorted[:min(4, len(a_xs_sorted))])), 1) if a_xs_sorted else 0.0
            b_line = round(float(np.mean(b_xs_sorted[:min(4, len(b_xs_sorted))])), 1) if b_xs_sorted else 0.0

            if a_width > 0:
                alpha_widths.append(a_width)
            if b_width > 0:
                beta_widths.append(b_width)
            if a_line > 0:
                alpha_lines.append(a_line)
            if b_line > 0:
                beta_lines.append(b_line)

            # 2. Pressing Intensity (avg distance of 3 closest defenders to ball/carrier)
            owner = next((p for p in players if p.get("has_ball")), None)
            ref_pt = None
            defending_team = None
            if owner is not None:
                ref_pt = (owner["pitch_x"], owner["pitch_y"])
                defending_team = "beta" if owner["team"] == "alpha" else "alpha"
            elif ball is not None:
                ref_pt = (ball["pitch_x"], ball["pitch_y"])

            press_dist = None
            is_high_press = False
            if ref_pt is not None:
                candidates = [p for p in players if (defending_team is None or p["team"] == defending_team)]
                if len(candidates) >= 3:
                    dists = sorted(math.hypot(p["pitch_x"] - ref_pt[0], p["pitch_y"] - ref_pt[1]) for p in candidates)
                    press_dist = round(float(np.mean(dists[:3])), 1)
                    press_dists.append(press_dist)
                    if press_dist <= 5.5:
                        is_high_press = True
                        high_press_count += 1

            # Attach live frame tactical snapshot
            frame_data["tactical"] = {
                "alpha_width_m": a_width,
                "beta_width_m": b_width,
                "alpha_line_m": a_line,
                "beta_line_m": b_line,
                "pressing_dist_m": press_dist,
                "is_high_press": is_high_press
            }

            # 4. FIFA Workload Zones
            for p in players:
                spd = p.get("speed_kmh", 0.0)
                total_player_samples += 1
                if spd < 7.0:
                    zones["walk"] += 1
                elif spd < 15.0:
                    zones["jog"] += 1
                elif spd < 21.0:
                    zones["run"] += 1
                else:
                    zones["sprint"] += 1

        # 3. Expected Threat (xT) & Progressive Passes
        alpha_xt, beta_xt = 0.0, 0.0
        alpha_prog, beta_prog = 0, 0
        for evt in events:
            if evt.get("type") == "PASS" and evt.get("from_pos") and evt.get("to_pos"):
                team = evt["team"]
                fx, fy = evt["from_pos"]
                tx, ty = evt["to_pos"]
                delta_xt = max(0.0, self._get_xt(tx, ty, team) - self._get_xt(fx, fy, team))
                forward_gain = (tx - fx) if team == "alpha" else (fx - tx)
                if team == "alpha":
                    alpha_xt += delta_xt
                    if forward_gain >= 5.0:
                        alpha_prog += 1
                else:
                    beta_xt += delta_xt
                    if forward_gain >= 5.0:
                        beta_prog += 1

        # 5. Pass Accuracy & Possession Chains
        alpha_passes = sum(1 for e in events if e.get("type") == "PASS" and e.get("team") == "alpha")
        beta_passes = sum(1 for e in events if e.get("type") == "PASS" and e.get("team") == "beta")
        # Turnovers won by beta = passes/possession lost by alpha
        alpha_lost = sum(1 for e in events if e.get("type") == "TURNOVER" and e.get("team") == "beta")
        beta_lost = sum(1 for e in events if e.get("type") == "TURNOVER" and e.get("team") == "alpha")

        alpha_acc = round((alpha_passes / max(alpha_passes + alpha_lost, 1)) * 100.0, 1) if (alpha_passes + alpha_lost) > 0 else 100.0
        beta_acc = round((beta_passes / max(beta_passes + beta_lost, 1)) * 100.0, 1) if (beta_passes + beta_lost) > 0 else 100.0

        chains = []
        curr_chain = 0
        for evt in events:
            if evt.get("type") == "PASS":
                curr_chain += 1
            elif evt.get("type") == "TURNOVER":
                if curr_chain > 0:
                    chains.append(curr_chain)
                curr_chain = 0
        if curr_chain > 0:
            chains.append(curr_chain)

        total_samples = max(total_player_samples, 1)
        workload_pct = {k: round((v / total_samples) * 100.0, 1) for k, v in zones.items()}

        return {
            "alpha_avg_width_m": round(float(np.mean(alpha_widths)), 1) if alpha_widths else 0.0,
            "beta_avg_width_m": round(float(np.mean(beta_widths)), 1) if beta_widths else 0.0,
            "alpha_avg_line_m": round(float(np.mean(alpha_lines)), 1) if alpha_lines else 0.0,
            "beta_avg_line_m": round(float(np.mean(beta_lines)), 1) if beta_lines else 0.0,
            "avg_pressing_dist_m": round(float(np.mean(press_dists)), 1) if press_dists else 0.0,
            "high_press_pct": round((high_press_count / max(len(telemetry_frames), 1)) * 100.0, 1),
            "alpha_xt": round(alpha_xt, 3),
            "beta_xt": round(beta_xt, 3),
            "alpha_progressive_passes": alpha_prog,
            "beta_progressive_passes": beta_prog,
            "alpha_pass_accuracy": alpha_acc,
            "beta_pass_accuracy": beta_acc,
            "longest_pass_chain": max(chains) if chains else 0,
            "avg_pass_chain": round(float(np.mean(chains)), 1) if chains else 0.0,
            "workload_zones_pct": workload_pct,
        }
